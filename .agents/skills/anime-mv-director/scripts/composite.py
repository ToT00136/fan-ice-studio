"""Local 2D compositing. Keep line art discrete, filter premultiplied colors only."""
from __future__ import annotations

import math
import os
import shutil
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFont, ImageOps

from timeline import exposure, integer, need, path_of

FONT_CHOICES = (
    Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "simsun.ttc",
    Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "msyh.ttc",
    Path("/System/Library/Fonts/Supplemental/Songti.ttc"),
    Path("/System/Library/Fonts/PingFang.ttc"),
    Path("/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc"),
    Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
    Path("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"),
)


def font_file(root, value):
    if value:
        path = path_of(root, value)
        need(path.is_file(), f"找不到字体 {path}")
        return path
    for path in FONT_CHOICES:
        if path.is_file():
            return path
    raise ValueError("未找到中文字体，请在 plan.json 的 font 指定可用的本地 TTF、OTF 或 TTC")


def tween(keys, frame, ease="linear"):
    if frame <= keys[0][0]:
        return keys[0][1:]
    for a, b in zip(keys, keys[1:]):
        if frame < b[0]:
            t = (frame-a[0]) / (b[0]-a[0])
            if ease == "hold":
                t = 0
            elif ease == "smooth":
                t = t*t*(3-2*t)
            return tuple(x + (y-x)*t for x, y in zip(a[1:], b[1:]))
    return keys[-1][1:]


@lru_cache(maxsize=10)
def pixels(path):
    with Image.open(path) as src:
        need(not getattr(src, "is_animated", False), f"{path.name} 为动图，请先导出逐张画稿")
        im = ImageOps.exif_transpose(src).convert("RGBA")
        return np.asarray(im.convert("RGBa"))


@lru_cache(maxsize=40)
def lettering(path, full, shown, px, spacing, vertical, color, stroke, ink):
    # The full line sets the bounds from the first word. No re-centering on a new syllable.
    face = ImageFont.truetype(str(path), px)
    pad = stroke + 3
    glyphs, pen = [], 0
    left = top = right = bottom = 0
    for ch in full:
        x0, y0, x1, y1 = face.getbbox(ch)
        if vertical:
            dx, dy = -(x0+x1)//2, pen - (y0+y1)//2
            pen += px + spacing
        else:
            dx, dy = round(pen), 0
            pen += face.getlength(ch) + spacing
        glyphs.append((ch, dx, dy))
        left, right = min(left, dx+x0), max(right, dx+x1)
        top, bottom = min(top, dy+y0), max(bottom, dy+y1)
    im = Image.new("RGBA", (right-left+2*pad, bottom-top+2*pad))
    draw = ImageDraw.Draw(im)
    for ch, x, y in glyphs[:len(shown)]:
        draw.text((x-left+pad, y-top+pad), ch, font=face, fill=color,
                  stroke_width=stroke, stroke_fill=ink)
    return np.asarray(im.convert("RGBa"))


def warp_into(canvas, rgba, matrix, opacity):
    if opacity <= 0:
        return
    h, w = rgba.shape[:2]
    height, width = canvas.shape[:2]
    bounds = np.array([[0,0,1],[w,0,1],[w,h,1],[0,h,1]]) @ matrix.T
    l, t = np.maximum(0, np.floor(bounds.min(axis=0))-1).astype(int)
    r, b = np.minimum([width, height], np.ceil(bounds.max(axis=0))+1).astype(int)
    if l >= r or t >= b:
        return
    # Matrix maps pixel edges. OpenCV maps pixel centers at integer positions.
    matrix[:, 2] += matrix[:, :2] @ [.5, .5] - [l+.5, t+.5]
    ratio = math.hypot(*matrix[:, 0])
    if ratio < .74:
        small = (max(1, round(w*ratio)), max(1, round(h*ratio)))
        old = matrix[:, :2].copy()
        matrix[:, :2] *= np.array([w/small[0], h/small[1]])
        matrix[:, 2] += (matrix[:, :2]-old) @ [.5, .5]
        rgba = cv2.resize(rgba, small, interpolation=cv2.INTER_AREA)
    inv = cv2.invertAffineTransform(matrix)
    corners = np.array([[0,0,1],[r-l-1,0,1],[r-l-1,b-t-1,1],[0,b-t-1,1]]) @ inv.T
    inside = (corners >= -.50001).all() and (corners <= np.array(rgba.shape[1::-1])-.49999).all()
    src = cv2.warpAffine(rgba, matrix, (r-l,b-t), flags=cv2.INTER_LINEAR,
                         borderMode=cv2.BORDER_REPLICATE if inside else cv2.BORDER_CONSTANT)
    dst = canvas[t:b, l:r]
    if opacity < 1:
        src = cv2.convertScaleAbs(src, alpha=opacity)
    a = src[:, :, 3]
    if a.min() == 255:
        dst[:] = src[:, :, :3]
    else:
        remain = cv2.cvtColor(255-a, cv2.COLOR_GRAY2RGB)
        dst[:] = cv2.add(src[:, :, :3], cv2.multiply(dst, remain, scale=1/255))


def matrix(center, origin, scale, angle):
    c, s = math.cos(math.radians(angle))*scale, math.sin(math.radians(angle))*scale
    m = np.array([[c, -s, 0], [s, c, 0], [0., 0., 1.]])
    m[:2, 2] = center - m[:2, :2] @ origin
    return m


class Painter:
    def __init__(self, plan, width=None, clean=False):
        self.plan, self.clean = plan, clean
        w, h = plan.size
        width = w if width is None else integer(width, "width", 2)
        need(width % 2 == 0, "预览宽度要用偶数")
        self.size = (width, max(2, round(h*width/w/2)*2))
        self.factor = width/w
        self.screen = np.asarray(self.size, dtype=float)
        self.fonts = {}
        sizes = {}
        for tag, path in plan.paths.items():
            if not plan.usage[tag]:
                continue
            need(path.is_file(), f"缺少画稿 {tag}，应位于 {path}")
            with Image.open(path) as im:
                if im.getexif().get(274, 1) in (5,6,7,8):
                    sizes[tag] = im.size[::-1]
                else:
                    sizes[tag] = im.size
                need(not getattr(im, "is_animated", False), f"{path.name} 需先导出为单张画稿")
        for s in plan.shots + [dict(layers=plan.overlays)]:
            for d in s["layers"]:
                if "cels" in d:
                    need(len({sizes[k] for k,_ in d["cels"]}) == 1,
                         f"{d.get('name','cels')} 差分画布尺寸不一致，请按同一画布和定位点导出")
                if "caption" in d and not clean:
                    self.fonts[id(d)] = font_file(plan.root, d.get("font", plan.font))
        self.warnings = set()

    def draw(self, dst, d, f, camera=None, strength=1, background_name=None):
        if not d["start"] <= f < d["end"] or (self.clean and "caption" in d):
            return
        rel = f - d["start"]
        visible, _ = exposure(d, f)
        if not visible:
            return
        x, y, zoom, angle, alpha = tween(d["keys"], rel, d.get("ease", "linear"))
        a, b = d["fade"]
        alpha *= strength * min(1, (rel+1)/a if a else 1, (d["end"]-f)/b if b else 1)
        if "caption" in d:
            im = lettering(self.fonts[id(d)], d["caption"], visible, d.get("px", 48),
                           d.get("spacing", 0), d.get("vertical", False), d.get("color", "#ffffff"),
                           d.get("stroke", 0), d.get("stroke_color", "#142540"))
            base = self.factor
        else:
            im = pixels(self.plan.paths[visible])
            ratios = self.screen / im.shape[1::-1]
            base = {"cover": max(ratios), "contain": min(ratios),
                    "native": self.factor}[d.get("fit", "cover")]
        origin = np.multiply(im.shape[1::-1], d["anchor"])
        m = matrix(self.screen*[x,y], origin, base*zoom, angle)
        if camera is not None:
            m = camera @ m
        if background_name and "caption" not in d and d.get("fit", "cover") == "cover":
            # A cover fit is computed *before* artist-specified offsets and camera changes.
            w, h = self.size
            inverse = cv2.invertAffineTransform(m[:2])
            corners = np.array([[0,0,1],[0,h,1],[w,h,1],[w,0,1]]) @ inverse.T
            if np.any(corners < -1e-5) or np.any(corners > np.array(im.shape[1::-1])+1e-5):
                self.warnings.add(f"{background_name} 的底层 {visible} 变换后未覆盖四角，请检查露边")
        if "caption" in d:
            w, h = im.shape[1::-1]
            extent = np.array([[0,0,1],[0,h,1],[w,0,1],[w,h,1]]) @ m[:2].T
            if np.any(extent < 0) or np.any(extent > self.screen):
                self.warnings.add("检查字框出画 " + d["caption"])
        warp_into(dst, im, m[:2], alpha)

    def shot(self, shot, f):
        canvas = np.empty((*self.size[::-1], 3), np.uint8)
        canvas[:] = ImageColor.getcolor(shot["bg"], "RGB")
        x, y, z, angle, alpha = tween(shot["camera"], f-shot["start"], "smooth")
        camera = matrix(self.screen*[x,y], self.screen*.5, z, angle)
        for i, d in enumerate(shot["layers"]):
            self.draw(canvas, d, f, camera, alpha, shot["name"] if i == 0 else None)
        return canvas

    def transition(self, prev, new, shot, f):
        t = (f-shot["start"]+.5)/(shot["in_end"]-shot["start"])
        t = t*t*(3-2*t)
        mode = shot["transition"]
        if mode == "dissolve":
            return cv2.addWeighted(prev, 1-t, new, t, 0)
        w, h = self.size
        if mode == "matte":
            arr = pixels(self.plan.paths[shot["matte"]])
            field = cv2.resize(cv2.cvtColor(arr, cv2.COLOR_RGBA2GRAY), self.size).astype(np.float32)/255
        elif mode == "iris":
            a, b = self.screen * shot["focus"]
            radius = math.hypot(max(a,w-a), max(b,h-b))
            field = np.hypot(np.arange(w, dtype=np.float32)[None,:]-a,
                             np.arange(h, dtype=np.float32)[:,None]-b)/radius
        else:
            field = np.linspace(0, 1, w, dtype=np.float32)[None, :]
        feather = 3./w
        mask = np.clip((t*(1+feather)-field)/feather, 0, 1)[:, :, None]
        return np.rint(prev*(1-mask)+new*mask).astype(np.uint8)

    def frame(self, f):
        need(0 <= f < self.plan.total, f"帧号需落在 0 到 {self.plan.total-1}")
        on = [s for s in self.plan.shots if s["start"] <= f < s["end"]]
        canvas = self.shot(on[0], f)
        if len(on) == 2:
            canvas = self.transition(canvas, self.shot(on[1], f), on[1], f)
        for d in self.plan.overlays:
            self.draw(canvas, d, f)
        return canvas

    def board(self, out):
        w, h = self.size
        tw = max(1, min(384, round(312*w/h)))
        th = max(1, round(tw*h/w))
        cols = 3 if w >= h else 4
        cols = min(cols, math.ceil(math.sqrt(len(self.plan.shots))))
        items = self.plan.shots
        per = cols*4
        for offset in range(0, len(items), per):
            group = items[offset:offset+per]
            paper = Image.new("RGB", (cols*(tw+16)+16, math.ceil(len(group)/cols)*(th+38)+16), "#f5f2eb")
            pen = ImageDraw.Draw(paper)
            for i, shot in enumerate(group):
                x, y = 16+(i%cols)*(tw+16), 16+(i//cols)*(th+38)
                frame = shot["poster"]
                shot_im = Image.fromarray(self.frame(frame))
                paper.paste(shot_im.resize((tw, th), Image.Resampling.LANCZOS), (x,y))
                pen.text((x, y+th+5), f"{i+offset+1:02}    F{frame:05}   {frame/self.plan.fps:06.2f}s", fill="#152a45")
            paper.save(out/f"board_{offset//per+1:03}.jpg", quality=94)


def audio_duration(path):
    need(path.is_file(), f"找不到音频 {path}")
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-nostdin", "-v", "error", "-i", str(path),
           "-map", "0:a:0", "-vn", "-ac", "1", "-ar", "12000", "-f", "s16le", "pipe:1"]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as p:
        size = sum(len(chunk) for chunk in iter(lambda: p.stdout.read(131072), b""))
    need(p.returncode == 0 and size, f"音频解码失败 {path.name}")
    return size/24000


def render(painter, out):
    need(out.suffix.lower() == ".mp4" and not out.exists(), "输出需使用新的 .mp4 文件")
    plan = painter.plan
    w, h = painter.size
    seconds = plan.total/plan.fps
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-nostdin", "-n", "-v", "error",
           "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{w}x{h}",
           "-framerate", str(plan.fps), "-i", "pipe:0"]
    if plan.audio:
        duration = audio_duration(plan.audio)
        need(abs(duration-seconds) <= 1/plan.fps + 1e-5,
             f"音频 {duration:.4f}s 与画面 {seconds:.4f}s 相差超过一帧，请先剪好本段混音")
        cmd += ["-i", str(plan.audio), "-map", "0:v:0", "-map", "1:a:0", "-af", "apad",
                "-c:a", "aac", "-b:a", "192k", "-t", f"{seconds:.9f}"]
    cmd += ["-c:v", "libx264", "-crf", "16", "-preset", "veryfast", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart"]
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        temp = Path(tmp)/"output.mp4"
        with subprocess.Popen(cmd + [str(temp)], stdin=subprocess.PIPE) as p:
            try:
                for f in range(plan.total):
                    p.stdin.write(painter.frame(f).tobytes())
            finally:
                p.stdin.close()
        need(p.returncode == 0 and temp.is_file(), "FFmpeg 编码失败")
        with temp.open("rb") as src, out.open("xb") as dst:
            shutil.copyfileobj(src, dst)

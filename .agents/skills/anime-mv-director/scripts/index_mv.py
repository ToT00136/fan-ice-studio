"""Create a self-contained, local HTML review page for an illustrated music PV."""

from __future__ import annotations

import base64
import html
import json
import math
import subprocess
import urllib.parse
from pathlib import Path

import imageio_ffmpeg


def _frame_number(value: object, label: str, total: int) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{label} 必须是有限的帧号")
    frame = int(value)
    if value != frame or not 0 <= frame <= total:
        raise ValueError(f"{label} 必须是 0 至 {total} 之间的整数帧")
    return frame


def _thumbnail(video: Path, timestamp: float) -> str:
    command = [
        imageio_ffmpeg.get_ffmpeg_exe(), "-nostdin", "-v", "error", "-ss", f"{timestamp:.6f}",
        "-i", str(video), "-frames:v", "1", "-an", "-vf",
        "scale=320:190:force_original_aspect_ratio=decrease,pad=320:190:(ow-iw)/2:(oh-ih)/2:color=white",
        "-q:v", "5", "-f", "image2pipe", "-vcodec", "mjpeg", "-",
    ]
    result = subprocess.run(command, capture_output=True, check=True)
    if not result.stdout:
        raise ValueError(f"无法从视频读取第 {timestamp:.3f} 秒的缩略图")
    return base64.b64encode(result.stdout).decode("ascii")


def build(video: Path, out: Path, title: str, fps: int, total: int,
          shots: list[dict]) -> None:
    """Write a local review page beside video using a parsed frame-based shot list."""
    video = Path(video).expanduser().resolve()
    out = Path(out).expanduser().resolve()
    if not video.is_file():
        raise FileNotFoundError(f"找不到视频：{video}")
    if out.exists():
        raise FileExistsError(f"回看页已存在，为保护旧文件不作覆盖：{out}")
    if out.parent != video.parent:
        raise ValueError("回看页需要和视频放在同一目录，以便用相对路径打开视频")
    if isinstance(fps, bool) or not isinstance(fps, (int, float)) or not math.isfinite(fps) or fps <= 0:
        raise ValueError("fps 必须是正数")
    if isinstance(total, bool) or not isinstance(total, int) or total < 1:
        raise ValueError("total 必须是至少 1 的总帧数")
    if not shots:
        raise ValueError("镜头列表不能为空")

    normalized: list[dict] = []
    previous_start = -1
    for index, item in enumerate(shots):
        start = _frame_number(item["start"], f"第 {index + 1} 镜 start", total)
        end = _frame_number(item["end"], f"第 {index + 1} 镜 end", total)
        center = _frame_number(item["center"], f"第 {index + 1} 镜 center", total - 1)
        if not (0 <= start < end <= total):
            raise ValueError(f"第 {index + 1} 镜的 start/end 区间无效")
        if index == 0 and (start != 0 or center != 0):
            raise ValueError("首镜 start 和 center 都应为 0")
        if start < previous_start:
            raise ValueError("镜头须按 start 帧递增")
        previous_start = start

        preview_frame = min(max(item.get("poster", center), start), end - 1, total - 1)
        preview_time = preview_frame / fps
        # Start just before the transition when possible, while keeping its full entry.
        preroll = max(1, round(fps * 0.28))
        loop_frame = max(0, start - preroll)
        normalized.append({
            "id": index + 1,
            "name": str(item.get("name", f"镜头 {index + 1}")),
            "note": str(item.get("note", "")),
            "section": str(item.get("section", "")),
            "transition": str(item.get("transition", "切镜")),
            "center": center / fps,
            "centerFrame": center,
            "start": start / fps,
            "loopStart": loop_frame / fps,
            "end": end / fps,
            "image": _thumbnail(video, preview_time),
        })

    template_path = Path(__file__).resolve().parents[1] / "assets" / "review.html"
    template = template_path.read_text(encoding="utf-8-sig")
    cuts_json = json.dumps(normalized, ensure_ascii=False, separators=(",", ":"))
    # Prevent strings inside script data from terminating or confusing the script element.
    cuts_json = (cuts_json.replace("&", "\\u0026").replace("<", "\\u003c")
                 .replace(">", "\\u003e").replace("\u2028", "\\u2028")
                 .replace("\u2029", "\\u2029"))
    duration = total / float(fps)
    page = (template.replace("@@TITLE@@", html.escape(str(title), quote=True).replace("@", "&#64;"))
            .replace("@@VIDEO@@", urllib.parse.quote(video.name, safe=""))
            .replace("@@FPS@@", html.escape(f"{fps:g}", quote=True))
            .replace("@@DURATION@@", html.escape(f"{duration:.2f}", quote=True))
            .replace("@@SHOTS@@", cuts_json))
    out.write_text(page, encoding="utf-8", newline="\n")
    print(f"已写入 {out.name}，包含 {len(normalized)} 个镜头回看段")

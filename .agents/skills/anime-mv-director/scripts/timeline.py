"""A picture is an asset, an exposure is a reference, and an edit is a frame range."""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path


def need(test, message):
    if not test:
        raise ValueError(message)


def number(v, field):
    need(type(v) in (int, float) and math.isfinite(v), f"{field} 需要有限数值，收到 {v!r}")
    return v


def integer(v, field, minimum=0):
    need(type(v) is int and v >= minimum, f"{field} 需要不小于 {minimum} 的整数")
    return v


def point(v, field):
    need(isinstance(v, list) and len(v) == 2, f"{field} 需要 [x,y]")
    return [number(x, field) for x in v]


def read_json(path):
    obj = json.loads(path.read_text(encoding="utf-8-sig"))
    need(isinstance(obj, dict), f"{path.name} 顶层应为 JSON 对象")
    return obj


def path_of(root, name):
    need(isinstance(name, str) and name.strip() and "://" not in name,
         f"请填本地文件路径，收到 {name!r}")
    return (root / name).resolve()


def rows(path, header, data):
    with path.open("x", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        for row in data:
            # Keep user-provided notes as text in spreadsheet applications.
            writer.writerow(["'" + x if isinstance(x, str) and x.lstrip().startswith(("=", "+", "-", "@"))
                             else x for x in row])


def transforms(keys, length, label):
    need(isinstance(keys, list) and keys, f"{label} 缺少关键帧")
    prev, result = -1, []
    for k in keys:
        need(isinstance(k, list) and 4 <= len(k) <= 6,
             f"{label} 应为 [帧,x,y,缩放,顺时针角度,不透明度]，后两项可省")
        f = integer(k[0], label)
        need(prev < f < length, f"{label} 第 {f} 帧越界或未递增，帧长 {length}")
        x, y, scale = (number(t, label) for t in k[1:4])
        angle = number(k[4], label) if len(k) >= 5 else 0
        opacity = number(k[5], label) if len(k) == 6 else 1
        need(scale > 0 and 0 <= opacity <= 1, f"{label} 缩放需为正，不透明度 0~1")
        result.append((f, x, y, scale, angle, opacity))
        prev = f
    return result


def exposure(layer, f):
    """Return (image ID or revealed string, next change frame) at global frame f."""
    rel = f - layer["start"]
    if "words" in layer:
        value = ""
        for n, word in layer["words"]:
            if n > rel:
                return value, layer["start"] + n
            value += word
        return value, layer["end"]
    if "text" in layer or "src" in layer:
        return layer.get("text", layer.get("src")), layer["end"]
    offset = rel % layer["cycle"] if layer.get("loop") else rel
    for i, (src, count) in enumerate(layer["cels"]):
        if offset < count:
            if not layer.get("loop") and i == len(layer["cels"])-1:
                return src, layer["end"]
            return src, min(f + count - offset, layer["end"])
        offset -= count
    return layer["cels"][-1][0], layer["end"]


class Plan:
    def __init__(self, path):
        self.root = path.resolve().parent
        cfg = read_json(path)
        self.title = str(cfg.get("title", path.stem))
        self.fps = integer(cfg.get("fps", 24), "fps", 1)
        self.size = point(cfg.get("size", [1280, 720]), "size")
        need(all(type(x) is int and x >= 2 and x % 2 == 0 for x in self.size), "size 需为两个正偶数")
        self.total = round(number(cfg["duration_sec"], "duration_sec") * self.fps)
        need(self.total > 0, "时长不足一帧")
        self.font = cfg.get("font")
        self.bg = cfg.get("background", "#121a33")
        self.audio = path_of(self.root, cfg["audio"]) if cfg.get("audio") else None
        timing = read_json(path_of(self.root, cfg["timing"])) if "timing" in cfg else {}
        self.bpm = cfg.get("bpm", timing.get("bpm"))
        if self.bpm is not None:
            need(number(self.bpm, "bpm") > 0, "bpm 需为正数")
        self.offset = number(cfg.get("offset_sec", timing.get("offset_sec", 0)), "offset_sec")
        self.grid = cfg.get("beat_times_sec")
        if self.grid is not None:
            need(isinstance(self.grid, list) and len(self.grid) >= 2, "beat_times_sec 需至少两个逐拍时刻")
            self.grid = [number(v, "beat_times_sec") for v in self.grid]
            need(all(a < b for a, b in zip(self.grid, self.grid[1:])), "逐拍秒数应严格递增")
        self.art, self.paths, self.usage = {}, {}, {}
        for tag, v in cfg.get("assets", {}).items():
            art = {"file": v} if isinstance(v, str) else v
            need(isinstance(art, dict) and art.get("file"), f"素材 {tag} 缺 file")
            self.art[tag] = art
            self.paths[tag] = path_of(self.root, art["file"])
            self.usage[tag] = []

        raw = cfg["shots"]
        need(isinstance(raw, list) and raw, "shots 不能为空")
        self.shots = []
        for i, item in enumerate(raw):
            name = str(item.get("name", f"镜头 {i+1}"))
            keys = set(item) & {"beat", "sec", "frame"}
            need(len(keys) == 1 or (not i and not keys), f"{name} 的 beat、sec、frame 三选一")
            if "beat" in keys:
                center = self.beat(item["beat"])
            elif "frame" in keys:
                center = integer(item["frame"], "frame")
            else:
                center = round(self.fps * number(item.get("sec", 0), "sec"))
            need(0 <= center < self.total and (i or center == 0), f"{name} 切点越界，首镜从第 0 帧开始")
            mode = item.get("transition", "cut")
            need(mode in ("cut", "dissolve", "wipe", "iris", "matte"), f"{name} 未知转场 {mode}")
            span = integer(item.get("transition_frames", 0), "transition_frames")
            need(not (set(item) & {"transition_beats", "transition_sec"}), "转场长度使用 transition_frames")
            need((not span and mode == "cut") or (i and mode != "cut" and span >= 2),
                 f"{name} 首镜和硬切无需过渡帧，其他转场需指定至少 2 帧 transition_frames")
            lo = center - span // 2
            hi = lo + span
            need(hi < self.total and (not i or lo > self.shots[-1]["in_end"]),
                 f"{name} 转场越界、相邻转场重叠或没有留给画面的独立帧")
            if i:
                self.shots[-1]["end"] = hi
                self.shots[-1]["out_start"] = lo
            if mode == "matte":
                self.mark(item.get("matte"), name)
            self.shots.append(dict(name=name, section=str(item.get("section", "")),
                note=str(item.get("note", "")), cue=str(item.get("cue", "")),
                lead=str(item.get("lead", "")), transition=mode, center=center, start=lo,
                in_end=hi, end=self.total, out_start=self.total, matte=item.get("matte"),
                focus=point(item.get("focus", [.5, .5]), "focus"), bg=item.get("background", self.bg)))
        for shot, item in zip(self.shots, raw):
            lo, hi, name = shot["start"], shot["end"], shot["name"]
            shot["poster"] = integer(item.get("poster_frame", (shot["in_end"]+shot["out_start"]-1)//2), "poster_frame")
            need(lo <= shot["poster"] < hi, f"{name} 的 poster_frame 应为片内绝对帧")
            shot["camera"] = transforms(item.get("camera", [[0, .5, .5, 1]]), hi-lo, name+" camera")
            need(not ("layers" in item and "src" in item), f"{name} 选用 src 简写或 layers")
            layers = item.get("layers", [{"src": item["src"]}] if "src" in item else [])
            need(isinstance(layers, list) and layers, f"{name} 需要 src 或 layers")
            shot["layers"] = [self.layer(x, lo, hi, name) for x in layers]
        self.overlays = [self.layer(x, 0, self.total, "跨镜") for x in cfg.get("overlays", [])]

    def mark(self, tag, name):
        need(isinstance(tag, str) and tag in self.paths, f"{name} 引用了未登记的素材 {tag!r}")
        if name not in self.usage[tag]:
            self.usage[tag].append(name)

    def beat(self, b):
        b = number(b, "beat")
        if self.grid is not None:
            need(0 <= b <= len(self.grid)-1, f"拍 {b} 超出 beat_times_sec 范围")
            i = min(math.floor(b), len(self.grid)-2)
            seconds = self.grid[i] + (b-i)*(self.grid[i+1]-self.grid[i])
        else:
            need(self.bpm is not None, "使用 beat 时需指定 bpm、timing 或 beat_times_sec")
            seconds = self.offset + b*60/self.bpm
        return round(seconds*self.fps)

    def layer(self, data, lo, hi, name):
        d = dict(data)
        label = name + " / " + str(d.get("name", d.get("src", "图层")))
        sources = set(d) & {"src", "cels", "text", "words"}
        need(len(sources) == 1, f"{label} 的 src、cels、text、words 四选一")
        spans = set(d) & {"frames", "span_sec", "span_beats"}
        need(len(spans) <= 1, f"{label} 起止时间只能选一种单位")
        if "span_sec" in d:
            start, end = [round(x*self.fps) for x in point(d["span_sec"], label)]
        elif "span_beats" in d:
            start, end = [self.beat(x) for x in point(d["span_beats"], label)]
        else:
            start, end = [lo + integer(x, label) for x in point(d.get("frames", [0, hi-lo]), label)]
        need(lo <= start < end <= hi, f"{label} 的区间 [{start},{end}) 超出 [{lo},{hi})")
        d.update(start=start, end=end)
        length = end-start
        if "src" in d:
            self.mark(d["src"], name)
        elif "cels" in d:
            need(isinstance(d["cels"], list) and d["cels"], f"{label} 缺画稿")
            cycle = 0
            for tag, n in d["cels"]:
                self.mark(tag, name)
                cycle += integer(n, label+" 曝光帧数", 1)
            need(type(d.get("loop", False)) is bool, f"{label} loop 应为布尔值")
            need(d.get("loop") or cycle <= length, f"{label} 曝光共 {cycle} 帧，超过可用的 {length} 帧")
            d["cycle"] = cycle
        else:
            if "words" in d:
                prev = -1
                need(d["words"], f"{label} 缺词组")
                for n, text in d["words"]:
                    need(prev < integer(n, label) < length and isinstance(text, str) and text,
                         f"{label} 词组时刻需递增且落在本层区间内")
                    prev = n
                d["caption"] = "".join(t for _, t in d["words"])
            else:
                d["caption"] = d["text"]
            need(isinstance(d["caption"], str) and d["caption"].strip() and "\n" not in d["caption"],
                 f"{label} 每层排一行或一列，空行及换行请分层")
            integer(d.get("px", 48), label+" px", 1)
            integer(d.get("stroke", 0), label+" stroke")
            need(type(d.get("spacing", 0)) is int, f"{label} spacing 使用整数像素")
        need(d.get("fit", "cover") in ("cover", "contain", "native"), f"{label} fit 无效")
        need(d.get("ease", "linear") in ("linear", "smooth", "hold"), f"{label} ease 无效")
        d["anchor"] = point(d.get("anchor", [.5, .5]), "anchor")
        at = point(d.get("at", [.5, .5]), "at")
        static = [0, *at, d.get("scale", 1), d.get("angle", 0), d.get("opacity", 1)]
        need(not ("keys" in d and set(d) & {"at", "scale", "angle", "opacity"}),
             f"{label} 使用 keys 时将位置、缩放、角度、透明度都写到关键帧中")
        d["keys"] = transforms(d.get("keys", [static]), length, label)
        d["fade"] = [integer(x, label+" fade") for x in point(d.get("fade", [0, 0]), label)]
        need(sum(d["fade"]) <= length, f"{label} 淡入淡出超过图层时长")
        return d

    def tables(self, out):
        shots, xsheet = [], []
        for i, s in enumerate(self.shots):
            shots.append([i+1, s["section"], s["name"], s["start"], s["center"],
                          round(s["center"]/self.fps, 5), s["in_end"], s["out_start"], s["end"],
                          s["transition"], s["cue"], s["lead"],
                          " / ".join(k for k in self.usage if s["name"] in self.usage[k]),
                          " / ".join(d["caption"] for d in s["layers"]+self.overlays
                                     if "caption" in d and d["start"] < s["end"] and d["end"] > s["start"]),
                          s["note"]])
        for i, s in enumerate(self.shots + [dict(name="跨镜", layers=self.overlays)]):
            for j, layer in enumerate(s["layers"]):
                f = layer["start"]
                while f < layer["end"]:
                    value, end = exposure(layer, f)
                    xsheet.append([s["name"], j+1, layer.get("name", ""), f, end, end-f,
                                   "字" if "caption" in layer else "画", value])
                    f = end
        rows(out/"shots.csv", ["镜号","段落","镜名","首帧","切点帧","切点秒","入转结束","出转开始","末帧外","转场","声音提示","先看哪里","镜内画号","屏幕字","导演备注"], shots)
        rows(out/"exposure.csv", ["镜头","层序","层名","起帧","止帧外","持帧","种类","画号或可见词"], xsheet)
        rows(out/"art.csv", ["画号","文件","文件存在","使用镜头","作画说明","参考与用途","来源或署名"],
             ([k, a["file"], "有" if self.paths[k].is_file() else "缺", " / ".join(self.usage[k]),
               a.get("brief", ""), a.get("ref", ""), a.get("source", "")] for k, a in self.art.items()))

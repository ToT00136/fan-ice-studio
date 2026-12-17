"""Make a silent character-only pencil test from explicitly tagged actor layers."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path

from PIL import Image

from composite import Painter, render, tween
from timeline import Plan, exposure, need, rows

PAPER = "#fbfaf6"


def cel_tags(layer):
    if "cels" in layer:
        return [tag for tag, _ in layer["cels"]]
    if "src" in layer:
        return [layer["src"]]
    return []


def image_fingerprint(path):
    with Image.open(path) as im:
        im.seek(0)
        rgba = im.convert("RGBA")
        digest = hashlib.sha256()
        digest.update(f"{rgba.width}x{rgba.height}".encode("ascii"))
        digest.update(rgba.tobytes())
        return digest.hexdigest()


def build(p, out, width=None):
    out = Path(out).expanduser().resolve()
    need(not out.exists(), f"输出位置已存在，请另选新路径 {out}")

    actor_layers = {
        i: [layer for layer in shot["layers"] if layer.get("role") == "actor"]
        for i, shot in enumerate(p.shots)
    }
    if not any(actor_layers.values()):
        raise ValueError(
            '镜头里没有明确标记的主角层。请在主角图层写 {"src":"A","role":"actor"}，'
            '或将 role 写在 cels 图层上。'
        )

    # Use hard cuts at score centers. Hold the first registered pose so
    # camera and whole-layer movement cannot stand in for newly drawn acting.
    q = copy.copy(p)
    q.audio = None
    q.overlays = []
    q.paths = {}
    q.usage = {}
    q.art = {}
    q.shots = []
    records = []
    unique_images = {}
    for i, original in enumerate(p.shots):
        layers = actor_layers[i]
        start = 0 if i == 0 else original["center"]
        end = p.shots[i + 1]["center"] if i + 1 < len(p.shots) else p.total
        need(0 <= start < end <= p.total,
             f"{original['name']} 没有可试映的时长")
        shot = copy.copy(original)
        shot["start"], shot["end"] = start, end
        shot["in_end"], shot["out_start"] = start, end
        shot["bg"] = PAPER
        shot["camera"] = [(0, .5, .5, 1., 0., 1.)]
        shot["layers"] = []
        seen, changes = {}, set()
        for original_layer in layers:
            layer = copy.deepcopy(original_layer)
            tags = cel_tags(layer)
            need(tags, f"{shot['name']} 的 actor 图层须有 src 或 cels")
            for tag in set(tags):
                path = p.paths[tag]
                need(path.is_file(), f"主角画稿 {tag!r} 不存在。请检查 assets 路径。")
                q.paths[tag] = path
                q.usage[tag] = [shot["name"]]
            f = max(start, layer["start"])
            prev = None
            while f < min(end, layer["end"]):
                tag, stop = exposure(layer, f)
                if tag not in unique_images:
                    unique_images[tag] = image_fingerprint(p.paths[tag])
                current = seen[tag] = unique_images[tag]
                if prev is not None and prev != current:
                    changes.add(f)
                prev, f = current, stop
            x, y, scale, angle, _ = tween(layer["keys"], 0, layer.get("ease", "linear"))
            pose = (x, y, scale, angle, 1.0)
            layer["keys"] = [(0, *pose)]
            layer["ease"] = "hold"
            layer["fade"] = [0, 0]
            shot["layers"].append(layer)

        unique = len(set(seen.values()))
        findings = []
        if not unique:
            findings.append("本段没有曝光的主角画稿，试映中留白")
        elif unique == 1:
            findings.append("主角仅有 1 张不同像素的画稿，未形成换画表演")
        elif not changes:
            findings.append("仅有分层或分段切换，请检查动作")
        records.append({
            "number": i + 1,
            "section": shot.get("section", ""),
            "name": shot["name"],
            "start": start,
            "end": end,
            "seconds": round((end - start) / p.fps, 3),
            "distinct_drawings": unique,
            "cel_changes": len(changes),
            "has_actor": bool(unique),
            "used_tags": " / ".join(seen),
            "finding": "。".join(findings) if findings else "可继续检查动作是否读得清楚",
        })
        q.shots.append(shot)

    q.title = p.title + " · 主角试映"
    painter = Painter(q, width, clean=True)
    out.mkdir(parents=True, exist_ok=False)
    fields = ("number", "section", "name", "start", "end", "seconds",
              "distinct_drawings", "cel_changes", "used_tags", "finding")
    rows(out/"actor-shots.csv",
         ["镜头", "段落", "镜名", "起帧", "止帧（不含）", "时长（秒）",
          "不同角色画稿", "换画帧数", "画号", "检查提示"],
         ([r[k] for k in fields] for r in records))
    report = [
        f"# {p.title} · 主角试映检查",
        "",
        "白纸底、静止机位、静音。只显示镜头中明确标记为 actor 的图层。",
        "切点取分镜中心。每镜保留原分镜时长和持帧，画层的摄影位移与整层运动固定在第一姿势。",
        "这条试映便于核对人物表演与换画，不能代表最终成片。",
        "",
        "| 镜头 | 时长 | 不同角色画稿 | 曝光换画 | 提示 |",
        "|---|---:|---:|---:|---|",
    ]
    for r in records:
        report.append(f"| {r['name']} | {r['seconds']:.3f}s | {r['distinct_drawings']} | "
                      f"{r['cel_changes']} | {r['finding']} |")
    report += [
        "",
        "画稿数仅供排查。换画统计同层切换到不同像素画稿的时刻，循环会重复计入，多层同帧换画只算一次。",
        "快看时关注眼神、重心、手与道具接触、动作停点以及一张画到下一张画的关系。",
        "若片中有主角却显示空白，请给相应的主角 src 或 cels 图层添加 "
        '"role":"actor"。不会把背景、配角、字或装饰自动当作主角。',
        "",
        "逐镜 CSV 见 actor-shots.csv。视频不含音乐或字幕。"
    ]
    (out / "actor-review.md").write_text("\n".join(report) + "\n", encoding="utf-8")

    render(painter, out / "actor-pencils.mp4")
    print(json.dumps({
        "out": str(out),
        "actor_shots": sum(row["has_actor"] for row in records),
        "unmarked_shots": sum(not row["has_actor"] for row in records),
        "duration_sec": round(p.total / p.fps, 3),
        "fps": p.fps,
        "video": "actor-pencils.mp4",
        "report": "actor-review.md",
        "csv": "actor-shots.csv",
    }, ensure_ascii=False, indent=2))


def main(argv=None):
    parser = argparse.ArgumentParser(description="只看明确标记为 actor 的角色画稿换画")
    parser.add_argument("plan", type=Path)
    parser.add_argument("--out", required=True, type=Path, help="新建输出目录")
    parser.add_argument("--width", type=int, help="预览宽度，默认沿用 plan.json")
    args = parser.parse_args(argv)
    try:
        build(Plan(args.plan.expanduser().resolve()), args.out, args.width)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

"""Turn a local sequence of hand-drawn PNG cels into one actor exposure track."""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
from pathlib import Path

from PIL import Image


def natural_key(text: str):
    return tuple(int(part) if part.isdigit() else part.casefold()
                 for part in re.split(r"(\d+)", text))


def source_files(folder: Path) -> list[Path]:
    return sorted((p for p in folder.rglob("*")
                   if p.is_file() and p.suffix.lower() == ".png"),
                  key=lambda p: natural_key(p.relative_to(folder).as_posix()))


def exposure_rows(csv_path: Path, folder: Path, available: list[Path], hold: int):
    known = {p.relative_to(folder).as_posix(): p for p in available}
    by_name: dict[str, Path | None] = {}
    for key, path in known.items():
        by_name[path.name] = path if path.name not in by_name else None

    result = []
    with csv_path.open("r", newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or "file" not in reader.fieldnames:
            raise ValueError("曝光 CSV 需要 file 和 hold 两列")
        if "hold" not in reader.fieldnames:
            raise ValueError("曝光 CSV 需要 hold 列，写明每张画的持帧数")
        for line, row in enumerate(reader, 2):
            name = (row.get("file") or "").strip().replace("\\", "/")
            if not name:
                raise ValueError(f"曝光 CSV 第 {line} 行缺 file")
            if name.startswith("/") or re.match(r"^[A-Za-z]:", name):
                candidate = Path(name).expanduser().resolve()
                try:
                    candidate.relative_to(folder)
                except ValueError as exc:
                    raise ValueError(f"第 {line} 行的文件应在作画目录内") from exc
                path = candidate
                name = path.relative_to(folder).as_posix()
            else:
                path = (folder / name).resolve()
                try:
                    path.relative_to(folder)
                except ValueError as exc:
                    raise ValueError(f"第 {line} 行的文件应在作画目录内") from exc
            if path not in available and "/" not in name:
                path = by_name.get(name)
            if path is None or not path.is_file() or path.suffix.lower() != ".png":
                raise ValueError(f"曝光 CSV 第 {line} 行找不到唯一画稿 {name!r}，同名时加子目录")
            raw = (row.get("hold") or "").strip()
            try:
                duration = int(raw)
            except ValueError as exc:
                raise ValueError(f"曝光 CSV 第 {line} 行 hold 必须是正整数") from exc
            if str(duration) != raw or duration < 1:
                raise ValueError(f"曝光 CSV 第 {line} 行 hold 必须是正整数")
            result.append((path, duration))
    if not result:
        raise ValueError("曝光 CSV 没有画稿行")
    return result


def build(folder: Path, output: Path, fps: int = 24, hold: int = 2,
          exposures: Path | None = None, audio: Path | None = None) -> dict:
    folder = folder.expanduser().resolve()
    output = output.expanduser().resolve()
    if not folder.is_dir():
        raise FileNotFoundError(f"找不到画稿目录：{folder}")
    if output.suffix.lower() != ".json":
        raise ValueError("输出计划使用 .json 扩展名")
    if output.exists():
        raise FileExistsError(f"为保留已有文件，不覆盖：{output}")
    if type(fps) is not int or fps < 1:
        raise ValueError("fps 必须是正整数")
    if type(hold) is not int or hold < 1:
        raise ValueError("hold 必须是正整数")
    available = source_files(folder)
    if not available:
        raise ValueError(f"目录中没有 PNG 画稿：{folder}")

    if exposures:
        exposures = exposures.expanduser().resolve()
        if not exposures.is_file():
            raise FileNotFoundError(f"找不到曝光 CSV：{exposures}")
        exposures_in_order = exposure_rows(exposures, folder, available, hold)
    else:
        exposures_in_order = [(p, hold) for p in available]

    # One picture number identifies one source file, so deliberate repeats in a
    # hand-entered exposure sheet still point to the same cel in the sheet.
    tags: dict[Path, str] = {}
    assets = {}
    cels = []
    canvas = None
    for path, count in exposures_in_order:
        if path in tags:
            cels.append([tags[path], count])
            continue
        try:
            with Image.open(path) as image:
                if image.format != "PNG" or getattr(image, "is_animated", False):
                    raise ValueError("需要静态 PNG 画稿")
                image.verify()
            with Image.open(path) as image:
                size = image.size
        except Exception as exc:
            raise ValueError(f"无法读取 PNG 画稿 {path.name}：{exc}") from exc
        if not size[0] or not size[1]:
            raise ValueError(f"画稿画布尺寸无效：{path.name}")
        if canvas is None:
            canvas = size
        elif size != canvas:
            raise ValueError(f"画稿画布尺寸不一致：{path.name} 是 {size[0]}×{size[1]}，首张是 {canvas[0]}×{canvas[1]}")
        if path not in tags:
            tag = f"A{len(tags)+1:04d}"
            tags[path] = tag
            try:
                relative = Path(os.path.relpath(path, output.parent))
            except ValueError:
                relative = path
            assets[tag] = {
                "file": relative.as_posix(),
                "brief": f"角色逐帧稿 {path.name}",
                "source": "本地 PNG 序列",
            }
        cels.append([tags[path], count])

    if any(v % 2 != 0 for v in canvas):
        raise ValueError("视频画布宽高需要偶数，请保持原点一致并统一扩画布到偶数尺寸")
    total_frames = sum(n for _, n in exposures_in_order)
    plan = {
        "title": folder.name,
        "size": list(canvas),
        "fps": fps,
        "duration_sec": round(total_frames / fps, 9),
        "assets": assets,
        "shots": [{
            "name": "手绘逐帧",
            "section": "手书",
            "lead": "角色轮廓、重心与动作接点",
            "note": "按原画顺序曝光的角色画稿序列。请检查支撑、动作弧线与接触点。",
            "layers": [{"name": "逐帧原画", "role": "actor", "fit": "contain", "cels": cels}],
        }],
    }
    if audio is not None:
        audio = audio.expanduser().resolve()
        if not audio.is_file():
            raise FileNotFoundError(f"找不到混音：{audio}")
        try:
            audio_ref = Path(os.path.relpath(audio, output.parent))
        except ValueError:
            audio_ref = audio
        plan["audio"] = audio_ref.as_posix()

    output.parent.mkdir(parents=True, exist_ok=True)
    encoded = json.dumps(plan, ensure_ascii=False, indent=2) + "\n"
    with output.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(encoded)
    return {"plan": plan, "frames": total_frames, "unique_drawings": len(tags),
            "exposures": len(cels), "size": canvas, "output": output}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="把一组连续 PNG 原画装入手书曝光表")
    parser.add_argument("folder", type=Path, help="同一镜头的 PNG 画稿目录")
    parser.add_argument("--out", type=Path, required=True, help="新建 plan.json 的路径")
    parser.add_argument("--fps", type=int, default=24, help="输出帧率，默认 24")
    parser.add_argument("--hold", type=int, default=2, help="每张原画的持帧数，默认 2")
    parser.add_argument("--exposure", type=Path, help="自定义 file,hold 曝光表 CSV")
    parser.add_argument("--audio", type=Path, help="可选混音文件，长度需与曝光表一致")
    args = parser.parse_args(argv)
    try:
        result = build(args.folder, args.out, args.fps, args.hold,
                       args.exposure, args.audio)
    except (ValueError, FileExistsError, FileNotFoundError, PermissionError, OSError) as exc:
        parser.error(str(exc))
        return 2
    print(json.dumps({"out": str(result["output"]), "fps": args.fps,
                      "frames": result["frames"], "duration_sec": result["plan"]["duration_sec"],
                      "unique_drawings": result["unique_drawings"],
                      "exposures": result["exposures"], "size": result["size"]},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

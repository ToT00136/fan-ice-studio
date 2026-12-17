"""Build a local contact sheet and searchable manifest for 2D art assets."""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

SUPPORTED = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff", ".avif"}
CELL_W, CELL_H, THUMB_W, THUMB_H = 260, 226, 244, 174
COLUMNS, ROWS = 4, 5


def load_font() -> ImageFont.ImageFont:
    candidates = [
        Path("C:/Windows/Fonts/msyh.ttc"),
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"),
        Path("/System/Library/Fonts/PingFang.ttc"),
    ]
    for path in candidates:
        if path.is_file():
            try:
                return ImageFont.truetype(str(path), 14)
            except OSError:
                pass
    return ImageFont.load_default()


def checker(size: tuple[int, int]) -> Image.Image:
    tile, light, dark = 12, (238, 238, 238), (202, 202, 202)
    image = Image.new("RGB", size, light)
    draw = ImageDraw.Draw(image)
    for y in range(0, size[1], tile):
        for x in range(0, size[0], tile):
            if (x // tile + y // tile) % 2:
                draw.rectangle((x, y, x + tile - 1, y + tile - 1), fill=dark)
    return image


def inspect(path: Path) -> tuple[dict, Image.Image]:
    with Image.open(path) as src:
        frame = ImageOps.exif_transpose(src)
        frame.seek(0)
        rgba = frame.convert("RGBA")
        width, height = rgba.size
        alpha = rgba.getchannel("A")
        # Ignore near-transparent antialiasing while retaining faint artwork.
        visible = alpha.point(lambda v: 255 if v > 8 else 0)
        bbox = visible.getbbox()
        alpha_extrema = alpha.getextrema()
        transparency = alpha_extrema[0] < 250
        has_alpha = "A" in frame.getbands() or "transparency" in frame.info
        area = ((bbox[2] - bbox[0]) * (bbox[3] - bbox[1]) / (width * height)) if bbox else 0.0
        if not bbox:
            kind = "空层或近透明"
        elif has_alpha and transparency:
            kind = "透明分层" if area < 0.88 else "透明画布"
        elif width / max(height, 1) > 1.7 and not has_alpha:
            kind = "背景候选"
        else:
            kind = "完整画面候选"

        rgb = rgba.convert("RGB")
        sample = rgb.copy()
        sample.thumbnail((128, 128))
        sample_alpha = alpha.resize(sample.size, Image.Resampling.BOX)
        rgb_bytes, alpha_bytes = sample.tobytes(), sample_alpha.tobytes()
        visible_colors = [tuple(rgb_bytes[i:i + 3]) for i, opacity in
                          zip(range(0, len(rgb_bytes), 3), alpha_bytes) if opacity > 8]
        if visible_colors:
            palette_input = Image.new("RGB", (len(visible_colors), 1))
            palette_input.putdata(visible_colors)
            palette = palette_input.quantize(colors=5, method=Image.Quantize.MEDIANCUT).convert("RGB")
            colors = palette.getcolors(maxcolors=len(visible_colors)) or []
            colors.sort(reverse=True)
            main_colors = ["#%02X%02X%02X" % tuple(color) for _, color in colors[:4]]
        else:
            main_colors = []

        thumb = rgba.copy()
        thumb.thumbnail((THUMB_W, THUMB_H), Image.Resampling.LANCZOS)
        plate = checker((THUMB_W, THUMB_H))
        plate.paste(thumb, ((THUMB_W - thumb.width) // 2, (THUMB_H - thumb.height) // 2), thumb)

        record = {
            "path": str(path.resolve()),
            "name": path.name,
            "width": width,
            "height": height,
            "aspect_ratio": round(width / height, 4) if height else None,
            "mode": src.mode,
            "has_alpha": bool(has_alpha),
            "transparency": bool(transparency),
            "visible_bbox": list(bbox) if bbox else None,
            "visible_area_ratio": round(area, 4),
            "kind_hint": kind,
            "dominant_colors": main_colors,
        }
        return record, plate


def fit_label(draw: ImageDraw.ImageDraw, text: str, width: int, font: ImageFont.ImageFont) -> str:
    if draw.textbbox((0, 0), text, font=font)[2] <= width:
        return text
    while text and draw.textbbox((0, 0), text + "…", font=font)[2] > width:
        text = text[:-1]
    return text + "…"


def build(inputs: list[Path], output: Path, query: str = "") -> int:
    output = output.expanduser().resolve()
    if output.exists():
        raise FileExistsError(f"输出目录已存在，请选一个新目录：{output}")
    files: list[Path] = []
    warnings: list[str] = []
    for given in inputs:
        path = given.expanduser().resolve()
        if path.is_file():
            if path.suffix.lower() in SUPPORTED:
                files.append(path)
            else:
                warnings.append(f"跳过不支持的文件：{path}")
        elif path.is_dir():
            files.extend(p for p in sorted(path.rglob("*"), key=lambda x: str(x).casefold())
                         if p.is_file() and p.suffix.lower() in SUPPORTED)
        else:
            warnings.append(f"路径不存在：{path}")
    files = sorted(set(files), key=lambda x: str(x).casefold())
    if query.strip():
        terms = [term.casefold() for term in query.split()]
        files = [p for p in files if all(term in str(p).casefold() for term in terms)]
    if not files:
        raise ValueError("没有找到匹配的图片。支持 PNG、JPEG、WebP、BMP、GIF、TIFF 和 AVIF。")

    records, thumbs = [], []
    for path in files:
        try:
            record, thumb = inspect(path)
            record["id"] = len(records) + 1
            records.append(record)
            thumbs.append(thumb)
        except Exception as exc:
            warnings.append(f"读取失败：{path}（{type(exc).__name__}: {exc}）")
    if not records:
        raise ValueError("找到图片路径，但没有一张能成功读取。\n" + "\n".join(warnings))

    output.mkdir(parents=True, exist_ok=False)
    font = load_font()
    for page_index, start in enumerate(range(0, len(records), COLUMNS * ROWS), 1):
        page_records = records[start:start + COLUMNS * ROWS]
        page_rows = math.ceil(len(page_records) / COLUMNS)
        sheet = Image.new("RGB", (CELL_W * COLUMNS, CELL_H * page_rows), (249, 248, 246))
        draw = ImageDraw.Draw(sheet)
        for offset, record in enumerate(page_records):
            x, y = (offset % COLUMNS) * CELL_W, (offset // COLUMNS) * CELL_H
            sheet.paste(thumbs[start + offset], (x + 8, y + 8))
            title = f"{record['id']:03d}  {record['name']}"
            title = fit_label(draw, title, CELL_W - 16, font)
            draw.text((x + 8, y + 187), title, fill=(30, 34, 38), font=font)
            detail = f"{record['width']}×{record['height']}  ·  {record['kind_hint']}"
            draw.text((x + 8, y + 207), detail, fill=(94, 100, 105), font=font)
        sheet.save(output / f"contact_{page_index:03d}.jpg", quality=90)

    with (output / "assets.json").open("w", encoding="utf-8") as f:
        json.dump({"count": len(records), "items": records, "warnings": warnings}, f,
                  ensure_ascii=False, indent=2)
        f.write("\n")
    with (output / "assets.csv").open("w", encoding="utf-8-sig", newline="") as f:
        fields = ["id", "name", "path", "width", "height", "aspect_ratio", "kind_hint",
                  "has_alpha", "transparency", "visible_bbox", "visible_area_ratio", "dominant_colors"]
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for record in records:
            row = record.copy()
            if row["name"].lstrip().startswith(("=", "+", "-", "@")):
                row["name"] = "'" + row["name"]
            row["visible_bbox"] = json.dumps(row["visible_bbox"], ensure_ascii=False)
            row["dominant_colors"] = ", ".join(row["dominant_colors"])
            writer.writerow({field: row.get(field) for field in fields})
    (output / "warnings.txt").write_text("\n".join(warnings) + ("\n" if warnings else "未发现读取问题。\n"),
                                         encoding="utf-8")
    print(f"已整理 {len(records)} 张图片，联系图 {math.ceil(len(records)/(COLUMNS*ROWS))} 页：{output}")
    if warnings:
        print(f"有 {len(warnings)} 条跳过或读取提示，见 warnings.txt")
    return len(records)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="为本地二次元图片建立联系图和素材清单")
    parser.add_argument("inputs", nargs="+", type=Path, help="图片文件或目录，可指定多个")
    parser.add_argument("--out", required=True, type=Path, help="新建的输出目录")
    parser.add_argument("--query", default="", help="按路径和文件名关键词筛选，空格分隔的词均须匹配")
    args = parser.parse_args(argv)
    try:
        build(args.inputs, args.out, args.query)
        return 0
    except (ValueError, FileExistsError, PermissionError) as exc:
        parser.error(str(exc))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

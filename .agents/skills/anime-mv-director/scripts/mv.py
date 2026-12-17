"""Portable command line for $anime-mv-director. No remote calls or host-specific launcher."""
from __future__ import annotations

import argparse
import importlib
import json
import subprocess
import sys
from pathlib import Path

from timeline import Plan, need

HERE = Path(__file__).resolve().parent
TOOLS = {"assets": ("assets", "图片清单"), "inspect": ("inspect_mv", "解码与图集"),
         "light": ("lighting", "调色比较"), "beats": ("rhythm", "拍点与频带"),
         "sequence": ("sequence", "从独立 PNG 画稿和持帧表排镜头"),
         "pencil": ("pencil", "去掉配乐、字幕和摄影，只试映角色作画")}


def doctor():
    state = {"python": sys.version.split()[0]}
    for package in ["PIL", "numpy", "cv2", "imageio_ffmpeg", "scipy"]:
        try:
            module = importlib.import_module(package)
            state[package] = module.__version__
            if package == "imageio_ffmpeg":
                state["ffmpeg"] = module.get_ffmpeg_version()
        except Exception as exc:
            state[package] = f"unavailable ({exc})"
    try:
        from composite import font_file
        state["auto_font"] = font_file(HERE, None).name
    except (ValueError, ImportError) as exc:
        state["auto_font"] = str(exc)
    print(json.dumps(state, ensure_ascii=False, indent=2))


def review(movie, out, plan):
    from index_mv import build
    build(movie, out, plan.title, plan.fps, plan.total, plan.shots)


def main(argv):
    if argv and argv[0] in TOOLS:
        return subprocess.call([sys.executable, "-B", "-X", "utf8",
                                str(HERE/(TOOLS[argv[0]][0]+".py")), *argv[1:]])
    p = argparse.ArgumentParser(description="二次元图片 MV 导演 · 离线制作和回看")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor", help="查看本地库和可用字体")
    for name, (_, desc) in TOOLS.items():
        sub.add_parser(name, help=desc)
    for name, desc in [("direct", "作画单、曝光表、分镜板，可选合成和回看"),
                       ("frame", "从时间线出一张 PNG"), ("edit", "从图片合成 MP4"),
                       ("index", "为已有成片生成本地回看页")]:
        q = sub.add_parser(name, help=desc, description=desc)
        if name == "index":
            q.add_argument("movie", type=Path)
            q.add_argument("--score", dest="plan", type=Path, required=True)
        else:
            q.add_argument("plan", type=Path)
            q.add_argument("--width", type=int, help="预览宽度，偶数，保持原时间线和画幅比例")
            q.add_argument("--clean", action="store_true", help="隐藏所有文本层")
        q.add_argument("--out", required=True, type=Path, help="新输出位置")
        if name == "direct":
            group = q.add_mutually_exclusive_group()
            group.add_argument("--paper", action="store_true", help="作画前仅导出表格，可缺画稿")
            group.add_argument("--render", action="store_true", help="同时导出 movie.mp4 与 review.html")
        if name == "frame":
            group = q.add_mutually_exclusive_group(required=True)
            group.add_argument("--frame", type=int, help="绝对帧号，从 0 开始")
            group.add_argument("--at", type=float, help="绝对秒，取最近帧")
    args = p.parse_args(argv)
    if args.cmd == "doctor":
        doctor()
        return 0
    plan, out = Plan(args.plan), args.out
    need(not out.exists(), f"输出位置已存在，请保留旧稿另选新路径 {out}")
    if args.cmd == "index":
        review(args.movie, out, plan)
        return 0
    if args.cmd == "direct" and args.paper:
        out.mkdir(parents=True, exist_ok=False)
        plan.tables(out)
        print(f"纸面分镜已写入 {out}，未合成画面。缺图见 art.csv")
        return 0
    from composite import Painter, render
    painter = Painter(plan, args.width, args.clean)
    if args.cmd == "frame":
        from PIL import Image
        need(out.suffix.lower() == ".png", "单帧请指定 .png 文件")
        n = args.frame if args.frame is not None else round(args.at*plan.fps)
        im = Image.fromarray(painter.frame(n))
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("xb") as stream:
            im.save(stream, "PNG")
        print(f"已输出第 {n} 帧，{n/plan.fps:.4f} 秒")
    elif args.cmd == "edit":
        render(painter, out)
    else:
        out.mkdir(parents=True, exist_ok=False)
        plan.tables(out)
        painter.board(out)
        if args.render:
            render(painter, out/"movie.mp4")
            review(out/"movie.mp4", out/"review.html", plan)
    print(json.dumps(dict(out=str(out), size=painter.size, fps=plan.fps,
          timeline_frames=plan.total, warnings=sorted(painter.warnings)), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except (ValueError, OSError, KeyError, TypeError, AttributeError, ImportError,
            RuntimeError, OverflowError, subprocess.CalledProcessError) as exc:
        print(f"mv.py: {exc}", file=sys.stderr)
        raise SystemExit(2)

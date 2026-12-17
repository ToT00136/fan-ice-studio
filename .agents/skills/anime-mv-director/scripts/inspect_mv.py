#!/usr/bin/env python3
"""Local, repeatable video inspection for editorial reference and export QA.

Requires OpenCV, NumPy and imageio-ffmpeg. Uses the FFmpeg bundled with
imageio-ffmpeg to decode a Unicode-safe, sequential RGB frame stream.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import statistics
import sys
from pathlib import Path
from typing import Any

import cv2
import imageio_ffmpeg
import numpy as np


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Decode a video, build small timestamped JPEG atlases, "
                    "and report visual/motion candidates.")
    parser.add_argument("input", type=Path, help="local video file")
    parser.add_argument("--out", type=Path, required=True,
                        help="folder for atlases, CSV and summary JSON")
    parser.add_argument("--interval", type=float, default=0.5,
                        help="atlas/CSV sampling interval in seconds (default 0.5)")
    parser.add_argument("--times", type=float, nargs="*", default=[],
                        help="additional timestamps to include in seconds")
    parser.add_argument("--width", type=int, default=230,
                        help="maximum tile width in pixels (default 230)")
    return parser.parse_args()


def safe_imwrite(path: Path, bgr: np.ndarray, quality: int = 94) -> None:
    ok, encoded = cv2.imencode(
        ".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise RuntimeError(f"JPEG encoding failed: {path.name}")
    path.write_bytes(encoded.tobytes())


def mean_abs(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.mean(cv2.absdiff(a, b)))


def thumb_bgr(rgb: np.ndarray, maximum: int, timestamp: float,
              number: int) -> np.ndarray:
    h, w = rgb.shape[:2]
    scale = min(maximum / w, 1.0)
    sw, sh = max(1, round(w * scale)), max(1, round(h * scale))
    small = cv2.resize(rgb, (sw, sh), interpolation=cv2.INTER_AREA)
    bgr = cv2.cvtColor(small, cv2.COLOR_RGB2BGR)
    band = 26
    tile = np.zeros((sh + band, sw, 3), dtype=np.uint8)
    tile[band:] = bgr
    cv2.putText(tile, f"{timestamp:07.2f}s  |  frame {number}",
                (7, 18), cv2.FONT_HERSHEY_SIMPLEX, .48,
                (245, 241, 226), 1, cv2.LINE_AA)
    return tile


def light_metrics(rgb: np.ndarray) -> tuple[float, float, float, float]:
    hsv = cv2.cvtColor(cv2.resize(rgb, (96, 54),
                                  interpolation=cv2.INTER_AREA),
                       cv2.COLOR_RGB2HSV)
    small = cv2.resize(rgb, (96, 54), interpolation=cv2.INTER_AREA)
    hsv = cv2.cvtColor(small, cv2.COLOR_RGB2HSV)
    value = hsv[:, :, 2]
    luminance = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY)
    # Saturation near black is dominated by compression noise. Report it only
    # over visible pixels to keep an intentional black intro near zero.
    visible = value >= 32
    saturation = (float(hsv[:, :, 1][visible].mean() / 255.)
                  if np.any(visible) else 0.)
    return (
        float(luminance.mean()),
        float(np.mean(value > 245) * 100.),
        saturation,
        float(np.mean(luminance < 16) * 100.),
    )


def motion_candidate(previous: np.ndarray | None,
                     current: np.ndarray) -> dict[str, Any]:
    """Estimate global screen drift from sparse tracks; do not infer semantics."""
    if previous is None:
        return {"screen_shift_px": None, "scale_change_pct": None,
                "rotation_deg": None, "inlier_ratio": None,
                "candidate": "unavailable"}
    p0 = cv2.goodFeaturesToTrack(
        previous, maxCorners=360, qualityLevel=.01, minDistance=6,
        blockSize=7, useHarrisDetector=False)
    if p0 is None or len(p0) < 10:
        return {"screen_shift_px": None, "scale_change_pct": None,
                "rotation_deg": None, "inlier_ratio": 0.,
                "candidate": "low_texture"}
    p1, status, _err = cv2.calcOpticalFlowPyrLK(
        previous, current, p0, None,
        winSize=(19, 19), maxLevel=3,
        criteria=(cv2.TERM_CRITERIA_EPS |
                  cv2.TERM_CRITERIA_COUNT, 24, .025))
    if p1 is None or status is None:
        return {"screen_shift_px": None, "scale_change_pct": None,
                "rotation_deg": None, "inlier_ratio": 0.,
                "candidate": "tracking_failed"}
    good = status.reshape(-1).astype(bool)
    a, b = p0.reshape(-1, 2)[good], p1.reshape(-1, 2)[good]
    if len(a) < 8:
        return {"screen_shift_px": None, "scale_change_pct": None,
                "rotation_deg": None, "inlier_ratio": 0.,
                "candidate": "too_few_tracks"}
    affine, inlier = cv2.estimateAffinePartial2D(
        a, b, method=cv2.RANSAC, ransacReprojThreshold=2.4,
        maxIters=700, confidence=.97, refineIters=8)
    if affine is None:
        return {"screen_shift_px": None, "scale_change_pct": None,
                "rotation_deg": None, "inlier_ratio": 0.,
                "candidate": "fit_failed"}
    scale = math.hypot(float(affine[0, 0]), float(affine[1, 0]))
    angle = math.degrees(math.atan2(float(affine[1, 0]),
                                    float(affine[0, 0])))
    dx, dy = float(affine[0, 2]), float(affine[1, 2])
    ratio = float(inlier.mean()) if inlier is not None else 0.
    flags = []
    if scale > 1.003:
        flags.append("radial_expansion_zoom_in_candidate")
    elif scale < .997:
        flags.append("radial_contraction_zoom_out_candidate")
    if math.hypot(dx, dy) > 1.05:
        flags.append("screen_translation_candidate")
    if abs(angle) > .35:
        flags.append("screen_rotation_candidate")
    if not flags:
        flags.append("small_global_motion")
    return {
        "screen_shift_px": [round(dx, 2), round(dy, 2)],
        "scale_change_pct": round((scale-1.)*100., 3),
        "rotation_deg": round(angle, 3),
        "inlier_ratio": round(ratio, 3),
        "candidate": ";".join(flags),
    }


def build_tiles(selected: list[dict[str, Any]],
                width: int, out: Path) -> list[str]:
    per_page = 15
    columns = 5
    names = []
    for offset in range(0, len(selected), per_page):
        group = selected[offset:offset + per_page]
        if not group:
            continue
        tiles = [x["tile"] for x in group]
        cell_w = max(t.shape[1] for t in tiles)
        cell_h = max(t.shape[0] for t in tiles)
        rows = math.ceil(len(tiles)/columns)
        page = np.zeros((rows*cell_h, columns*cell_w, 3), np.uint8)
        for j, tile in enumerate(tiles):
            y, x = divmod(j, columns)
            page[y*cell_h:y*cell_h+tile.shape[0],
                 x*cell_w:x*cell_w+tile.shape[1]] = tile
        name = f"atlas_{offset//per_page+1:03d}.jpg"
        safe_imwrite(out / name, page)
        names.append(name)
    return names


def main() -> int:
    args = arguments()
    src = args.input.expanduser().resolve()
    out = args.out.expanduser().resolve()
    if not src.is_file():
        raise FileNotFoundError(f"video not found: {src}")
    if args.interval <= 0:
        raise ValueError("--interval must be > 0")
    if not 96 <= args.width <= 1000:
        raise ValueError("--width must be between 96 and 1000")
    if (out/'segments.csv').exists() or (out/'summary.json').exists() or any(out.glob('atlas_*.jpg')):
        raise FileExistsError('Use a new output folder to preserve existing notes and frames')
    out.mkdir(parents=True, exist_ok=True)

    reader = imageio_ffmpeg.read_frames(str(src), pix_fmt="rgb24", bpp=3)
    try:
        meta = next(reader)
    except StopIteration as e:
        raise RuntimeError("FFmpeg did not return video metadata") from e
    width, height = int(meta["size"][0]), int(meta["size"][1])
    fps = float(meta["fps"])
    if not width or not height or fps <= 0:
        raise RuntimeError(f"invalid video metadata: {meta}")
    duration_hint = float(meta.get("duration") or 0)
    stride = max(1, round(fps * args.interval))
    extra_indices = {max(0, round(t*fps)) for t in args.times
                     if math.isfinite(t)}

    period = max(1, round(fps*.20))
    previous_flow = None
    previous_flow_index: int | None = None
    flow_by_frame: dict[int, dict[str, Any]] = {}
    previous_small = None
    previous_hash: str | None = None
    repeat_start: int | None = None
    freeze_runs: list[dict[str, Any]] = []
    black_runs: list[dict[str, Any]] = []
    current_black_start: int | None = None
    frame_diff_peaks: list[tuple[float, int]] = []
    selected: list[dict[str, Any]] = []
    metrics_by_sample: dict[int, dict[str, Any]] = {}
    frame_count = 0
    suspected_black = 0
    lowres_same_frames = 0
    max_timestamp = None
    last_progress = 0
    near_black_cutoff = 3.0
    fps_reported = fps

    for raw in reader:
        if len(raw) != width*height*3:
            continue
        rgb = np.frombuffer(raw, dtype=np.uint8).reshape(height, width, 3)
        idx = frame_count
        ts = idx / fps
        frame_count += 1
        max_timestamp = ts
        thumb_gray = cv2.cvtColor(
            cv2.resize(rgb, (160, 90), interpolation=cv2.INTER_AREA),
            cv2.COLOR_RGB2GRAY)
        digest = hashlib.blake2b(
            thumb_gray.tobytes(), digest_size=8).hexdigest()
        if digest == previous_hash:
            lowres_same_frames += 1
            if repeat_start is None:
                repeat_start = idx-1
        else:
            if repeat_start is not None:
                duration = (idx-repeat_start)/fps
                if duration >= .40:
                    freeze_runs.append({"start_s": round(repeat_start/fps, 3),
                                        "end_s": round((idx-1)/fps, 3),
                                        "duration_s": round(duration, 3),
                                        "kind": "identical_160x90_decoded_frames"})
                repeat_start = None
            previous_hash = digest

        luma = float(thumb_gray.mean())
        if luma <= near_black_cutoff:
            suspected_black += 1
            if current_black_start is None:
                current_black_start = idx
        elif current_black_start is not None:
            black_runs.append({"start_s": round(current_black_start/fps, 3),
                               "end_s": round((idx-1)/fps, 3),
                               "duration_s": round((idx-current_black_start)/fps, 3)})
            current_black_start = None

        # Measure image change on the same compact frame used for flow.
        if previous_small is not None:
            diff = mean_abs(thumb_gray, previous_small)
            frame_diff_peaks.append((diff, idx))
        previous_small = thumb_gray

        # Estimate apparent screen motion throughout the clip, not only at
        # the sparser atlas interval.
        if idx % period == 0 or previous_flow_index is None:
            flow_by_frame[idx] = motion_candidate(previous_flow, thumb_gray)
            previous_flow = thumb_gray.copy()
            previous_flow_index = idx

        sampled = (idx % stride == 0 or idx in extra_indices)
        if sampled:
            requested = sorted(set(
                [round(idx/fps, 3)] +
                [round(t, 3) for t in args.times
                 if abs(round(t*fps)-idx) == 0]))
            m, hi, sat, dark = light_metrics(rgb)
            sample: dict[str, Any] = {
                "frame": idx, "time_s": round(ts, 3),
                "requested_times_s": requested,
                "mean_luminance_0_255": round(m, 2),
                "highlights_over_245_pct": round(hi, 3),
                "mean_saturation_0_1": round(sat, 3),
                "shadows_under_16_pct": round(dark, 3),
                "frame_diff_mean_0_255": None,
                "flow": None,
            }
            if metrics_by_sample:
                prior = metrics_by_sample[max(metrics_by_sample)]
                sample["frame_diff_mean_0_255"] = round(
                    mean_abs(thumb_gray, prior["_gray"]), 3)
            nearest_flow = min(flow_by_frame,
                               key=lambda frame: abs(frame-idx))
            if abs(nearest_flow-idx) <= max(1, round(period*.65)):
                sample["flow"] = dict(flow_by_frame[nearest_flow])
                sample["flow"]["nearest_flow_time_s"] = round(
                    nearest_flow/fps, 3)
            else:
                sample["flow"] = {
                    "screen_shift_px": None, "scale_change_pct": None,
                    "rotation_deg": None, "inlier_ratio": None,
                    "candidate": "no_nearby_flow_sample"}
            sample["_gray"] = thumb_gray.copy()
            metrics_by_sample[idx] = sample
            selected.append({
                "time_s": ts, "frame": idx,
                "tile": thumb_bgr(rgb, args.width, ts, idx),
            })

        if idx-last_progress >= round(fps*20):
            last_progress = idx
            print(f"Decoding in progress: {idx+1} frames so far ({ts:.1f}s)", file=sys.stderr)

    reader.close()
    if repeat_start is not None:
        duration = (frame_count-repeat_start)/fps
        if duration >= .40:
            freeze_runs.append({"start_s": round(repeat_start/fps, 3),
                                "end_s": round((frame_count-1)/fps, 3),
                                "duration_s": round(duration, 3),
                                "kind": "identical_160x90_decoded_frames"})
    if current_black_start is not None:
        black_runs.append({"start_s": round(current_black_start/fps, 3),
                           "end_s": round((frame_count-1)/fps, 3),
                           "duration_s": round((frame_count-current_black_start)/fps, 3)})

    ordered_samples = list(metrics_by_sample.values())
    # Frame-difference candidates are ranked. Their interpretation is
    # deliberately left open because a cut and a flash can look alike.
    diffs = [x[0] for x in frame_diff_peaks]
    median = statistics.median(diffs) if diffs else 0.
    mad = statistics.median([abs(x-median) for x in diffs]) if diffs else 0.
    cutoff = max(16., median+7.*max(mad, .8))
    jumps = sorted(
        ({"time_s": round(i/fps, 3), "mean_abs_luma_change": round(d, 2),
          "candidate": "cut_or_flash_or_fast_motion_candidate"}
         for d, i in frame_diff_peaks if d >= cutoff),
        key=lambda x: x["mean_abs_luma_change"], reverse=True)[:80]
    jumps.sort(key=lambda x: x["time_s"])
    marked_samples: set[int] = set()
    for event in jumps:
        nearest = min(range(len(ordered_samples)),
                      key=lambda j: abs(ordered_samples[j]["time_s"] -
                                       event["time_s"]))
        marked_samples.add(nearest)

    sheet_names = build_tiles(selected, args.width, out)
    csv_name = "segments.csv"
    fieldnames = [
        "start_s", "end_s", "sample_time_s", "frame",
        "mean_luminance_0_255", "highlights_over_245_pct",
        "mean_saturation_0_1", "shadows_under_16_pct",
        "frame_diff_mean_0_255", "screen_shift_px",
        "scale_change_pct", "rotation_deg", "flow_inlier_ratio",
        "motion_candidate", "cut_or_transition_candidate",
        "human_written_scene_or_lyric_meaning",
        "visible_text_and_its_surface_or_occlusion",
        "character_action_and_pose_rise_fall",
        "visual_element_matched_to_beat",
        "transition_in_start_s", "transition_in_end_s",
        "transition_out_start_s", "transition_out_end_s",
        "atlas_page", "atlas_cell",
    ]
    with (out/csv_name).open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for i, sample in enumerate(ordered_samples):
            flow = sample.get("flow") or {}
            jump = sample.get("frame_diff_mean_0_255")
            atlas_page = i//15+1
            atlas_cell = (i%15)+1
            writer.writerow({
                "start_s": sample["time_s"],
                "end_s": round(min(duration_hint or frame_count/fps,
                                    sample["time_s"]+args.interval), 3),
                "sample_time_s": sample["time_s"],
                "frame": sample["frame"],
                "mean_luminance_0_255": sample["mean_luminance_0_255"],
                "highlights_over_245_pct": sample["highlights_over_245_pct"],
                "mean_saturation_0_1": sample["mean_saturation_0_1"],
                "shadows_under_16_pct": sample["shadows_under_16_pct"],
                "frame_diff_mean_0_255": sample["frame_diff_mean_0_255"],
                "screen_shift_px": flow.get("screen_shift_px"),
                "scale_change_pct": flow.get("scale_change_pct"),
                "rotation_deg": flow.get("rotation_deg"),
                "flow_inlier_ratio": flow.get("inlier_ratio"),
                "motion_candidate": flow.get("candidate"),
                "cut_or_transition_candidate": (
                    "inspect_candidate" if i in marked_samples else ""),
                # blank, human-editable editorial columns
                "human_written_scene_or_lyric_meaning": "",
                "visible_text_and_its_surface_or_occlusion": "",
                "character_action_and_pose_rise_fall": "",
                "visual_element_matched_to_beat": "",
                "transition_in_start_s": "",
                "transition_in_end_s": "",
                "transition_out_start_s": "",
                "transition_out_end_s": "",
                "atlas_page": sheet_names[atlas_page-1],
                "atlas_cell": atlas_cell,
            })

    # Exclude private implementation arrays from the public JSON.
    samples = []
    for row in ordered_samples:
        samples.append({k:v for k,v in row.items() if k != "_gray"})
    duration_actual = frame_count/fps if fps else 0.
    summary = {
        "input_name": src.name,
        "input_size_bytes": src.stat().st_size,
        "decoder": "imageio-ffmpeg sequential FFmpeg decode",
        "metadata": {
            "width": width, "height": height,
            "reported_fps": fps_reported,
            "reported_duration_s": duration_hint,
            "decoded_frames": frame_count,
            "decoded_duration_s": round(duration_actual, 4),
            "decoded_last_frame_time_s": round(max_timestamp or 0., 4),
            "frame_count_difference_from_reported_estimate":
                (frame_count-round(duration_hint*fps)
                 if duration_hint else None),
        },
        "analysis": {
            "sample_interval_s": args.interval,
            "flow_calculation_interval_s": round(period/fps, 3),
            "metric_definitions": {
                "mean_luminance_0_255": "96x54 frame mean luma",
                "highlights_over_245_pct": "share of pixels with HSV value >245",
                "mean_saturation_0_1": "mean HSV saturation / 255",
                "shadows_under_16_pct": "share of pixels with luma <16",
                "black_frame_heuristic": f"160x90 mean luma <= {near_black_cutoff}",
                "identical_frame_heuristic":
                    "identical 160x90 decoded frames lasting >=0.40 s",
                "change_candidate_threshold": round(cutoff, 3),
            },
            "sample_count": len(ordered_samples),
            "suspected_black_frame_count": suspected_black,
            "black_frame_runs": black_runs[:100],
            "low_resolution_identical_frame_count": lowres_same_frames,
            "suspected_freeze_runs": freeze_runs[:100],
            "change_candidates": jumps,
            "all_motion_and_cut_events_are_visual_candidates":
                "Review the atlas. Translation, zoom and rotation are relative screen motion, not semantic camera labels.",
        },
        "outputs": {
            "atlases": sheet_names,
            "segments_csv": csv_name,
            "summary_json": "summary.json",
        },
        "samples": samples,
    }
    (out/"summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8")
    print(json.dumps({
        "decoded_frames": frame_count,
        "fps": fps,
        "duration_s": round(duration_actual, 3),
        "samples": len(selected),
        "atlases": len(sheet_names),
        "suspicious_black_frames": suspected_black,
        "freeze_runs": len(freeze_runs),
        "change_candidates": len(jumps),
        "out": str(out),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, ValueError, FileNotFoundError) as exc:
        print(f"inspect_mv: {exc}", file=sys.stderr)
        raise SystemExit(2)


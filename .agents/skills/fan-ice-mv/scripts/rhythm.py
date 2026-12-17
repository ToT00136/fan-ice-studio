#!/usr/bin/env python3
"""Beat and edit cue analysis for local audio/video media.

Only writes a new output directory. Audio is decoded through imageio-ffmpeg's
FFmpeg binary. Nothing is uploaded and source absolute paths are not recorded.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from scipy import ndimage, signal


ANALYSIS_SR = 12_000
HOP = 60  # 200 Hz analysis grid, shared with the exported envelope
ENV_RATE = 200
FFT_SIZE = 1024
BANDS = ((30.0, 200.0), (200.0, 2_000.0), (2_000.0, 6_000.0))
BAND_NAMES = ("low", "mid", "high")


def decode_audio(input_path: Path) -> np.ndarray:
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    command = [
        ffmpeg, "-hide_banner", "-loglevel", "error",
        "-i", str(input_path),
        "-map", "0:a:0", "-vn", "-ac", "1",
        "-ar", str(ANALYSIS_SR), "-f", "f32le", "pipe:1",
    ]
    try:
        result = subprocess.run(command, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, check=False)
    except OSError as exc:
        raise RuntimeError(f"Could not start the audio decoder: {exc}") from exc
    if result.returncode:
        message = result.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(message or "Audio decoding failed.")
    audio = np.frombuffer(result.stdout, dtype="<f4").copy()
    if audio.size == 0:
        raise RuntimeError("The input contains no decodable audio stream.")
    if not np.all(np.isfinite(audio)):
        audio = np.nan_to_num(audio, copy=False)
    return audio


def build_features(audio: np.ndarray):
    duration = float(audio.size / ANALYSIS_SR)
    rate = ANALYSIS_SR / HOP
    _, frame_times, stft = signal.stft(
        audio, fs=ANALYSIS_SR, window="hann", nperseg=FFT_SIZE,
        noverlap=FFT_SIZE - HOP, nfft=FFT_SIZE, detrend=False,
        return_onesided=True, boundary="zeros", padded=True,
        scaling="spectrum",
    )
    magnitude = np.abs(stft).astype(np.float32, copy=False)
    frequencies = np.fft.rfftfreq(FFT_SIZE, 1.0 / ANALYSIS_SR)

    # Log spectral flux emphasizes newly arriving energy while limiting
    # sustained harmonic tones.
    log_magnitude = np.log1p(magnitude * 1_000.0)
    flux = np.maximum(np.diff(log_magnitude, axis=1), 0.0).sum(axis=0)
    if flux.size:
        sigma = 1.0 if flux.size > 8 else 0.0
        if sigma:
            flux = ndimage.gaussian_filter1d(flux, sigma=sigma)
        base_width = max(9, int(round(rate * 0.8)) | 1)
        base_width = min(base_width, flux.size if flux.size % 2 else max(1, flux.size - 1))
        if base_width >= 3:
            baseline = ndimage.median_filter(flux, size=base_width, mode="nearest")
            flux = np.maximum(flux - baseline, 0.0)
    flux = np.asarray(flux, dtype=np.float64)
    if flux.size:
        fmax = float(np.max(flux))
        if fmax > 0:
            flux /= fmax

    # Keep per-band log-energy for section detection and the exported
    # 200-Hz animation envelope.
    band_frames = np.zeros((len(BANDS), len(frame_times)), dtype=np.float32)
    for band_index, (lo, hi) in enumerate(BANDS):
        mask = (frequencies >= lo) & (frequencies < hi)
        if np.any(mask):
            power = np.mean(np.square(magnitude[mask], dtype=np.float32), axis=0)
            band_frames[band_index] = np.log1p(power * 1_000_000.0)
    total_energy = np.sqrt(np.mean(np.square(audio, dtype=np.float64)))
    return duration, rate, frame_times, flux, band_frames, total_energy


def autocorrelation_candidates(flux: np.ndarray, rate: float):
    if flux.size < int(rate * 2) or float(np.std(flux)) < 1e-8:
        return []
    centered = flux - np.mean(flux)
    correlation = signal.fftconvolve(centered, centered[::-1], mode="full")
    correlation = correlation[flux.size - 1:]
    if not correlation.size or correlation[0] <= 1e-10:
        return []
    correlation /= correlation[0]

    min_bpm, max_bpm = 50.0, 220.0
    min_lag = max(2, int(math.floor(rate * 60.0 / max_bpm)))
    max_lag = min(len(correlation) - 2,
                  int(math.ceil(rate * 60.0 / min_bpm)))
    if max_lag <= min_lag:
        return []
    peaks, _ = signal.find_peaks(correlation[min_lag:max_lag + 1])
    peaks = peaks + min_lag
    candidates = []
    for lag in peaks:
        # Sub-frame parabolic interpolation refines a 10-ms lag grid.
        left, center, right = correlation[lag - 1:lag + 2]
        denominator = float(left - 2.0 * center + right)
        delta = 0.0 if abs(denominator) < 1e-12 else float(
            0.5 * (left - right) / denominator
        )
        refined_lag = max(float(min_lag), min(float(max_lag), lag + delta))
        bpm = 60.0 * rate / refined_lag
        score = float(center)
        if score > 0.0:
            candidates.append({"bpm": bpm, "score": score, "lag_frames": refined_lag})
    candidates.sort(key=lambda item: item["score"], reverse=True)
    distinct = []
    for item in candidates:
        if all(abs(item["bpm"] / prior["bpm"] - 1.0) > 0.025 for prior in distinct):
            distinct.append(item)
    return distinct[:12]


def grid_phase(flux: np.ndarray, rate: float, duration: float, bpm: float):
    period = 60.0 / bpm
    if flux.size == 0 or np.max(flux) <= 0:
        return 0.0, 0.0, 0.0
    phases = np.arange(0.0, period, 0.002)
    scores = np.empty(phases.size, dtype=np.float64)
    for i, phase in enumerate(phases):
        times = phase + np.arange(max(1, int(math.ceil(duration / period)))) * period
        times = times[(times >= 0.0) & (times < duration)]
        indices = np.minimum(np.rint(times * rate).astype(int), flux.size - 1)
        # A small timing tolerance absorbs the analysis hop and attack shape.
        local = np.array([
            np.max(flux[max(0, idx - 1):min(flux.size, idx + 2)])
            for idx in indices if idx < flux.size
        ], dtype=np.float64)
        scores[i] = float(np.mean(local)) if local.size else 0.0
    best_i = int(np.argmax(scores))
    sorted_scores = np.sort(scores)
    median = float(np.median(scores))
    spread = float(np.percentile(scores, 90) - np.percentile(scores, 10))
    phase_confidence = float(np.clip((scores[best_i] - median) /
                                     (spread + 1e-9) / 2.5, 0.0, 1.0))
    phase = float(phases[best_i])
    # Equivalent grid origins at the end of a beat period are represented as
    # small negative offsets. Snap near-zero attacks to an exact clip-start
    # origin to avoid reporting a meaningless ~period-minus-20-ms phase.
    if phase > period * 0.5:
        phase -= period
    if abs(phase) <= 0.025:
        phase = 0.0
    elif phase < 0.0:
        phase += period
    return phase, phase_confidence, float(scores[best_i])


def select_tempo(candidates, flux, rate, duration):
    if not candidates:
        return None, 0.0, 0.0, 0.0, []
    evaluated = []
    for item in candidates:
        phase, phase_confidence, grid_strength = grid_phase(
            flux, rate, duration, item["bpm"]
        )
        # The autocorrelation finds repeated pulses. The phase fit measures
        # how consistently attacks land on those pulses. Combining both helps
        # distinguish a true beat from a strong subdivision.
        score = phase_confidence * math.sqrt(max(0.0, item["score"]))
        evaluated.append({
            **item, "phase": phase, "phase_confidence": phase_confidence,
            "grid_strength": grid_strength, "selection_score": score,
        })
    chosen = max(evaluated, key=lambda item: item["selection_score"])

    # Tempo tracking often locks to half-time. If a strong 2x pulse also has a
    # credible phase fit, prefer its dance/pop beat grid and leave both values
    # visible in the candidate list for manual review.
    if chosen["bpm"] < 80.0:
        doubles = [
            item for item in evaluated
            if 80.0 <= item["bpm"] <= 180.0
            and abs(item["bpm"] / (2.0 * chosen["bpm"]) - 1.0) <= 0.04
            and item["score"] >= chosen["score"] * 0.78
            and item["phase_confidence"] >= chosen["phase_confidence"] * 0.55
        ]
        if doubles:
            chosen = max(doubles, key=lambda item: item["selection_score"])
    return (chosen["bpm"], chosen["phase"], chosen["phase_confidence"],
            chosen["score"], evaluated)


def interp_bands(frame_times: np.ndarray, band_frames: np.ndarray, duration: float):
    count = max(1, int(math.ceil(duration * ENV_RATE)))
    out_times = np.arange(count, dtype=np.float64) / ENV_RATE
    env = np.zeros((count, len(BANDS)), dtype=np.float32)
    if frame_times.size == 0:
        return env
    for b in range(len(BANDS)):
        values = np.interp(out_times, frame_times, band_frames[b],
                           left=float(band_frames[b, 0]),
                           right=float(band_frames[b, -1]))
        lo = float(np.percentile(values, 5))
        hi = float(np.percentile(values, 95))
        if hi - lo > 1e-8:
            values = np.clip((values - lo) / (hi - lo), 0.0, 1.0)
        else:
            values = np.zeros_like(values)
        env[:, b] = values.astype(np.float32)
    return env


def frame_rms(audio: np.ndarray):
    width = int(round(ANALYSIS_SR * 0.05))
    count = int(math.ceil(audio.size / width))
    padded = np.pad(audio, (0, count * width - audio.size))
    blocks = padded.reshape(count, width).astype(np.float64)
    rms = np.sqrt(np.mean(np.square(blocks), axis=1))
    return np.arange(count, dtype=np.float64) * 0.05, rms


def detect_pauses(audio: np.ndarray, duration: float):
    times, rms = frame_rms(audio)
    if not rms.size or float(np.max(rms)) <= 1e-8:
        return ([{"start_sec": 0.0, "end_sec": round(duration, 4),
                  "duration_sec": round(duration, 4)}] if duration >= 0.15 else [])
    threshold = max(float(np.max(rms)) * 0.025, 1e-5)
    quiet = rms <= threshold
    pauses = []
    i = 0
    while i < len(quiet):
        if not quiet[i]:
            i += 1
            continue
        j = i + 1
        while j < len(quiet) and quiet[j]:
            j += 1
        start = float(times[i])
        end = min(duration, float(times[j - 1] + 0.05))
        if end - start >= 0.50:
            pauses.append({"start_sec": round(start, 4),
                           "end_sec": round(end, 4),
                           "duration_sec": round(end - start, 4)})
        i = j
    return pauses


def detect_accents(flux, rate, duration, bpm, offset):
    period = 60.0 / bpm
    first = math.ceil((0.0 - offset) / period)
    last = math.floor((duration - offset) / period)
    if last < first:
        return [], []
    indices = np.arange(first, last + 1, dtype=int)
    times = offset + indices * period
    strengths = []
    for t in times:
        idx = int(round(t * rate))
        if 0 <= idx < flux.size:
            strengths.append(float(np.max(flux[max(0, idx - 1):
                                               min(flux.size, idx + 2)])))
        else:
            strengths.append(0.0)
    strengths = np.asarray(strengths, dtype=np.float64)
    if strengths.size == 0:
        return [], []
    threshold = max(float(np.percentile(strengths, 85)),
                    float(np.mean(strengths) + 0.9 * np.std(strengths)))
    local_peaks, _ = signal.find_peaks(strengths, distance=2)
    accent_indices = {int(i) for i in local_peaks if strengths[i] >= threshold}
    # A strong event on the first visible beat has no left neighbour.
    if strengths.size and strengths[0] >= threshold:
        accent_indices.add(0)
    accents = []
    for i in sorted(accent_indices):
        accents.append({
            "time_sec": round(float(times[i]), 4),
            "beat_index": int(indices[i]),
            "strength": round(float(strengths[i]), 4),
        })
    beats = [{
        "time_sec": round(float(t), 4),
        "beat_index": int(k),
        "beat_in_bar": int(k % 4 + 1),
        "strength": round(float(s), 4),
    } for t, k, s in zip(times, indices, strengths)]
    return beats, accents


def detect_sections(band_frames: np.ndarray, frame_times: np.ndarray,
                    flux: np.ndarray, rate: float, duration: float,
                    beats: list[dict]):
    if duration < 4.0 or frame_times.size < 8:
        return []
    hop_sec = HOP / ANALYSIS_SR
    flux_times = np.arange(flux.size, dtype=np.float64) * hop_sec
    flux_sample = np.interp(frame_times, flux_times, flux, left=0.0, right=0.0)
    features = np.vstack((band_frames, flux_sample[None, :])).T.astype(np.float64)
    # Compress each feature to comparable robust units.
    for i in range(features.shape[1]):
        lo, hi = np.percentile(features[:, i], [10, 90])
        features[:, i] = (features[:, i] - lo) / max(float(hi - lo), 1e-6)
    rate_frames = np.median(np.diff(frame_times)) if frame_times.size > 1 else 0.01
    window_frames = max(2, int(round(1.0 / max(rate_frames, 1e-4))))
    novelty = np.zeros(frame_times.size, dtype=np.float64)
    for i in range(window_frames, len(frame_times) - window_frames):
        before = np.mean(features[max(0, i - 2 * window_frames):i], axis=0)
        after = np.mean(features[i:min(len(features), i + 2 * window_frames)], axis=0)
        novelty[i] = float(np.linalg.norm(after - before))
    novelty = ndimage.gaussian_filter1d(novelty, sigma=max(1.0, window_frames * 0.25))
    if np.max(novelty) <= 1e-8:
        return []
    peaks, _ = signal.find_peaks(novelty, distance=max(1, int(2.5 / rate_frames)))
    threshold = max(float(np.percentile(novelty, 80)),
                    float(np.mean(novelty) + 0.75 * np.std(novelty)))
    peaks = [int(i) for i in peaks if novelty[i] >= threshold]
    beat_times = np.array([b["time_sec"] for b in beats], dtype=np.float64)
    sections = []
    for i in peaks:
        raw_time = float(frame_times[i])
        if beat_times.size:
            raw_time = float(beat_times[np.argmin(abs(beat_times - raw_time))])
        sections.append({"time_sec": round(raw_time, 4),
                         "change_score": round(float(novelty[i]), 4)})
    sections.sort(key=lambda item: item["time_sec"])
    return sections


def write_cues(path: Path, beats, accents, sections, pauses, env, offset, duration):
    events = []
    accent_by_beat = {a["beat_index"]: a for a in accents}
    for beat in beats:
        t = beat["time_sec"]
        n = min(len(env) - 1, max(0, int(round(t * ENV_RATE))))
        events.append({
            "time_sec": t, "cue_type": "accent" if beat["beat_index"] in accent_by_beat else "beat",
            "beat_index": beat["beat_index"], "beat_in_bar": beat["beat_in_bar"],
            "strength": beat["strength"], "low": float(env[n, 0]),
            "mid": float(env[n, 1]), "high": float(env[n, 2]), "end_sec": "",
        })
    for section in sections:
        events.append({"time_sec": section["time_sec"], "cue_type": "section",
                       "beat_index": "", "beat_in_bar": "", "strength": section["change_score"],
                       "low": "", "mid": "", "high": "", "end_sec": ""})
    for pause in pauses:
        events.append({"time_sec": pause["start_sec"], "cue_type": "pause",
                       "beat_index": "", "beat_in_bar": "", "strength": 0.0,
                       "low": 0.0, "mid": 0.0, "high": 0.0,
                       "end_sec": pause["end_sec"]})
    events.sort(key=lambda row: (float(row["time_sec"]), str(row["cue_type"])))
    columns = ["time_sec", "cue_type", "beat_index", "beat_in_bar", "strength",
               "low", "mid", "high", "end_sec",
               "lyric", "action", "text_position", "camera", "transition", "notes"]
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for event in events:
            row = {key: "" for key in columns}
            row.update(event)
            for key in ("time_sec", "strength", "low", "mid", "high", "end_sec"):
                if row[key] != "":
                    row[key] = f"{float(row[key]):.4f}"
            writer.writerow(row)


def analyze(input_path: Path, out_dir: Path, manual_bpm, manual_offset):
    # Refuse every existing output directory, even an empty one. This avoids
    # clobbering a prior analysis or manually edited cue sheet.
    if out_dir.exists():
        raise FileExistsError(f"output directory already exists: {out_dir}")
    audio = decode_audio(input_path)
    duration, rate, frame_times, flux, band_frames, rms = build_features(audio)
    candidates = autocorrelation_candidates(flux, rate)
    (auto_bpm, auto_offset, auto_phase_confidence,
     auto_periodicity, evaluated_candidates) = select_tempo(
        candidates, flux, rate, duration
    )

    chosen_bpm = float(manual_bpm) if manual_bpm is not None else auto_bpm
    if chosen_bpm is None or not math.isfinite(chosen_bpm):
        # Silent/too-short input: still emit a zero envelope and pause cue.
        chosen_bpm = None
        detected_offset, phase_confidence = 0.0, 0.0
        selected_periodicity = 0.0
        offset = 0.0 if manual_offset is None else float(manual_offset)
        beats, accents = [], []
    else:
        if auto_bpm is not None and abs(chosen_bpm - auto_bpm) / auto_bpm < 1e-5:
            detected_offset = auto_offset
            phase_confidence = auto_phase_confidence
            selected_periodicity = auto_periodicity
        else:
            detected_offset, phase_confidence, _ = grid_phase(
                flux, rate, duration, chosen_bpm
            )
            selected_periodicity = max(
                (item["score"] for item in candidates
                 if min(abs(item["bpm"] - chosen_bpm),
                        abs(item["bpm"] * 2.0 - chosen_bpm),
                        abs(item["bpm"] / 2.0 - chosen_bpm)) /
                 max(chosen_bpm, 1e-6) < 0.035),
                default=0.0,
            )
        offset = detected_offset if manual_offset is None else float(manual_offset)
        beats, accents = detect_accents(
            flux, rate, duration, chosen_bpm, offset
        )

    env = interp_bands(frame_times, band_frames, duration)
    pauses = detect_pauses(audio, duration)
    sections = detect_sections(band_frames, frame_times, flux, rate,
                               duration, beats) if chosen_bpm else []
    tempo_confidence = float(np.clip(selected_periodicity, 0.0, 1.0))
    confidence = float(np.clip(
        math.sqrt(tempo_confidence * max(0.0, phase_confidence)),
        0.0, 1.0
    )) if chosen_bpm else 0.0
    half_double = []
    if chosen_bpm:
        for value, relation in ((chosen_bpm / 2.0, "half-time"),
                                (chosen_bpm * 2.0, "double-time")):
            if 30.0 <= value <= 300.0:
                nearest = min(evaluated_candidates,
                              key=lambda item: abs(item["bpm"] - value),
                              default=None)
                half_double.append({
                    "bpm": round(value, 4), "relation": relation,
                    "autocorrelation_score": round(float(nearest["score"]), 4)
                    if nearest and abs(nearest["bpm"] - value) / value < 0.04 else None,
                })

    timing = {
        "source_name": input_path.name,
        "duration_sec": round(duration, 4),
        "bpm": round(chosen_bpm, 4) if chosen_bpm else None,
        "detected_bpm": round(auto_bpm, 4) if auto_bpm else None,
        "offset_sec": round(float(offset), 4),
        "detected_offset_sec": round(float(detected_offset), 4),
        "manual_bpm": manual_bpm is not None,
        "manual_offset": manual_offset is not None,
        "confidence": round(confidence, 4),
        "tempo_confidence": round(tempo_confidence, 4),
        "phase_confidence": round(float(phase_confidence), 4),
        "confidence_method": "autocorrelation periodicity and beat-grid phase separation; 0-1 heuristic",
        "tempo_candidates": [
            {"bpm": round(float(item["bpm"]), 4),
             "autocorrelation_score": round(float(item["score"]), 4),
             "phase_confidence": round(float(item["phase_confidence"]), 4),
             "grid_strength": round(float(item["grid_strength"]), 4),
             "selection_score": round(float(item["selection_score"]), 4)}
            for item in evaluated_candidates
        ],
        "half_double_candidates": half_double,
        "beats_sec": [round(float(item["time_sec"]), 4) for item in beats],
        "beats": beats,
        "major_accents": accents,
        "section_candidates": sections,
        "pauses": pauses,
        "envelope": {
            "file": "env.npy", "rate_hz": ENV_RATE,
            "shape": [int(env.shape[0]), 3], "dtype": "float32",
            "columns": list(BAND_NAMES), "bands_hz": [list(b) for b in BANDS],
        },
        "notes": [
            "Beat phase and section changes are analysis candidates, not semantic labels.",
            "offset_sec is the first beat-grid origin relative to this media clip.",
            "No absolute source path is stored.",
        ],
    }
    out_dir.mkdir(parents=True, exist_ok=False)
    with (out_dir / "timing.json").open("w", encoding="utf-8") as handle:
        json.dump(timing, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    np.save(out_dir / "env.npy", env, allow_pickle=False)
    write_cues(out_dir / "cues.csv", beats, accents, sections, pauses,
               env, offset, duration)
    return timing


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Analyze beat grid, accents, pauses and band envelopes from local audio/video."
    )
    parser.add_argument("inputAudioOrVideo", type=Path)
    parser.add_argument("--out", required=True, type=Path,
                        help="new output directory; must not already exist")
    parser.add_argument("--bpm", type=float, default=None,
                        help="optional manual tempo in BPM")
    parser.add_argument("--offset", type=float, default=None,
                        help="optional manual beat-grid origin in seconds; use 0 to align beat 1 to clip start")
    args = parser.parse_args(argv)
    if not args.inputAudioOrVideo.is_file():
        parser.error("inputAudioOrVideo must be an existing file")
    if args.bpm is not None and not (30.0 <= args.bpm <= 300.0):
        parser.error("--bpm must be between 30 and 300")
    if args.offset is not None and not math.isfinite(args.offset):
        parser.error("--offset must be finite")
    try:
        result = analyze(args.inputAudioOrVideo, args.out, args.bpm, args.offset)
    except FileExistsError:
        parser.error(f"output directory already exists; choose a new directory: {args.out}")
    except Exception as exc:
        parser.error(str(exc))
    print(json.dumps({
        "bpm": result["bpm"], "offset_sec": result["offset_sec"],
        "confidence": result["confidence"],
        "beats": len(result["beats_sec"]),
        "accents": len(result["major_accents"]),
        "sections": len(result["section_candidates"]),
        "pauses": len(result["pauses"]),
        "out": args.out.name,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


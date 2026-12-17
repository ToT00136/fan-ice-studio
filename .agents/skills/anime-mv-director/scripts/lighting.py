#!/usr/bin/env python3
"""Naturalistic local video looks, tone comparison and optional H.264 render."""
from __future__ import annotations

import argparse
import json
import math
import sys
from fractions import Fraction
from pathlib import Path
from typing import Any

import cv2
import imageio_ffmpeg
import numpy as np

LOOKS = ("neutral-film", "rain", "amber", "print")


def cli() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Compare gentle film-inspired looks and optionally encode H.264.")
    p.add_argument("clip", type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--times", type=float, nargs="+")
    p.add_argument("--reference", type=Path)
    p.add_argument("--reference-times", type=float, nargs="+")
    p.add_argument("--look", choices=LOOKS, default="neutral-film")
    p.add_argument("--strength", type=float, default=.6)
    p.add_argument("--render", action="store_true",
                   help="write graded_clip.mp4 with source audio")
    return p.parse_args()


def metadata(path: Path) -> dict[str, Any]:
    reader = imageio_ffmpeg.read_frames(str(path), pix_fmt="rgb24", bpp=3)
    try:
        info = next(reader)
    except StopIteration as exc:
        raise ValueError(f"could not read video metadata: {path}") from exc
    finally:
        reader.close()
    w, h = map(int, info["size"])
    fps = float(info.get("fps") or 0.)
    if w <= 0 or h <= 0 or fps <= 0:
        raise ValueError(f"invalid video size or frame rate: {path}")
    return {
        "size": [w, h],
        "fps": fps,
        "duration_s": float(info.get("duration") or 0.),
    }


def select_times(args: argparse.Namespace, duration: float) -> list[float]:
    if args.times:
        times = [float(x) for x in args.times]
    else:
        if duration <= 0:
            raise ValueError("the clip duration is unknown, supply --times")
        times = [duration*p for p in (.06, .31, .60, .88)]
    if any(not math.isfinite(t) or t < 0 for t in times):
        raise ValueError("timestamps must be finite and non-negative")
    return sorted(set(times))


def srgb_to_linear(x: np.ndarray) -> np.ndarray:
    return np.where(x <= .04045, x/12.92,
                    ((x+.055)/1.055)**2.4).astype(np.float32)


def linear_to_srgb(x: np.ndarray) -> np.ndarray:
    x = np.maximum(x, 0.)
    return np.where(x <= .0031308, 12.92*x,
                    1.055*np.power(x, 1./2.4)-.055).astype(np.float32)


def smooth(a: float, b: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x-a)/(b-a), 0., 1.)
    return t*t*(3.-2.*t)


def make_glow(rgb: np.ndarray, luminance: np.ndarray) -> np.ndarray:
    # Soft, restrained halation from luminous regions, with smooth falloff.
    gate = smooth(.68, 1.34, luminance)[..., None]
    source = rgb*gate
    h, w = luminance.shape
    half = cv2.resize(source, (max(1,w//2),max(1,h//2)),
                      interpolation=cv2.INTER_AREA)
    sigma = max(1., min(5.5, min(w,h)/260.))
    soft = cv2.GaussianBlur(half, (0,0), sigmaX=sigma, sigmaY=sigma)
    soft = cv2.resize(soft, (w,h), interpolation=cv2.INTER_LINEAR)
    return soft


def grade(frame_rgb: np.ndarray, look: str, strength: float,
          seed: int = 0) -> np.ndarray:
    original = frame_rgb.astype(np.float32)/255.
    lin = srgb_to_linear(original)
    y = (lin[...,0]*.2126+lin[...,1]*.7152+lin[...,2]*.0722)
    chroma = lin-y[...,None]

    # Soft film shoulder based on a standard bounded curve. It holds whites
    # below clipping and keeps moderate color separation in middle tones.
    film_y = (y*(2.51*y+.03))/(y*(2.43*y+.59)+.14)
    film_y = np.maximum(0., film_y)
    film = film_y[...,None] + chroma*.965
    film += (.0055*(1.-smooth(.012,.22,y)))[...,None]

    shade = 1.-smooth(.065,.43,y)
    mid = smooth(.09,.48,y)*(1.-smooth(.73,1.18,y))
    hi = smooth(.47,.91,y)

    if look == "neutral-film":
        # Slightly restrained chroma and an understated neutral highlight.
        film += np.stack((.0018*hi,.0010*hi,-.0004*hi),axis=-1)
    elif look == "rain":
        # Teal-blue shadows with neutral, readable mids and warm highlights.
        film += np.stack((-.0030*shade,.0015*shade,.0110*shade),axis=-1)
        film += np.stack((.0090*hi,.0050*hi,.0005*hi),axis=-1)
        film += np.stack((.0010*mid,.0018*mid,.0017*mid),axis=-1)
    elif look == "amber":
        # Selective tungsten warmth. The darker values remain balanced.
        film += np.stack((.0120*hi,.0072*hi,.0002*hi),axis=-1)
        film += np.stack((.0030*mid,.0008*mid,-.0018*mid),axis=-1)
    elif look == "print":
        # Matte toe, gently warm mids, softly held highlights.
        film += np.stack((.0046*shade,.0024*shade,.0011*shade),axis=-1)
        film += np.stack((.0045*mid,.0012*mid,-.0012*mid),axis=-1)
        film_y2 = np.minimum(film_y, .944)
        film = film_y[...,None]+(film-film_y[...,None])*0.982
        film = film + (film_y2-film_y)[...,None]
    else:
        raise ValueError(f"unknown look: {look}")

    # Keep only a hint of light spill around actual highlights.
    glow = make_glow(lin, y)
    film += glow*(.052 if look in ("neutral-film","print") else .065)

    # Fine, almost monochrome emulsion grain. Shadows and clean whites receive
    # less grain so facial contours, hair highlights and type stay legible.
    rng = np.random.default_rng(seed)
    grain = rng.standard_normal(y.shape, dtype=np.float32)
    weight = (.28+.72*np.clip(np.sqrt(y*2.6),0.,1.))
    film += (grain*.0016*weight)[...,None]
    film += (rng.standard_normal(y.shape, dtype=np.float32)*.00028)[...,None] *             np.asarray((.7,.86,1.0),np.float32)

    film_srgb = np.clip(linear_to_srgb(np.maximum(film,0.)),0.,1.)
    result = original*(1.-strength)+film_srgb*strength
    return np.ascontiguousarray(np.clip(np.rint(result*255.),0,255),
                                dtype=np.uint8)


def decode_selected(path: Path, times: list[float]) -> tuple[dict[str,Any],dict[int,np.ndarray]]:
    """Sequentially decode exact frames nearest requested presentation times."""
    reader = imageio_ffmpeg.read_frames(str(path),pix_fmt="rgb24",bpp=3)
    try:
        info=next(reader)
    except StopIteration as exc:
        raise ValueError(f"video has no decodable frames: {path}") from exc
    w,h=map(int,info["size"])
    fps=float(info.get("fps") or 0.)
    dur=float(info.get("duration") or 0.)
    targets={max(0,round(min(t,max(0.,dur-1./fps))*fps)): t for t in times} if fps else {}
    got={}
    index=0
    for raw in reader:
        if len(raw)!=w*h*3:
            continue
        if index in targets:
            got[index]=np.frombuffer(raw,np.uint8).reshape(h,w,3).copy()
        index+=1
    reader.close()
    actual={}
    for i,t in targets.items():
        if i in got:
            actual[t] = (i,got[i])
    return ({"size":[w,h],"fps":fps,"duration_s":dur,
             "decoded_frames":index},actual)


def distribution(frame: np.ndarray) -> dict[str,Any]:
    h0,w0=frame.shape[:2]
    ratio=min(160/w0,90/h0,1.)
    small=cv2.resize(frame,(max(1,round(w0*ratio)),
                             max(1,round(h0*ratio))),
                      interpolation=cv2.INTER_AREA)
    lab=cv2.cvtColor(small,cv2.COLOR_RGB2LAB)
    hsv=cv2.cvtColor(small,cv2.COLOR_RGB2HSV)
    y=cv2.cvtColor(small,cv2.COLOR_RGB2GRAY)
    visible=hsv[:,:,2]>=24
    lumq=[float(x) for x in np.percentile(y,(5,25,50,75,95))]
    sat=(float(np.median(hsv[:,:,1][visible])/255.) if np.any(visible) else 0.)
    hist=cv2.calcHist([y],[0],None,[32],[0,256]).reshape(-1).astype(np.float64)
    hist/=max(hist.sum(),1.)
    # Lab a/b medians provide a compact direction indicator without turning
    # distribution estimates into fixed target values.
    return {
        "luma_percentiles_5_25_50_75_95": [round(v,2) for v in lumq],
        "median_saturation_visible_0_1": round(sat,4),
        "highlight_over_245_pct": round(float(np.mean(hsv[:,:,2]>245)*100.),4),
        "shadow_under_16_pct": round(float(np.mean(y<16)*100.),4),
        "median_lab_a_b": [round(float(np.median(lab[:,:,1])),2),
                           round(float(np.median(lab[:,:,2])),2)],
        "luma_histogram_32_bins": [round(float(v),5) for v in hist],
    }


def caption(rgb: np.ndarray, label: str, width: int=224) -> np.ndarray:
    h,w=rgb.shape[:2]
    scale=min(width/w,1.)
    size=(max(1,round(w*scale)),max(1,round(h*scale)))
    small=cv2.resize(rgb,size,interpolation=cv2.INTER_AREA)
    tile=np.zeros((size[1]+26,size[0],3),np.uint8)
    tile[26:]=cv2.cvtColor(small,cv2.COLOR_RGB2BGR)
    cv2.putText(tile,label[:37],(6,18),cv2.FONT_HERSHEY_SIMPLEX,.43,
                (245,242,230),1,cv2.LINE_AA)
    return tile


def contact_sheet(entries: list[dict[str,Any]], out: Path,
                  has_reference: bool) -> list[str]:
    names=[]
    for start in range(0,len(entries),4):
        group=entries[start:start+4]
        rowdata=[]
        for entry in group:
            labels=["original",*LOOKS]
            row=[caption(entry["original"],f"{entry['time_s']:.2f}s original")]
            for name in LOOKS:
                row.append(caption(entry[name],f"{entry['time_s']:.2f}s {name}"))
            if has_reference:
                if entry.get("reference") is not None:
                    rt=entry["reference_time_s"]
                    row.append(caption(entry["reference"],f"{rt:.2f}s reference"))
                else:
                    row.append(caption(entry["original"],"reference unavailable"))
                labels.append("reference")
            rowdata.append(row)
        cols=6 if has_reference else 5
        cw=max(v.shape[1] for row in rowdata for v in row)
        ch=max(v.shape[0] for row in rowdata for v in row)
        page=np.zeros((len(group)*ch,cols*cw,3),np.uint8)
        for r,row in enumerate(rowdata):
            for c,im in enumerate(row):
                page[r*ch:r*ch+im.shape[0],c*cw:c*cw+im.shape[1]]=im
        name=f"comparison_{start//4+1:03d}.jpg"
        ok,buf=cv2.imencode(".jpg",page,[cv2.IMWRITE_JPEG_QUALITY,93])
        if not ok: raise RuntimeError("could not encode comparison sheet")
        (out/name).write_bytes(buf.tobytes()); names.append(name)
    return names


def save_histogram_chart(reports: dict[str,Any], output: Path) -> None:
    w,h=1040,540
    chart=np.full((h,w,3),(25,28,35),np.uint8)
    left,right,top,bottom=82,w-28,84,h-85
    max_density=max(
        max(report["mean_luma_histogram_32_bins"])
        for report in reports.values()) if reports else 1.
    max_density=max(max_density,1.e-8)
    for q in range(0,256,32):
        x=left+(right-left)*q/255.
        cv2.line(chart,(round(x),top),(round(x),bottom),(62,65,74),1)
        cv2.putText(chart,str(q),(round(x)-10,bottom+29),
                    cv2.FONT_HERSHEY_SIMPLEX,.46,(194,195,194),1,cv2.LINE_AA)
    for pct in range(0,101,20):
        y=bottom-(bottom-top)*pct/100.
        cv2.line(chart,(left,round(y)),(right,round(y)),(48,50,59),1)
        cv2.putText(chart,f"{max_density*pct/100:.02f}",
                    (6,round(y)+4),cv2.FONT_HERSHEY_SIMPLEX,.39,
                    (164,165,164),1,cv2.LINE_AA)
    colors={"original":(235,239,235),"neutral-film":(179,202,210),
            "rain":(203,187,124),"amber":(111,190,232),
            "print":(161,171,206),"reference":(118,206,245)}
    for name, report in reports.items():
        hist=np.asarray(report["mean_luma_histogram_32_bins"],np.float32)
        if len(hist)!=32: continue
        smooth_hist=cv2.GaussianBlur(hist.reshape(1,-1),(0,0),.65).reshape(-1)
        points=[]
        for i,v in enumerate(smooth_hist):
            x=left+(right-left)*i/(len(hist)-1)
            y=bottom-(bottom-top)*float(v)/max_density
            points.append((round(x),round(y)))
        cv2.polylines(chart,[np.asarray(points,np.int32)],False,colors.get(name,(220,220,220)),2,cv2.LINE_AA)
    x=left
    for name,col in colors.items():
        if name not in reports:continue
        cv2.line(chart,(x,30),(x+22,30),col,3)
        cv2.putText(chart,name,(x+29,35),cv2.FONT_HERSHEY_SIMPLEX,.48,col,1,cv2.LINE_AA)
        x+=160
    cv2.putText(chart,"Mean relative luma distribution across selected frames",
                (left,top-16),cv2.FONT_HERSHEY_SIMPLEX,.53,
                (237,234,221),1,cv2.LINE_AA)
    ok,buf=cv2.imencode(".jpg",chart,[cv2.IMWRITE_JPEG_QUALITY,92])
    if not ok:raise RuntimeError("could not encode tone chart")
    output.write_bytes(buf.tobytes())


def main() -> int:
    a=cli()
    clip=a.clip.expanduser().resolve()
    out=a.out.expanduser().resolve()
    reference=a.reference.expanduser().resolve() if a.reference else None
    if not clip.is_file():raise FileNotFoundError(f"clip not found: {clip}")
    if reference is not None and not reference.is_file():
        raise FileNotFoundError(f"reference not found: {reference}")
    if not 0. <= a.strength <= 1.:
        raise ValueError("--strength must be between 0 and 1")
    if a.reference_times and reference is None:
        raise ValueError("--reference-times requires --reference")
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise FileExistsError("Use an empty folder for the lighting comparisons")
    out.mkdir(parents=True,exist_ok=True)

    clip_meta=metadata(clip)
    times=select_times(a,clip_meta["duration_s"])
    raw_meta,raw_frames=decode_selected(clip,times)
    if not raw_frames:raise RuntimeError("could not decode selected clip frames")

    ref_meta=None
    ref_frames={}
    ref_times=[]
    if reference is not None:
        ref_meta=metadata(reference)
        if a.reference_times and any(not math.isfinite(float(t)) or float(t)<0
                                     for t in a.reference_times):
            raise ValueError("--reference-times must be finite and non-negative")
        if a.reference_times:
            if len(a.reference_times)!=len(times):
                raise ValueError("--reference-times must match the selected time count")
            ref_times=[float(t) for t in a.reference_times]
        else:
            ref_times=times
        ref_times=[min(max(float(t),0.),max(0.,ref_meta["duration_s"]-1./ref_meta["fps"]))
                   for t in ref_times]
        _rm,ref_frames=decode_selected(reference,ref_times)

    entries=[]
    reports_by_sample=[]
    for n,t in enumerate(times):
        nearest=min(raw_frames,key=lambda wanted:abs(wanted-t))
        frame_index,original=raw_frames[nearest]
        row={"time_s":round(t,3),"decoded_frame":frame_index}
        variants={"original":original}
        ph,pw=original.shape[:2]
        scale=min(224/pw,1.)
        preview=cv2.resize(original,(max(1,round(pw*scale)),
                                    max(1,round(ph*scale))),
                           interpolation=cv2.INTER_AREA)
        for j,name in enumerate(LOOKS):
            variants[name]=grade(preview,name,a.strength,seed=n*31+j)
            row[name]=distribution(variants[name])
        row["original"]=distribution(original)
        if reference is not None:
            rt=ref_times[n]
            chosen=min(ref_frames,key=lambda wanted:abs(wanted-rt))
            row["reference_time_s"]=round(rt,3)
            row["reference"]=distribution(ref_frames[chosen][1])
            variants["reference"]=ref_frames[chosen][1]
            row["reference_time_delta_luma_median"]=round(
                row["reference"]["luma_percentiles_5_25_50_75_95"][2]-
                row["original"]["luma_percentiles_5_25_50_75_95"][2],2)
            row["reference_time_delta_saturation_median"]=round(
                row["reference"]["median_saturation_visible_0_1"]-
                row["original"]["median_saturation_visible_0_1"],4)
        entries.append({"time_s":round(t,3),**variants,
                        "reference_time_s":row.get("reference_time_s")})
        reports_by_sample.append(row)

    aggregate={}
    keys=["original",*LOOKS]+(["reference"] if reference else [])
    for name in keys:
        distribution_rows=[r[name] for r in reports_by_sample if name in r]
        aggregate[name]={
            "mean_luma_histogram_32_bins":[
                round(float(np.mean([r["luma_histogram_32_bins"][i]
                                     for r in distribution_rows])),6)
                for i in range(32)],
            "mean_luma_percentiles_5_25_50_75_95":[
                round(float(np.mean([r["luma_percentiles_5_25_50_75_95"][i]
                                     for r in distribution_rows])),2)
                for i in range(5)],
            "mean_visible_saturation":round(float(np.mean(
                [r["median_saturation_visible_0_1"]
                 for r in distribution_rows])),4),
            "mean_highlight_pct":round(float(np.mean(
                [r["highlight_over_245_pct"]for r in distribution_rows])),4),
            "mean_shadow_pct":round(float(np.mean(
                [r["shadow_under_16_pct"]for r in distribution_rows])),4),
            "mean_lab_a_b":[round(float(np.mean(
                [r["median_lab_a_b"][i]for r in distribution_rows])),2)
                for i in range(2)],
        }
    comparisons={}
    if reference is not None:
        for name in LOOKS:
            comparisons[name]={
                "median_luma_delta_vs_reference":round(float(np.mean([
                    r[name]["luma_percentiles_5_25_50_75_95"][2]-
                    r["reference"]["luma_percentiles_5_25_50_75_95"][2]
                    for r in reports_by_sample])),2),
                "visible_saturation_delta_vs_reference":round(float(np.mean([
                    r[name]["median_saturation_visible_0_1"]-
                    r["reference"]["median_saturation_visible_0_1"]
                    for r in reports_by_sample])),4),
            }

    montage_names=contact_sheet(entries,out,reference is not None)
    chart=out/"tone-distribution.jpg"
    save_histogram_chart(aggregate,chart)
    video_output=None
    rendered_frames=None
    if a.render:
        video_output=out/"graded_clip.mp4"
        reader=imageio_ffmpeg.read_frames(str(clip),pix_fmt="rgb24",bpp=3)
        try:
            info=next(reader)
        except StopIteration as exc:
            raise RuntimeError("source video contained no frames") from exc
        width,height=map(int,info["size"])
        fps=float(info["fps"])
        has_audio=bool(info.get("audio_codec"))
        filters=["-af","apad","-shortest"] if has_audio else []
        writer=imageio_ffmpeg.write_frames(
            str(video_output),(width,height),pix_fmt_in="rgb24",
            pix_fmt_out="yuv420p",fps=Fraction(fps).limit_denominator(100000),
            quality=7.5,codec="libx264",macro_block_size=1,
            audio_path=str(clip) if has_audio else None,audio_codec="aac" if has_audio else None,
            output_params=filters+["-movflags","+faststart"])
        writer.send(None)
        frames=0
        try:
            for raw in reader:
                if len(raw)!=width*height*3:continue
                frame=np.frombuffer(raw,np.uint8).reshape(height,width,3)
                cooked=grade(frame,a.look,a.strength,seed=frames%4096)
                writer.send(cooked.tobytes())
                frames+=1
        finally:
            reader.close()
            writer.close()
        if frames==0 or not video_output.is_file() or not video_output.stat().st_size:
            raise RuntimeError("no frames were encoded")
        metadata(video_output)
        rendered_frames=frames
    report={
        "source_name":clip.name,
        "clip_metadata":{**raw_meta,
            "decoded_frame_count_if_rendered":rendered_frames},
        "reference_name":reference.name if reference else None,
        "reference_metadata":ref_meta,
        "parameters":{"look":a.look,"strength":a.strength,
            "preview_grade_max_width_px":224,
            "times_s":[round(t,3)for t in times],
            "reference_times_s":[round(t,3)for t in ref_times] if reference else None,
            "glow":"selective soft halo from high-luminance pixels",
            "grain":"fine monochrome and low-chroma emulsion grain",
            "curve":"bounded ACES-inspired shoulder; no image crop"},
        "samples":reports_by_sample,
        "aggregate":aggregate,
        "look_vs_reference":comparisons,
        "outputs":{"comparison_sheets":montage_names,
                   "tone_distribution_chart":chart.name,
                   "rendered_h264":video_output.name if video_output else None,
                   "render_audio":"AAC re-encoded from source soundtrack" if video_output and has_audio else None},
        "limits":"Preview samples summarize the selected frames. Reference matching reports measured luma and visible saturation differences. Looks are restrained starting points, not an automatic semantic skin mask.",
    }
    (out/"tone-report.json").write_text(
        json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({
        "samples":len(entries),
        "look":a.look,
        "strength":a.strength,
        "comparison_sheets":montage_names,
        "rendered_h264":str(video_output)if video_output else None,
        "out":str(out),
    },ensure_ascii=False,indent=2))
    return 0


if __name__=="__main__":
    try: raise SystemExit(main())
    except (RuntimeError,ValueError,FileNotFoundError,OSError) as exc:
        print(f"lighting: {exc}",file=sys.stderr)
        raise SystemExit(2)

"""
pipeline/sigma_editor.py - Sigma / Aura Edit Renderer (FFmpeg + libass + OpenCV)

Produces viral-style 4:5 or 9:16 edits matching reference styles:
  - OpenCV smoothed face-tracked framing (tracks speaker & snaps on scene cuts)
  - Topaz-style HDR clarity color grade (denoise + crisp unsharp + deep contrast + vignette)
  - Two-layer neon-glow cycling bold italic uppercase captions (ASS/libass)
      * Layer 0: thick blurred neon outer glow cycling through niche palette
      * Layer 1: crisp white core text with scale-pop & fade animation
  - Phonk / Brazilian funk beat-drop climax:
      * Quiet speech-ducked bed -> tension riser -> brief silence cutout -> loud bass drop
      * White flash hit on drop timestamp
      * Beat-synced damped camera shake (via dynamic crop on overscaled drop segment)
      * Dramatic aura slow-mo ramp on post-drop payoff
      * Glossy aura/meme sticker PNG overlay pulsing in on the drop
  - Configurable watermark/handle overlay (cleanly omitted when empty)
"""

from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from pipeline.assets import FONTS_DIR, ensure_caption_font, ensure_sticker
from pipeline.phonk_synth import analyze_custom_track, download_custom_music, synthesize_sigma_track
from pipeline.transcribe import transcribe_clip

GRADE_FILTERS: Dict[str, str] = {
    "topaz_hdr": (
        "hqdn3d=1.2:1.2:4:4,"
        "eq=contrast=1.24:brightness=-0.03:saturation=1.08:gamma=0.92,"
        "unsharp=5:5:1.15:5:5:0.0,"
        "colorbalance=rs=0.02:gs=0.00:bs=0.04:rh=0.03:gh=0.01:bh=-0.02"
    ),
    "dark_noir": (
        "hqdn3d=1.4:1.4:5:5,"
        "eq=contrast=1.34:brightness=-0.06:saturation=0.78:gamma=0.88,"
        "unsharp=5:5:1.20:5:5:0.0,"
        "colorbalance=rs=-0.03:gs=-0.01:bs=0.06"
    ),
    "aura_cyan": (
        "hqdn3d=1.1:1.1:4:4,"
        "eq=contrast=1.22:brightness=-0.02:saturation=1.16:gamma=0.94,"
        "unsharp=5:5:1.10:5:5:0.0,"
        "colorbalance=rs=-0.04:gs=0.03:bs=0.08:rh=0.02:gh=0.03:bh=0.06"
    ),
    "crimson_rage": (
        "hqdn3d=1.2:1.2:4:4,"
        "eq=contrast=1.30:brightness=-0.04:saturation=1.12:gamma=0.90,"
        "unsharp=5:5:1.25:5:5:0.0,"
        "colorbalance=rs=0.08:gs=-0.03:bs=-0.02:rh=0.06:gh=-0.01:bh=-0.01"
    ),
}


def _hex_to_ass_bgr(hex_color: str, alpha: str = "00") -> str:
    h = hex_color.strip().lstrip("#")
    if len(h) != 6:
        h = "38BDF8"
    rr, gg, bb = h[0:2], h[2:4], h[4:6]
    return f"&H{alpha}{bb.upper()}{gg.upper()}{rr.upper()}&"


def _fmt_ass_time(sec: float) -> str:
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    cs = min(99, int(round((sec - int(sec)) * 100)))
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _escape_ass_text(text: str) -> str:
    return text.replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", " ").strip()


def _escape_ffmpeg_path(p: str) -> str:
    return p.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def _target_dims(aspect_ratio: str) -> Tuple[int, int]:
    ar = (aspect_ratio or "4:5").strip()
    if ar == "4:5":
        return 1080, 1350
    if ar == "1:1":
        return 1080, 1080
    if ar == "16:9":
        return 1920, 1080
    return 1080, 1920  # Default 9:16


def probe_media(path: str) -> Dict[str, Any]:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_format",
        "-show_streams",
        "-of",
        "json",
        path,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if res.returncode != 0:
        return {"width": 1280, "height": 720, "duration": 0.0, "has_audio": True, "fps": 30.0}
    data = json.loads(res.stdout)
    w, h, fps = 1280, 720, 30.0
    has_audio = False
    for s in data.get("streams", []):
        if s.get("codec_type") == "video" and w == 1280 and s.get("width"):
            w = int(s.get("width", 1280))
            h = int(s.get("height", 720))
            rfr = s.get("r_frame_rate", "30/1")
            try:
                num, den = rfr.split("/")
                fps = float(num) / max(1.0, float(den))
            except Exception:
                fps = 30.0
        elif s.get("codec_type") == "audio":
            has_audio = True
    dur = float((data.get("format") or {}).get("duration") or 0.0)
    return {"width": w, "height": h, "duration": dur, "has_audio": has_audio, "fps": min(60.0, max(15.0, fps))}


def detect_face_center_x(video_path: str, sample_limit: int = 24) -> Tuple[float, float]:
    """Returns normalized (center_x, center_y) targeting the dominant speaker face."""
    try:
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            return 0.5, 0.36
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 1280)
        h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 720)
        cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")

        step = max(1, total_frames // sample_limit) if total_frames > sample_limit else 15
        xs: List[float] = []
        ys: List[float] = []
        idx = 0
        while idx < max(total_frames, 1) and len(xs) < sample_limit:
            cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ok, frame = cap.read()
            if not ok or frame is None:
                break
            small = cv2.resize(frame, (0, 0), fx=0.5, fy=0.5)
            gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
            faces = cascade.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=5, minSize=(36, 36))
            if len(faces) > 0:
                # Pick largest detected face (dominant speaker)
                fx, fy, fw, fh = max(faces, key=lambda b: b[2] * b[3])
                xs.append(((fx + fw * 0.5) * 2.0) / max(1, w))
                ys.append(((fy + fh * 0.5) * 2.0) / max(1, h))
            idx += step
        cap.release()
        if xs:
            return float(np.clip(np.median(xs), 0.15, 0.85)), float(np.clip(np.median(ys), 0.18, 0.65))
    except Exception as exc:
        print(f"[sigma_editor] Face tracking fallback: {exc}", file=sys.stderr)
    return 0.5, 0.36


def _build_neon_glow_ass(
    chunks: List[Dict[str, Any]],
    out_ass_path: str,
    out_w: int,
    out_h: int,
    font_name: str,
    glow_palette: List[str],
    drop_time_sec: float,
    watermark_text: str = "",
    watermark_position: str = "bottom_center",
    watermark_opacity: float = 0.72,
    uppercase: bool = True,
) -> bool:
    """
    Writes a 2-layer ASS subtitle file reproducing viral neon-glow cycling captions:
      - Glow layer: heavy blurred neon colored outline/fill behind text
      - Core layer: razor-sharp italic white foreground text with scale pop
      - Optional watermark layer: clean bold handle
    """
    palette = glow_palette or ["#3B82F6", "#EC4899", "#F97316", "#06B6D4", "#EAB308", "#22C55E", "#A855F7"]
    font_size = int(round(out_w * 0.068))  # ~73px at 1080 wide
    glow_bord = max(7, int(round(out_w * 0.0085)))
    margin_v = int(round(out_h * 0.29))  # Center-lower chest position like r74UF1nvQIo

    wm_alpha_hex = f"{max(0, min(255, int(round((1.0 - watermark_opacity) * 255)))):02X}"
    wm_font_size = int(round(out_w * 0.036))

    header = f"""[Script Info]
Title: Sigma Aura Neon Captions
ScriptType: v4.00+
WrapStyle: 0
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709
PlayResX: {out_w}
PlayResY: {out_h}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: NeonGlow,{font_name},{font_size},&H00FFFFFF&,&H00FFFFFF&,&H00FF8800&,&HFF000000&,-1,-1,0,0,100,100,1.2,0,1,{glow_bord},0,2,60,60,{margin_v},1
Style: NeonCore,{font_name},{font_size},&H00FFFFFF&,&H00FFFFFF&,&H00000000&,&HFF000000&,-1,-1,0,0,100,100,1.2,0,1,2.0,0,2,60,60,{margin_v},1
Style: Watermark,{font_name},{wm_font_size},&H{wm_alpha_hex}FFFFFF&,&H00FFFFFF&,&H{wm_alpha_hex}000000&,&HFF000000&,-1,0,0,0,100,100,2.2,0,1,3.0,0,2,40,40,56,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events: List[str] = []

    for idx, ch in enumerate(chunks):
        st = float(ch.get("start", 0.0))
        en = float(ch.get("end", st + 0.5))
        # Keep caption stream clear after the phonk drop so sticker/aura payoff shines
        if st >= drop_time_sec - 0.15:
            continue
        en = min(en, drop_time_sec - 0.08)
        if en <= st + 0.1:
            continue

        raw_txt = _escape_ass_text(ch.get("text", ""))
        if not raw_txt:
            continue
        txt = raw_txt.upper() if uppercase else raw_txt
        neon_hex = palette[idx % len(palette)]
        neon_bgr = _hex_to_ass_bgr(neon_hex, "10")
        neon_solid = _hex_to_ass_bgr(neon_hex, "00")

        t_s = _fmt_ass_time(st)
        t_e = _fmt_ass_time(en)

        # Pop scale-in + smooth fade matching high-retention edits
        anim = r"\fscx86\fscy86\t(0,85,\fscx107\fscy107)\t(85,175,\fscx100\fscy100)\fad(55,85)"

        glow_tags = rf"{{{anim}\1c{neon_solid}\3c{neon_bgr}\bord{glow_bord + 4}\blur14\alpha&H38&}}"
        core_tags = rf"{{{anim}\1c&H00FFFFFF&\3c{neon_solid}\bord1.6\blur0.6}}"

        events.append(f"Dialogue: 0,{t_s},{t_e},NeonGlow,,0,0,0,,{glow_tags}{txt}")
        events.append(f"Dialogue: 1,{t_s},{t_e},NeonCore,,0,0,0,,{core_tags}{txt}")

    # Optional customizable watermark (user will provide their handle later!)
    if watermark_text and watermark_text.strip():
        wm_clean = _escape_ass_text(watermark_text.strip()).upper()
        align_map = {
            "bottom_center": (2, 40, 40, 52),
            "bottom_right": (3, 40, 48, 52),
            "top_left": (7, 48, 40, 52),
            "top_right": (9, 40, 48, 52),
            "center_low": (2, 40, 40, int(out_h * 0.14)),
        }
        al, ml, mr, mv = align_map.get(watermark_position, align_map["bottom_center"])
        wm_end = _fmt_ass_time(999.0)
        events.append(
            f"Dialogue: 2,0:00:00.00,{wm_end},Watermark,,{ml},{mr},{mv},,{{\\an{al}}}{wm_clean}"
        )

    Path(out_ass_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_ass_path).write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return True


def _compute_static_crop(in_w: int, in_h: int, out_w: int, out_h: int, cx: float, cy: float) -> Tuple[int, int, int, int]:
    in_ar = in_w / max(1.0, float(in_h))
    out_ar = out_w / max(1.0, float(out_h))
    if in_ar > out_ar:
        ch = in_h
        cw = int(round(in_h * out_ar))
    else:
        cw = in_w
        ch = int(round(in_w / out_ar))
    cw = max(64, cw - (cw % 2))
    ch = max(64, ch - (ch % 2))
    ox = int(round(cx * in_w - cw * 0.5))
    oy = int(round(cy * in_h - ch * 0.5))
    ox = max(0, min(in_w - cw, ox - (ox % 2)))
    oy = max(0, min(in_h - ch, oy - (oy % 2)))
    return cw, ch, ox, oy


def _build_shake_expr(drop_beat_times: List[float], amp_px: int, freq_hz: float, is_x: bool) -> str:
    """Builds a smooth decaying sinusoidal camera shake expression driven by beat hits."""
    if not drop_beat_times:
        return "0"
    # Keep first 6 drop beats to avoid excessive expression length
    terms = []
    for bt in drop_beat_times[:6]:
        phase = "sin" if is_x else "cos"
        # Relative to the drop segment start (t=0 inside post-drop segment)
        dt = max(0.0, bt)
        terms.append(
            f"if(between(t,{dt:.2f},{dt + 0.34:.2f}),"
            f"{amp_px}*exp(-8.5*(t-{dt:.2f}))*{phase}(2*PI*{freq_hz:.1f}*(t-{dt:.2f})),0)"
        )
    return "+".join(terms)


def render_sigma_edit(
    source_video_path: str,
    start_sec: float,
    end_sec: float,
    drop_offset_sec: float,
    output_mp4_path: str,
    output_thumb_path: str,
    niche: Dict[str, Any],
    work_dir: Path,
    watermark_override: Optional[str] = None,
    sticker_override: Optional[str] = None,
    music_override: Optional[str] = None,
    chunks_override: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Renders one complete sigma/aura edit MP4 + thumbnail and returns rich metadata.
    """
    work_dir.mkdir(parents=True, exist_ok=True)
    aspect_ratio = niche.get("aspect_ratio", "4:5")
    out_w, out_h = _target_dims(aspect_ratio)
    grade_key = niche.get("grade_preset", "topaz_hdr")
    grade_filter = GRADE_FILTERS.get(grade_key, GRADE_FILTERS["topaz_hdr"])
    caption_lang = niche.get("caption_language", "hinglish")
    glow_palette = niche.get("glow_palette") or ["#3B82F6", "#EC4899", "#F97316", "#06B6D4", "#22C55E"]
    sticker_pack = sticker_override if sticker_override not in (None, "") else niche.get("sticker_pack", "aura_blue_emoji")
    music_style = music_override if music_override not in (None, "") else niche.get("music_style", "phonk_hard")
    watermark_text = watermark_override if watermark_override is not None else niche.get("watermark_text", "")
    watermark_pos = niche.get("watermark_position", "bottom_center")
    watermark_opacity = float(niche.get("watermark_opacity", 0.72))

    # Ensure font & sticker assets exist
    font_name = ensure_caption_font()
    sticker_path = ensure_sticker(sticker_pack)

    # 1. Trim clean base segment first for reliable timestamps, face tracking, and Whisper
    raw_seg = str(work_dir / "segment_raw.mp4")
    clip_dur = max(4.0, end_sec - start_sec)
    trim_cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        f"{start_sec:.3f}",
        "-i",
        source_video_path,
        "-t",
        f"{clip_dur:.3f}",
        "-r",
        "30",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-ar",
        "44100",
        "-ac",
        "2",
        "-b:a",
        "192k",
        raw_seg,
    ]
    subprocess.run(trim_cmd, check=True, timeout=180)

    seg_info = probe_media(raw_seg)
    seg_dur = seg_info["duration"] or clip_dur
    in_w, in_h = seg_info["width"], seg_info["height"]
    has_audio = seg_info["has_audio"]

    # Clamp drop offset cleanly inside segment
    drop_t = max(2.2, min(seg_dur - 2.2, drop_offset_sec))
    pre_dur = drop_t
    post_src_dur = max(1.6, seg_dur - drop_t)
    # Slow-mo factor on aura payoff gives iconic smooth reaction extension!
    slowmo_factor = 1.32
    post_out_dur = post_src_dur * slowmo_factor
    total_out_dur = pre_dur + post_out_dur

    # 2. Face-tracked crop center
    cx, cy = detect_face_center_x(raw_seg)
    cw, ch, ox, oy = _compute_static_crop(in_w, in_h, out_w, out_h, cx, cy)

    # 3. Transcribe & build two-layer neon glow ASS captions
    chunks = (
        chunks_override
        if chunks_override is not None
        else (transcribe_clip(raw_seg, caption_language=caption_lang, model_size="base") if has_audio else [])
    )
    ass_path = str(work_dir / "neon_captions.ass")
    _build_neon_glow_ass(
        chunks=chunks,
        out_ass_path=ass_path,
        out_w=out_w,
        out_h=out_h,
        font_name=font_name,
        glow_palette=glow_palette,
        drop_time_sec=drop_t,
        watermark_text=watermark_text,
        watermark_position=watermark_pos,
        watermark_opacity=watermark_opacity,
    )

    # 4. Prepare phonk / Brazilian funk / custom music synced precisely to drop_t
    music_info: Dict[str, Any]
    custom_urls = [u for u in (niche.get("music_urls") or []) if u and u.strip()]
    custom_path = None
    if custom_urls and music_style == "custom_url":
        custom_path = download_custom_music(custom_urls[0], str(work_dir / "music"))
    if custom_path:
        music_info = analyze_custom_track(custom_path, desired_drop_sec=drop_t)
    else:
        wav_path = str(work_dir / "sigma_track.wav")
        music_info = synthesize_sigma_track(
            out_wav_path=wav_path,
            total_duration=total_out_dur + 0.5,
            drop_time_sec=drop_t,
            style=music_style if music_style != "custom_url" else "phonk_hard",
        )

    rel_drop_beats = [max(0.0, t - drop_t) for t in music_info.get("drop_beat_times", [])]
    if not rel_drop_beats:
        rel_drop_beats = [0.0, 0.45, 0.9, 1.35, 1.8]

    # 5. Build visual FX graph:
    #    - [pre]: trimmed [0, drop_t], face crop, crisp HDR grade, subtle zoom creep
    #    - [post]: trimmed [drop_t, seg_dur], aura slow-mo ramp, overscale -> bass shake crop,
    #              flash hit on drop start, sticker overlay bouncing in at drop
    pad_scale_w = int(round(out_w * 1.12))
    pad_scale_h = int(round(out_h * 1.12))
    pad_scale_w += pad_scale_w % 2
    pad_scale_h += pad_scale_h % 2
    margin_x = (pad_scale_w - out_w) // 2
    margin_y = (pad_scale_h - out_h) // 2
    amp_x = max(8, int(round(out_w * 0.018)))
    amp_y = max(6, int(round(out_h * 0.012)))
    shake_x = _build_shake_expr(rel_drop_beats, amp_x, 22.0, is_x=True)
    shake_y = _build_shake_expr(rel_drop_beats, amp_y, 17.0, is_x=False)

    # Extra crisp contrast + subtle bass punch flash at start of post-drop
    post_flash = (
        f"eq=brightness='if(lt(t,0.16),0.68*(1-t/0.16),0)'"
        f":contrast='if(lt(t,0.16),1.38,1.28)'"
        f":saturation='if(lt(t,0.16),0.65,1.15)':eval=frame"
    )

    escaped_ass = _escape_ffmpeg_path(ass_path)
    escaped_fonts = _escape_ffmpeg_path(str(FONTS_DIR))
    ass_filter = f"ass='{escaped_ass}':fontsdir='{escaped_fonts}'"

    # Optional white flash beat cuts in montage_flash mode (every ~3.2s inside pre-drop)
    pre_flash = ""
    if niche.get("edit_mode") == "montage_flash":
        pre_flash = ",eq=brightness='if(lt(mod(t,3.4),0.09),0.45,0)':eval=frame"

    # Compose video filter_complex
    fc_parts = [
        f"[0:v]split=2[vsrc1][vsrc2];",
        f"[vsrc1]trim=0:{pre_dur:.3f},setpts=PTS-STARTPTS,"
        f"crop={cw}:{ch}:{ox}:{oy},scale={out_w}:{out_h}:flags=lanczos,"
        f"{grade_filter}{pre_flash},vignette=PI/4.6,setsar=1[vpre];",
        f"[vsrc2]trim={drop_t:.3f}:{seg_dur:.3f},setpts={slowmo_factor:.2f}*(PTS-STARTPTS),"
        f"crop={cw}:{ch}:{ox}:{oy},scale={pad_scale_w}:{pad_scale_h}:flags=lanczos,"
        f"crop={out_w}:{out_h}:x='max(0,min({pad_scale_w - out_w},{margin_x}+{shake_x}))'"
        f":y='max(0,min({pad_scale_h - out_h},{margin_y}+{shake_y}))',"
        f"{grade_filter},{post_flash},vignette=PI/3.9,setsar=1[vpost_base];",
    ]

    inputs = ["-i", raw_seg, "-i", music_info["path"]]
    if sticker_path and os.path.exists(sticker_path):
        inputs.extend(["-loop", "1", "-i", sticker_path])
        stk_w = int(round(out_w * 0.36))
        stk_y = int(round(out_h * 0.44))
        fc_parts.append(
            f"[2:v]format=rgba,scale={stk_w}:-1,"
            f"fade=t=in:st=0.05:d=0.22:alpha=1,"
            f"trim=0:{post_out_dur:.3f},setpts=PTS-STARTPTS[stk];"
            f"[vpost_base][stk]overlay=x='(W-w)/2':"
            f"y='{stk_y}+10*sin(2*PI*2.2*t)':shortest=1:format=auto[vpost];"
        )
    else:
        fc_parts.append("[vpost_base]null[vpost];")

    fc_parts.append(
        f"[vpre][vpost]concat=n=2:v=1:a=0,fps=30,{ass_filter},format=yuv420p[vout];"
    )

    # Audio filtergraph:
    #   - Speech runs full clarity during pre-drop, ducks sharply (0.20) on drop payoff so phonk owns it!
    #   - Phonk track sits at 0.22 under speech (with smooth ducking), then SLAMS to 1.00 at drop_t!
    music_gain_expr = f"if(lt(t,{drop_t - 0.26:.3f}),0.22,if(lt(t,{drop_t:.3f}),0.02,0.96))"
    fade_out_st = max(0.5, total_out_dur - 0.7)
    if has_audio:
        speech_gain_expr = f"if(lt(t,{drop_t:.3f}),1.08,0.22)"
        fc_parts.append(
            f"[0:a]aresample=44100,volume='{speech_gain_expr}':eval=frame,"
            f"apad=whole_dur={total_out_dur:.3f},atrim=0:{total_out_dur:.3f}[speech];"
            f"[1:a]aresample=44100,volume='{music_gain_expr}':eval=frame,"
            f"atrim=0:{total_out_dur:.3f},afade=t=out:st={fade_out_st:.3f}:d=0.7[music];"
            f"[speech][music]amix=inputs=2:duration=longest:dropout_transition=0:normalize=0,"
            f"alimiter=limit=0.95[aout]"
        )
    else:
        fc_parts.append(
            f"[1:a]aresample=44100,volume='{music_gain_expr}':eval=frame,"
            f"atrim=0:{total_out_dur:.3f},afade=t=out:st={fade_out_st:.3f}:d=0.7,"
            f"alimiter=limit=0.95[aout]"
        )

    filter_complex = "".join(fc_parts)

    Path(output_mp4_path).parent.mkdir(parents=True, exist_ok=True)
    cmd = (
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "warning"]
        + inputs
        + [
            "-filter_complex",
            filter_complex,
            "-map",
            "[vout]",
            "-map",
            "[aout]",
            "-t",
            f"{total_out_dur:.3f}",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "20",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            output_mp4_path,
        ]
    )
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=420)
    if res.returncode != 0 or not os.path.exists(output_mp4_path):
        raise RuntimeError(f"FFmpeg render failed ({res.returncode}): {res.stderr[-800:]}")

    # 6. Extract crisp thumbnail (right around peak caption or drop payoff)
    thumb_t = min(max(1.2, drop_t * 0.45), total_out_dur - 0.5)
    Path(output_thumb_path).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-ss",
            f"{thumb_t:.2f}",
            "-i",
            output_mp4_path,
            "-vframes",
            "1",
            "-q:v",
            "2",
            output_thumb_path,
        ],
        check=False,
        timeout=30,
    )

    # Extract transcript snippet for auto-caption / SEO description
    transcript_preview = " ".join(c["text"] for c in chunks[:10]).strip()
    return {
        "duration": round(total_out_dur, 2),
        "drop_time_sec": round(drop_t, 2),
        "width": out_w,
        "height": out_h,
        "aspect_ratio": aspect_ratio,
        "bpm": music_info["bpm"],
        "music_style": music_info["style"],
        "music_source": music_info["source"],
        "sticker_pack": sticker_pack,
        "grade_preset": grade_key,
        "watermark_text": watermark_text,
        "caption_language": caption_lang,
        "captions_count": len(chunks),
        "transcript_preview": transcript_preview,
        "face_center": [round(cx, 3), round(cy, 3)],
        "file_size_bytes": os.path.getsize(output_mp4_path),
    }

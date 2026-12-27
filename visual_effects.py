"""
visual_effects.py - Deterministic Visual Effects & FFmpeg Filter Pipeline

Provides modular, highly-optimized FFmpeg filtergraph builders for:
  - Cinematic Color Grading (eq, colorbalance, gamma, temperature)
  - Dynamic Camera Motion (smooth zoom drift, beat-synced punch-in, snap punch)
  - Vignette and Film Grain
  - Motion Blur & Sharpening
  - Aspect Ratio Framing (9:16, 1:1, 4:5, 16:9) with face-guided centering
  - Cinematic Bottom Gradient / Fade for caption readability
"""

import os
import math
from typing import Dict, Any, List, Optional, Tuple


def build_color_grade_filter(cg_config: Dict[str, Any]) -> Optional[str]:
    """
    Constructs an FFmpeg video filter for color grading using eq and colorbalance.
    """
    filters = []

    contrast = cg_config.get("contrast", 1.0)
    brightness = cg_config.get("brightness", 0.0)
    saturation = cg_config.get("saturation", 1.0)
    gamma = cg_config.get("gamma", 1.0)
    temperature = cg_config.get("temperature", 0.0)

    # eq filter for contrast, brightness, saturation, and gamma
    if abs(contrast - 1.0) > 0.01 or abs(brightness) > 0.005 or abs(saturation - 1.0) > 0.01 or abs(gamma - 1.0) > 0.01:
        filters.append(f"eq=contrast={contrast:.2f}:brightness={brightness:.2f}:saturation={saturation:.2f}:gamma={gamma:.2f}")

    # colorbalance for warm/cool temperature adjustment
    if abs(temperature) > 0.01:
        # positive temperature = warm (more red/yellow, less blue)
        # negative temperature = cool (more blue/cyan, less red)
        rs = temperature * 0.12
        gs = temperature * 0.04
        bs = -temperature * 0.12
        filters.append(f"colorbalance=rs={rs:.2f}:gs={gs:.2f}:bs={bs:.2f}:rm={rs:.2f}:gm={gs:.2f}:bm={bs:.2f}")

    if not filters:
        return None
    return ",".join(filters)


def build_vignette_filter(intensity: float, out_w: int = 1080, out_h: int = 1920) -> Optional[str]:
    """Builds a cinematic soft-edged vignette filter matching output aspect ratio."""
    if intensity <= 0.05:
        return None
    # Vignette angle: 0.2 PI (heavy) to 0.5 PI (light/soft)
    angle = (0.55 - 0.35 * min(1.0, intensity)) * math.pi
    return f"vignette=angle={angle:.3f}:aspect={max(1, out_w)}/{max(1, out_h)}"


def build_film_grain_filter(grain_level: float) -> Optional[str]:
    """Builds a subtle, non-intrusive film grain noise filter."""
    if grain_level <= 0.03:
        return None
    # Noise intensity (1 to 20)
    strength = int(min(24, max(2, grain_level * 50)))
    return f"noise=alls={strength}:allf=t+u"


def build_sharpen_filter(amount: float) -> Optional[str]:
    """Builds an unsharp mask filter for crisp detail."""
    if amount <= 0.05:
        return None
    strength = min(1.2, amount * 1.5)
    return f"unsharp=5:5:{strength:.2f}:5:5:0.0"


def build_motion_blur_filter(amount: float) -> Optional[str]:
    """Builds a lightweight temporal motion blur filter."""
    if amount <= 0.08:
        return None
    return "tmix=frames=3:weights='1 2 1'"


def build_framing_and_crop_filter(
    in_w: int,
    in_h: int,
    aspect_ratio: str = "9:16",
    pos_x: float = 0.5,
    pos_y: float = 0.5,
    scale_multiplier: float = 1.0,
    target_out_w: int = 1080,
    target_out_h: int = 1920
) -> Tuple[str, int, int]:
    """
    Computes exact crop and scale filter to fit target aspect ratio.
    Default target is 1080x1920 for 9:16 (Shorts/Reels), 1080x1080 for 1:1, etc.
    Returns:
        (crop_filter_chain, out_w, out_h)
    """
    # Parse target aspect ratio
    ratio_clean = aspect_ratio.lower().replace(" (shorts/reels)", "").replace(" (square)", "").replace(" (portrait)", "").replace(" (original)", "").strip()
    if ratio_clean in ["9:16", "reel", "shorts", "vertical"]:
        tw, th = 1080, 1920
        target_aspect = 9.0 / 16.0
    elif ratio_clean in ["1:1", "square"]:
        tw, th = 1080, 1080
        target_aspect = 1.0
    elif ratio_clean in ["4:5", "portrait"]:
        tw, th = 1080, 1350
        target_aspect = 4.0 / 5.0
    elif ratio_clean in ["16:9", "landscape"]:
        tw, th = 1920, 1080
        target_aspect = 16.0 / 9.0
    else:
        # Default or original
        target_aspect = in_w / float(in_h) if in_h > 0 else (16.0 / 9.0)
        tw, th = in_w, in_h

    in_aspect = in_w / float(in_h) if in_h > 0 else (16.0 / 9.0)

    # Determine bounding crop box inside input
    if in_aspect > target_aspect:
        # Input is wider than target: crop width
        crop_h = in_h
        crop_w = int(round(in_h * target_aspect))
    else:
        # Input is taller than target: crop height
        crop_w = in_w
        crop_h = int(round(in_w / target_aspect))

    # Apply scale factor if zooming
    if scale_multiplier > 1.001:
        crop_w = int(round(crop_w / scale_multiplier))
        crop_h = int(round(crop_h / scale_multiplier))

    # Clamp dimensions
    crop_w = max(64, min(in_w, crop_w))
    crop_h = max(64, min(in_h, crop_h))

    # Even numbers required for standard H.264
    crop_w = crop_w - (crop_w % 2)
    crop_h = crop_h - (crop_h % 2)

    # Calculate offsets based on pos_x and pos_y (0.0 to 1.0)
    max_off_x = max(0, in_w - crop_w)
    max_off_y = max(0, in_h - crop_h)

    off_x = int(round(pos_x * max_off_x))
    off_y = int(round(pos_y * max_off_y))

    # Ensure even offsets
    off_x = max(0, min(max_off_x, off_x - (off_x % 2)))
    off_y = max(0, min(max_off_y, off_y - (off_y % 2)))

    # Output scale with square pixels (SAR 1:1)
    filter_chain = f"crop={crop_w}:{crop_h}:{off_x}:{off_y},scale={tw}:{th}:flags=lanczos,setsar=1"
    return filter_chain, tw, th


def build_dynamic_punch_zoom_expression(
    clip_duration: float,
    max_zoom: float = 1.15,
    beat_moments: Optional[List[float]] = None,
    mode: str = "smooth",
    out_w: int = 1080,
    out_h: int = 1920,
    out_fps: float = 30.0
) -> Optional[str]:
    """
    Generates dynamic zoom filter expression for FFmpeg zoompan with explicit
    output dimensions and frame rate so audio/video stay locked in sync.
    Supported modes:
      - 'cinematic_drift': Very slow, elegant zoom in over the duration.
      - 'smooth': Gentle sine-wave pulsing between 1.0x and max_zoom.
      - 'punch_in': Snappy zoom punch on beat moments.
      - 'beat_punch': High-energy beat-synced snap punch.
    """
    if max_zoom <= 1.02 or mode == "none":
        return None

    fps_val = max(15.0, float(out_fps))
    dur_val = max(0.5, float(clip_duration))
    size_fps = f"d=1:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={out_w}x{out_h}:fps={fps_val:g}"

    if mode == "cinematic_drift":
        # Slow linear zoom from 1.0 to max_zoom over duration
        return f"fps={fps_val:g},zoompan=z='min({max_zoom:.3f},1.0+({max_zoom:.3f}-1.0)*(on/({dur_val:.2f}*{fps_val:.1f})))':{size_fps},setsar=1"

    elif mode == "smooth":
        # Oscillates smoothly between 1.0 and max_zoom with period of ~6 sec
        period = 6.0
        return f"fps={fps_val:g},zoompan=z='1.0+({max_zoom:.3f}-1.0)*0.5*(1.0-cos(2*PI*on/({period:.1f}*{fps_val:.1f})))':{size_fps},setsar=1"

    elif mode in ["punch_in", "beat_punch"]:
        # Beat-synced Gaussian punch-in pulses at selected moments (capped at 16 for compact filtergraph)
        if beat_moments:
            moments = [float(t) for t in beat_moments if 0.2 <= float(t) <= max(0.3, dur_val - 0.2)][:16]
            if moments:
                width_sec = 0.16 if mode == "beat_punch" else 0.22
                pulses = "+".join([f"exp(-pow((on/{fps_val:.3f}-{t:.3f})/{width_sec:.2f},2))" for t in moments])
                return f"fps={fps_val:g},zoompan=z='min({max_zoom:.3f},1.0+({max_zoom:.3f}-1.0)*({pulses}))':{size_fps},setsar=1"
        # Fallback periodic pulse when no beat timestamps were supplied
        return f"fps={fps_val:g},zoompan=z='1.0+({max_zoom:.3f}-1.0)*0.5*(1.0-cos(2*PI*on/(3.0*{fps_val:.1f})))':{size_fps},setsar=1"

    return None


def assemble_complete_video_filtergraph(
    in_w: int,
    in_h: int,
    aspect_ratio: str,
    pos_x: float,
    pos_y: float,
    preset_config: Dict[str, Any],
    clip_duration: float,
    beat_moments: Optional[List[float]] = None,
    ass_subtitle_path: Optional[str] = None,
    out_fps: float = 30.0
) -> Tuple[str, int, int]:
    """
    Assembles the full video filter chain:
      1. Crop and framing (Aspect ratio + face centering + SAR 1:1)
      2. Dynamic zoom / beat-synced punch-ins (before subtitles so text stays crisp)
      3. Color grading (contrast, brightness, saturation, temperature)
      4. Visual styling (vignette, film grain, sharpening, motion blur)
      5. Subtitle burn-in (via libass)
    Returns:
        (filter_str, out_w, out_h)
    """
    filter_elements: List[str] = []

    # 1. Base Framing & Crop
    base_crop, out_w, out_h = build_framing_and_crop_filter(
        in_w=in_w,
        in_h=in_h,
        aspect_ratio=aspect_ratio,
        pos_x=pos_x,
        pos_y=pos_y,
        scale_multiplier=1.0,
        target_out_w=1080 if aspect_ratio in ["9:16", "1:1", "4:5"] else in_w,
        target_out_h=1920 if aspect_ratio == "9:16" else (1080 if aspect_ratio == "1:1" else in_h)
    )
    filter_elements.append(base_crop)

    # 2. Dynamic Zoom / Beat-Synced Punch-Ins
    zoom_cfg = preset_config.get("zoom_dynamics", {})
    zoom_filter = build_dynamic_punch_zoom_expression(
        clip_duration=clip_duration,
        max_zoom=zoom_cfg.get("max_zoom", 1.0),
        beat_moments=beat_moments,
        mode=zoom_cfg.get("mode", "none"),
        out_w=out_w,
        out_h=out_h,
        out_fps=out_fps
    )
    if zoom_filter:
        filter_elements.append(zoom_filter)

    # 3. Color Grading
    cg = preset_config.get("color_grade", {})
    cg_filter = build_color_grade_filter(cg)
    if cg_filter:
        filter_elements.append(cg_filter)

    # 4. Visual Effects
    fx = preset_config.get("visual_effects", {})
    vignette = build_vignette_filter(fx.get("vignette", 0.0), out_w=out_w, out_h=out_h)
    if vignette:
        filter_elements.append(vignette)

    grain = build_film_grain_filter(fx.get("film_grain", 0.0))
    if grain:
        filter_elements.append(grain)

    sharp = build_sharpen_filter(fx.get("sharpening", 0.0))
    if sharp:
        filter_elements.append(sharp)

    mblur = build_motion_blur_filter(fx.get("motion_blur", 0.0))
    if mblur:
        filter_elements.append(mblur)

    # 5. Burn-in ASS Subtitles
    if ass_subtitle_path and os.path.exists(ass_subtitle_path):
        # Escape path for FFmpeg filter
        escaped_ass = ass_subtitle_path.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
        filter_elements.append(f"subtitles='{escaped_ass}'")

    full_filter_str = ",".join(filter_elements)
    return full_filter_str, out_w, out_h

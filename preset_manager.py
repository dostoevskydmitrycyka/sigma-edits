"""
preset_manager.py - Editing Presets and Creativity Scaling for Fan Edit Studio

Defines the 6 cinematic editing presets and the 5-tier AI Creativity Control system.
Provides configured parameters for:
  - Color grading (contrast, brightness, saturation, curves, temperature)
  - Zoom dynamics (punch-in intensity, frequency, zoom rate)
  - Visual filters (vignette, film grain, motion blur, sharpening)
  - Caption styling (font family, size, highlight color, border, animation)
  - Music synchronization (beat sync aggressiveness, audio ducking level, transitions)
"""

from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional


@dataclass
class ColorGradeConfig:
    brightness: float = 0.0      # -1.0 to 1.0 (eq brightness)
    contrast: float = 1.0        # 0.0 to 2.0 (eq contrast)
    saturation: float = 1.0      # 0.0 to 3.0 (eq saturation)
    temperature: float = 0.0     # -1.0 (cool/blue) to 1.0 (warm/orange)
    gamma: float = 1.0           # 0.1 to 2.0
    color_balance: str = ""      # Optional colorbalance filter string
    curves: str = ""             # Optional curves filter preset: e.g. "cross_process", "vintage"


@dataclass
class VisualEffectsConfig:
    vignette_intensity: float = 0.0  # 0.0 to 1.0 (angle/coverage)
    film_grain: float = 0.0          # 0.0 to 1.0 (noise level)
    sharpening: float = 0.0          # 0.0 to 1.0
    motion_blur: float = 0.0         # 0.0 to 1.0
    smooth_slowmo: bool = False      # Apply subtle slow-motion to b-roll/gaps
    bottom_fade: bool = True         # Cinematic bottom gradient for captions


@dataclass
class ZoomDynamicsConfig:
    mode: str = "smooth"             # "none", "smooth", "punch_in", "beat_punch", "cinematic_drift"
    max_zoom: float = 1.15           # 1.0 to 1.4
    zoom_frequency_sec: float = 4.0  # Zoom event every N seconds or beat
    beat_sync_zooms: bool = False    # Sync zoom transitions directly to music beats


@dataclass
class CaptionStyleConfig:
    font_name: str = "Helvetica Neue"
    font_size: int = 24
    primary_color: str = "&H00FFFFFF"     # ASS format: &HAABBGGRR (White)
    accent_color: str = "&H0022D3EE"      # Important keyword accent (Cyan / Gold / Red)
    negative_color: str = "&H003B40E8"    # Negative/dramatic keyword accent (Red/Dark Crimson)
    border_color: str = "&H00000000"     # Black outline
    border_width: float = 2.4
    shadow_depth: float = 1.2
    position: str = "bottom_third"        # "bottom_third", "center_lower", "fade_aligned"
    word_highlight: bool = True          # Word-level karaoke timing/highlighting
    animation_style: str = "pop"          # "static", "fade", "pop", "slide_up"
    line_spacing: int = 4
    uppercase: bool = False


@dataclass
class MusicSyncConfig:
    beat_sync_active: bool = False
    beat_snap_threshold_sec: float = 0.15 # Max distance to snap cut/zoom to a beat
    ducking_attenuation_db: float = 14.0  # How much to lower music when voice is active
    ducking_speed_ms: float = 250.0       # Attack/release time
    music_fade_in_sec: float = 1.0
    music_fade_out_sec: float = 1.5
    default_music_vol: float = 0.16


@dataclass
class PresetDefinition:
    id: str
    name: str
    tagline: str
    description: str
    icon: str
    badge_color: str
    color_grade: ColorGradeConfig
    visual_effects: VisualEffectsConfig
    zoom_dynamics: ZoomDynamicsConfig
    caption_style: CaptionStyleConfig
    music_sync: MusicSyncConfig
    face_tracking_enabled: bool = True
    aspect_ratio_default: str = "9:16"


# 6 Signature Editing Presets
PRESETS: Dict[str, PresetDefinition] = {
    "cinematic_podcast": PresetDefinition(
        id="cinematic_podcast",
        name="Cinematic Podcast",
        tagline="Documentary Grade • Face Centered • Rich Warmth",
        description="Dark cinematic grading, subtle contrast boost, smooth documentary zoom, face-focused framing, and refined modern subtitles.",
        icon="🎙️",
        badge_color="#38bdf8",
        color_grade=ColorGradeConfig(
            brightness=-0.02,
            contrast=1.12,
            saturation=0.92,
            temperature=0.10,
            gamma=0.95
        ),
        visual_effects=VisualEffectsConfig(
            vignette_intensity=0.25,
            film_grain=0.08,
            sharpening=0.2,
            bottom_fade=True
        ),
        zoom_dynamics=ZoomDynamicsConfig(
            mode="cinematic_drift",
            max_zoom=1.08,
            zoom_frequency_sec=5.0,
            beat_sync_zooms=False
        ),
        caption_style=CaptionStyleConfig(
            font_name="Helvetica Neue",
            font_size=22,
            primary_color="&H00FFFFFF",
            accent_color="&H0014B8A6",    # Warm Teal/Aqua
            negative_color="&H003B40E8",
            border_width=2.0,
            shadow_depth=1.5,
            position="bottom_third",
            word_highlight=True,
            animation_style="fade",
            uppercase=False
        ),
        music_sync=MusicSyncConfig(
            beat_sync_active=False,
            ducking_attenuation_db=16.0,
            default_music_vol=0.12
        ),
        face_tracking_enabled=True,
        aspect_ratio_default="9:16"
    ),

    "emotional_fan_edit": PresetDefinition(
        id="emotional_fan_edit",
        name="Emotional Fan Edit",
        tagline="Atmospheric • Soft Glow • Vignette & Slow-Paced",
        description="Soft atmospheric color palette, subtle vignette, gentle camera zooms, emotional music ducking build-up, and soft-timed captions.",
        icon="✨",
        badge_color="#ec4899",
        color_grade=ColorGradeConfig(
            brightness=0.03,
            contrast=1.05,
            saturation=1.10,
            temperature=-0.05,
            gamma=1.05
        ),
        visual_effects=VisualEffectsConfig(
            vignette_intensity=0.45,
            film_grain=0.12,
            sharpening=0.1,
            smooth_slowmo=True,
            bottom_fade=True
        ),
        zoom_dynamics=ZoomDynamicsConfig(
            mode="smooth",
            max_zoom=1.12,
            zoom_frequency_sec=6.0,
            beat_sync_zooms=False
        ),
        caption_style=CaptionStyleConfig(
            font_name="Avenir Next",
            font_size=24,
            primary_color="&H00FFFFFF",
            accent_color="&H00E2B8FF",    # Soft Lilac / Pastel Pink
            negative_color="&H005B60F0",
            border_width=1.8,
            shadow_depth=2.0,
            position="bottom_third",
            word_highlight=True,
            animation_style="fade",
            uppercase=False
        ),
        music_sync=MusicSyncConfig(
            beat_sync_active=True,
            ducking_attenuation_db=11.0,
            music_fade_in_sec=1.5,
            music_fade_out_sec=2.0,
            default_music_vol=0.18
        ),
        face_tracking_enabled=True,
        aspect_ratio_default="9:16"
    ),

    "motivational_sigma": PresetDefinition(
        id="motivational_sigma",
        name="Motivational / Sigma Edit",
        tagline="High-Contrast • Bold Punch Zooms • Hard-Hitting",
        description="High-contrast dark grading, strong punch-in zooms, dramatic emphasis on impactful keywords, beat-synchronized cuts, and music-driven flow.",
        icon="⚡",
        badge_color="#f59e0b",
        color_grade=ColorGradeConfig(
            brightness=-0.04,
            contrast=1.28,
            saturation=0.82,
            temperature=0.04,
            gamma=0.90
        ),
        visual_effects=VisualEffectsConfig(
            vignette_intensity=0.55,
            film_grain=0.16,
            sharpening=0.35,
            bottom_fade=True
        ),
        zoom_dynamics=ZoomDynamicsConfig(
            mode="punch_in",
            max_zoom=1.20,
            zoom_frequency_sec=3.2,
            beat_sync_zooms=True
        ),
        caption_style=CaptionStyleConfig(
            font_name="Impact",
            font_size=28,
            primary_color="&H00FFFFFF",
            accent_color="&H0000D0FF",    # Gold/Yellow
            negative_color="&H002020FF",   # Crimson
            border_width=3.2,
            shadow_depth=2.2,
            position="center_lower",
            word_highlight=True,
            animation_style="pop",
            uppercase=True
        ),
        music_sync=MusicSyncConfig(
            beat_sync_active=True,
            beat_snap_threshold_sec=0.18,
            ducking_attenuation_db=12.0,
            default_music_vol=0.20
        ),
        face_tracking_enabled=True,
        aspect_ratio_default="9:16"
    ),

    "minimal_cinematic": PresetDefinition(
        id="minimal_cinematic",
        name="Minimal Cinematic",
        tagline="Ultra Clean • Natural Tones • Refined Elegance",
        description="Clean, sophisticated, true-to-life color reproduction, elegant typography, gentle camera movements, and no distracting synthetic effects.",
        icon="🌿",
        badge_color="#10b981",
        color_grade=ColorGradeConfig(
            brightness=0.00,
            contrast=1.06,
            saturation=1.02,
            temperature=0.00,
            gamma=1.00
        ),
        visual_effects=VisualEffectsConfig(
            vignette_intensity=0.10,
            film_grain=0.00,
            sharpening=0.15,
            bottom_fade=True
        ),
        zoom_dynamics=ZoomDynamicsConfig(
            mode="cinematic_drift",
            max_zoom=1.05,
            zoom_frequency_sec=7.0,
            beat_sync_zooms=False
        ),
        caption_style=CaptionStyleConfig(
            font_name="Helvetica Neue",
            font_size=20,
            primary_color="&H00F3F4F6",
            accent_color="&H00FACC15",    # Subtle Warm Gold
            negative_color="&H004B5563",
            border_width=1.5,
            shadow_depth=1.0,
            position="bottom_third",
            word_highlight=True,
            animation_style="fade",
            uppercase=False
        ),
        music_sync=MusicSyncConfig(
            beat_sync_active=False,
            ducking_attenuation_db=15.0,
            default_music_vol=0.11
        ),
        face_tracking_enabled=True,
        aspect_ratio_default="9:16"
    ),

    "dark_dramatic": PresetDefinition(
        id="dark_dramatic",
        name="Dark Dramatic Edit",
        tagline="Film Noir Palette • Heavy Vignette • Deep Tension",
        description="Deep shadows, strong dramatic contrast, rich film grain, cinematic zooms, and prominent highlighting on negative/dramatic words.",
        icon="🎬",
        badge_color="#8b5cf6",
        color_grade=ColorGradeConfig(
            brightness=-0.08,
            contrast=1.35,
            saturation=0.75,
            temperature=-0.08,
            gamma=0.88
        ),
        visual_effects=VisualEffectsConfig(
            vignette_intensity=0.65,
            film_grain=0.22,
            sharpening=0.25,
            bottom_fade=True
        ),
        zoom_dynamics=ZoomDynamicsConfig(
            mode="smooth",
            max_zoom=1.16,
            zoom_frequency_sec=3.8,
            beat_sync_zooms=True
        ),
        caption_style=CaptionStyleConfig(
            font_name="Trebuchet MS",
            font_size=25,
            primary_color="&H00E5E7EB",
            accent_color="&H005EEAD4",    # Emerald / Ice
            negative_color="&H003838E6",   # Deep Red
            border_width=2.8,
            shadow_depth=2.4,
            position="bottom_third",
            word_highlight=True,
            animation_style="pop",
            uppercase=False
        ),
        music_sync=MusicSyncConfig(
            beat_sync_active=True,
            ducking_attenuation_db=13.0,
            default_music_vol=0.17
        ),
        face_tracking_enabled=True,
        aspect_ratio_default="9:16"
    ),

    "viral_beat_sync": PresetDefinition(
        id="viral_beat_sync",
        name="Viral Beat-Sync Edit",
        tagline="Social Media Native • Dynamic Beat Zooms • Word Highlights",
        description="Fast-paced music-synchronized transitions, dynamic snap punch-ins, high-energy word-by-word captions, and vibrant modern social grading.",
        icon="🔥",
        badge_color="#ef4444",
        color_grade=ColorGradeConfig(
            brightness=0.01,
            contrast=1.20,
            saturation=1.25,
            temperature=0.02,
            gamma=0.96
        ),
        visual_effects=VisualEffectsConfig(
            vignette_intensity=0.35,
            film_grain=0.06,
            sharpening=0.30,
            motion_blur=0.20,
            bottom_fade=True
        ),
        zoom_dynamics=ZoomDynamicsConfig(
            mode="beat_punch",
            max_zoom=1.24,
            zoom_frequency_sec=2.2,
            beat_sync_zooms=True
        ),
        caption_style=CaptionStyleConfig(
            font_name="Impact",
            font_size=30,
            primary_color="&H00FFFFFF",
            accent_color="&H0000F5FF",    # Vivid Yellow
            negative_color="&H000030FF",   # Vivid Red
            border_width=3.6,
            shadow_depth=2.5,
            position="center_lower",
            word_highlight=True,
            animation_style="pop",
            uppercase=True
        ),
        music_sync=MusicSyncConfig(
            beat_sync_active=True,
            beat_snap_threshold_sec=0.20,
            ducking_attenuation_db=9.5,
            default_music_vol=0.22
        ),
        face_tracking_enabled=True,
        aspect_ratio_default="9:16"
    )
}


CREATIVITY_LEVELS: Dict[int, Dict[str, Any]] = {
    1: {
        "label": "Very Low",
        "description": "Minimal effects, zero distracting transitions, subtle slow zoom, simple clean captions, natural grading.",
        "effect_multiplier": 0.35,
        "zoom_multiplier": 0.40,
        "beat_sync_multiplier": 0.20,
        "max_zoom_cap": 1.06,
        "allow_motion_blur": False,
        "allow_aggressive_punch": False,
    },
    2: {
        "label": "Low",
        "description": "Light cinematic grading, occasional gentle zoom, subtle caption animations, controlled music mix.",
        "effect_multiplier": 0.65,
        "zoom_multiplier": 0.70,
        "beat_sync_multiplier": 0.50,
        "max_zoom_cap": 1.10,
        "allow_motion_blur": False,
        "allow_aggressive_punch": False,
    },
    3: {
        "label": "Medium",
        "description": "Balanced cinematic editing, automatic keyword emphasis, moderate zoom, smooth transitions, synchronized music.",
        "effect_multiplier": 1.00,
        "zoom_multiplier": 1.00,
        "beat_sync_multiplier": 1.00,
        "max_zoom_cap": 1.18,
        "allow_motion_blur": True,
        "allow_aggressive_punch": True,
    },
    4: {
        "label": "High",
        "description": "Dynamic transitions, stronger punch-in zooms, animated typography, expressive grading, frequent beat sync.",
        "effect_multiplier": 1.30,
        "zoom_multiplier": 1.25,
        "beat_sync_multiplier": 1.40,
        "max_zoom_cap": 1.25,
        "allow_motion_blur": True,
        "allow_aggressive_punch": True,
    },
    5: {
        "label": "Very High",
        "description": "Aggressive cinematic editing, dramatic camera punch-ins, high-energy caption animation, strong beat hits.",
        "effect_multiplier": 1.60,
        "zoom_multiplier": 1.45,
        "beat_sync_multiplier": 1.80,
        "max_zoom_cap": 1.32,
        "allow_motion_blur": True,
        "allow_aggressive_punch": True,
    }
}


def get_preset(preset_id: str) -> PresetDefinition:
    """Returns the PresetDefinition for the given ID, defaulting to cinematic_podcast."""
    return PRESETS.get(preset_id, PRESETS["cinematic_podcast"])


def get_scaled_preset_config(preset_id: str, creativity_level: int = 3) -> Dict[str, Any]:
    """
    Applies the creativity level multiplier to the preset parameters.
    Ensures safe bounded values so video quality and readability are never compromised.
    """
    preset = get_preset(preset_id)
    level_cfg = CREATIVITY_LEVELS.get(int(creativity_level), CREATIVITY_LEVELS[3])
    
    eff_m = level_cfg["effect_multiplier"]
    zoom_m = level_cfg["zoom_multiplier"]
    beat_m = level_cfg["beat_sync_multiplier"]
    max_zoom_cap = level_cfg["max_zoom_cap"]

    # Scaled color grading (keep contrast/brightness within pleasant ranges)
    base_cg = preset.color_grade
    scaled_contrast = 1.0 + (base_cg.contrast - 1.0) * min(1.3, eff_m)
    scaled_brightness = base_cg.brightness * min(1.2, eff_m)
    scaled_saturation = 1.0 + (base_cg.saturation - 1.0) * min(1.3, eff_m)

    # Scaled visual effects
    base_fx = preset.visual_effects
    scaled_vignette = min(0.85, base_fx.vignette_intensity * eff_m)
    scaled_grain = min(0.35, base_fx.film_grain * eff_m)
    scaled_sharpening = min(0.5, base_fx.sharpening * eff_m)
    scaled_motion_blur = base_fx.motion_blur * eff_m if level_cfg["allow_motion_blur"] else 0.0

    # Scaled zoom dynamics
    base_zoom = preset.zoom_dynamics
    calc_max_zoom = 1.0 + (base_zoom.max_zoom - 1.0) * zoom_m
    final_max_zoom = min(max_zoom_cap, calc_max_zoom)
    # Zoom event interval shortens (more frequent) as creativity increases
    calc_frequency = max(1.5, base_zoom.zoom_frequency_sec / (0.6 + 0.4 * eff_m))

    return {
        "preset_id": preset.id,
        "preset_name": preset.name,
        "creativity_level": creativity_level,
        "creativity_label": level_cfg["label"],
        "color_grade": {
            "brightness": round(scaled_brightness, 3),
            "contrast": round(scaled_contrast, 3),
            "saturation": round(scaled_saturation, 3),
            "temperature": round(base_cg.temperature * eff_m, 3),
            "gamma": round(base_cg.gamma, 3)
        },
        "visual_effects": {
            "vignette": round(scaled_vignette, 3),
            "film_grain": round(scaled_grain, 3),
            "sharpening": round(scaled_sharpening, 3),
            "motion_blur": round(scaled_motion_blur, 3),
            "smooth_slowmo": base_fx.smooth_slowmo and (creativity_level >= 2),
            "bottom_fade": base_fx.bottom_fade
        },
        "zoom_dynamics": {
            "mode": base_zoom.mode if (creativity_level >= 2 or base_zoom.mode == "cinematic_drift") else "smooth",
            "max_zoom": round(final_max_zoom, 3),
            "frequency_sec": round(calc_frequency, 2),
            "beat_sync": base_zoom.beat_sync_zooms and (creativity_level >= 3)
        },
        "caption_style": {
            "font_name": preset.caption_style.font_name,
            "font_size": preset.caption_style.font_size,
            "primary_color": preset.caption_style.primary_color,
            "accent_color": preset.caption_style.accent_color,
            "negative_color": preset.caption_style.negative_color,
            "border_color": preset.caption_style.border_color,
            "border_width": preset.caption_style.border_width,
            "shadow_depth": preset.caption_style.shadow_depth,
            "position": preset.caption_style.position,
            "word_highlight": preset.caption_style.word_highlight,
            "animation_style": preset.caption_style.animation_style if creativity_level >= 2 else "fade",
            "uppercase": preset.caption_style.uppercase
        },
        "music_sync": {
            "beat_sync_active": preset.music_sync.beat_sync_active and (creativity_level >= 3),
            "beat_snap_threshold_sec": preset.music_sync.beat_snap_threshold_sec,
            "ducking_attenuation_db": preset.music_sync.ducking_attenuation_db,
            "music_fade_in_sec": preset.music_sync.music_fade_in_sec,
            "music_fade_out_sec": preset.music_sync.music_fade_out_sec,
            "default_music_vol": preset.music_sync.default_music_vol
        },
        "face_tracking_enabled": preset.face_tracking_enabled,
        "aspect_ratio_default": preset.aspect_ratio_default
    }


def list_presets_summary() -> List[Dict[str, Any]]:
    """Returns a list of all presets formatted for UI display cards."""
    return [
        {
            "id": p.id,
            "name": p.name,
            "tagline": p.tagline,
            "description": p.description,
            "icon": p.icon,
            "badge_color": p.badge_color,
            "default_ratio": p.aspect_ratio_default
        }
        for p in PRESETS.values()
    ]

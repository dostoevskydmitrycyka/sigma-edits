"""
music_sync.py - Beat Detection, Audio Ducking, and Music Synchronization

Provides:
  - Local beat & tempo detection using librosa (with fallback).
  - Beat-synced keyframe generation for visual effects (zooms, cuts, transitions).
  - Smooth background music trimming, looping, and audio fades.
  - Intelligent audio ducking preserving dialogue clarity via FFmpeg sidechain compression.
"""

import os
import sys
import numpy as np
from typing import Dict, Any, List, Optional, Tuple


def analyze_music_beats(
    audio_path: str,
    start_sec: float = 0.0,
    duration_sec: Optional[float] = None,
    max_beats: int = 60
) -> Dict[str, Any]:
    """
    Analyzes an audio file to extract BPM (tempo), beat timestamps, and downbeat accents.
    Returns:
        {
            "bpm": float,
            "beat_times": List[float],
            "downbeats": List[float],
            "beat_interval": float,
            "success": bool
        }
    """
    result = {
        "bpm": 120.0,
        "beat_times": [],
        "downbeats": [],
        "beat_interval": 0.5,
        "success": False
    }

    if not audio_path or not os.path.exists(audio_path):
        return result

    try:
        import librosa
        # Load audio (downsampled to 22050Hz mono for rapid processing)
        y, sr = librosa.load(
            audio_path,
            sr=22050,
            mono=True,
            offset=max(0.0, start_sec),
            duration=duration_sec
        )

        if len(y) == 0:
            return result

        # Compute tempo and beat frames
        tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr)
        
        # In newer librosa, tempo might be an array
        if hasattr(tempo, "__iter__"):
            tempo = float(tempo[0]) if len(tempo) > 0 else 120.0
        else:
            tempo = float(tempo)

        if tempo <= 0:
            tempo = 120.0

        # Convert beat frames to time offsets (relative to start_sec)
        beat_times = librosa.frames_to_time(beat_frames, sr=sr)
        beat_times_list = [round(float(t), 3) for t in beat_times]

        # Downbeats: typically every 4th beat in 4/4 meter or strongest energy peaks
        # Compute onset strength to rank beats
        onset_env = librosa.onset.onset_strength(y=y, sr=sr)
        downbeats = []
        
        # Pick downbeats (every 2nd or 4th beat depending on tempo)
        stride = 4 if tempo >= 105 else 2
        for idx in range(0, len(beat_times_list), stride):
            downbeats.append(beat_times_list[idx])

        result["bpm"] = round(tempo, 1)
        result["beat_times"] = beat_times_list[:max_beats]
        result["downbeats"] = downbeats[:max_beats // 2]
        result["beat_interval"] = round(60.0 / tempo, 3)
        result["success"] = True

    except Exception as e:
        print(f"[music_sync] Note: Librosa beat analysis fallback ({e}). Using tempo heuristics.", file=sys.stderr)
        # Fallback heuristic: 120 BPM regular grid
        interval = 0.5
        dur = duration_sec or 30.0
        times = [round(t, 3) for t in np.arange(0.5, dur, interval)]
        result["bpm"] = 120.0
        result["beat_times"] = times[:max_beats]
        result["downbeats"] = times[::4]
        result["beat_interval"] = interval
        result["success"] = False

    return result


def select_sync_moments(
    beat_info: Dict[str, Any],
    clip_duration: float,
    creativity_level: int = 3,
    preset_mode: str = "smooth"
) -> List[float]:
    """
    Selects naturally spaced musical moments for visual punch-ins or transitions.
    Never overburdens the video by hitting every single beat.
    """
    downbeats = beat_info.get("downbeats", [])
    all_beats = beat_info.get("beat_times", [])

    if not downbeats and not all_beats:
        # Default periodic accents every 3-4 seconds
        step = 4.0 if creativity_level <= 2 else (2.5 if creativity_level >= 4 else 3.2)
        return [round(t, 2) for t in np.arange(step, clip_duration - 1.0, step)]

    # Determine minimum spacing between visual accents (seconds)
    min_spacing_map = {
        1: 6.0,  # Very Low: very sparse
        2: 4.5,  # Low
        3: 3.0,  # Medium
        4: 2.0,  # High
        5: 1.2,  # Very High
    }
    min_spacing = min_spacing_map.get(creativity_level, 3.0)

    # Source pool: use downbeats for cinematic/smooth styles, all_beats for viral
    source_pool = all_beats if (preset_mode == "beat_punch" and creativity_level >= 4) else (downbeats or all_beats)

    selected: List[float] = []
    last_t = -min_spacing

    for t in source_pool:
        # Skip if within first 0.8s or last 0.8s
        if t < 0.8 or t > (clip_duration - 0.8):
            continue
        if t - last_t >= min_spacing:
            selected.append(round(t, 3))
            last_t = t

    return selected


def build_ducked_audio_filter(
    clip_duration: float,
    music_volume: float = 0.16,
    ducking_db: float = 14.0,
    fade_in_sec: float = 1.0,
    fade_out_sec: float = 1.5,
    has_video_audio: bool = True
) -> str:
    """
    Generates an FFmpeg complex filter string for:
      - Speech normalization on primary track
      - Dynamic sidechain ducking or volume-attenuated mixing of background music
      - Automatic music fade-in and fade-out
    Returns filtergraph string mapping to [aout].
    """
    fade_out_start = max(0.0, clip_duration - fade_out_sec)
    music_vol_linear = max(0.01, min(1.0, music_volume))

    if not has_video_audio:
        # No speech track - just play background music with fades
        return (
            f"[1:a]volume={music_vol_linear:.3f},"
            f"afade=t=in:st=0:d={fade_in_sec:.2f},"
            f"afade=t=out:st={fade_out_start:.2f}:d={fade_out_sec:.2f}[aout]"
        )

    # Sidechain ducking filtergraph:
    # [0:a] is primary speech; [1:a] is background music.
    # We apply volume scaling and fades to [1:a] -> [bg_music].
    # Then we use sidechaincompress: music is ducked when speech exceeds -30dB!
    filtergraph = (
        f"[0:a]volume=1.0[speech];"
        f"[1:a]volume={music_vol_linear:.3f},"
        f"afade=t=in:st=0:d={fade_in_sec:.2f},"
        f"afade=t=out:st={fade_out_start:.2f}:d={fade_out_sec:.2f}[bg_music];"
        f"[bg_music][speech]sidechaincompress="
        f"threshold=0.08:ratio=6:attack=200:release=450[ducked_bg];"
        f"[speech][ducked_bg]amix=inputs=2:duration=first:dropout_transition=2:normalize=0[aout]"
    )
    return filtergraph

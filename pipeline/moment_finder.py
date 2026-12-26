"""
pipeline/moment_finder.py - Viral / Sigma "Aura" Moment & Drop Detector

Picks the best clip window (`start_sec`, `end_sec`) AND the exact punchline/drop
timestamp (`drop_offset_sec` relative to clip start) using:
  1. YouTube "Most Replayed" heatmap peaks (when present in info.json).
  2. Audio RMS energy surges + high-frequency applause/cheer burst scoring.
  3. Pause-before-peak detection (speech tension -> brief silence -> crowd roar/drop).
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np


def _extract_audio_pcm(video_path: str, sr: int = 16000, max_sec: int = 900) -> np.ndarray:
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        video_path,
        "-t",
        str(max_sec),
        "-ac",
        "1",
        "-ar",
        str(sr),
        "-f",
        "f32le",
        "pipe:1",
    ]
    res = subprocess.run(cmd, capture_output=True, timeout=90)
    if res.returncode != 0 or not res.stdout:
        return np.zeros(0, dtype=np.float32)
    return np.frombuffer(res.stdout, dtype=np.float32)


def _compute_energy_curve(pcm: np.ndarray, sr: int = 16000, hop_sec: float = 0.25) -> np.ndarray:
    hop = int(sr * hop_sec)
    if len(pcm) < hop:
        return np.zeros(1, dtype=np.float32)
    n_frames = len(pcm) // hop
    trimmed = pcm[: n_frames * hop].reshape(n_frames, hop)
    rms = np.sqrt(np.mean(trimmed * trimmed, axis=1) + 1e-10)
    # Spectral energy ratio via first-diff emphasizes applause/cheers/exclamations
    diff_e = np.sqrt(np.mean(np.diff(trimmed, axis=1) ** 2, axis=1) + 1e-10)
    score = rms * 0.72 + diff_e * 0.28
    # Normalize robustly
    p95 = float(np.percentile(score, 95)) or 1.0
    return np.clip(score / p95, 0.0, 2.0)


def _find_heatmap_peak(heatmap: List[Dict[str, Any]], total_dur: float, clip_dur: float) -> Optional[float]:
    if not heatmap:
        return None
    best_val = -1.0
    best_t = None
    for seg in heatmap:
        val = float(seg.get("value") or 0.0)
        st = float(seg.get("start_time") or 0.0)
        en = float(seg.get("end_time") or st)
        mid = (st + en) * 0.5
        if val > best_val and mid >= 4.0 and mid <= max(5.0, total_dur - 2.0):
            best_val = val
            best_t = mid
    if best_t is None:
        return None
    return max(0.0, min(total_dur - clip_dur, best_t - clip_dur * 0.72))


def find_best_aura_moment(
    video_path: str,
    total_duration: float,
    min_clip_dur: float = 16.0,
    max_clip_dur: float = 28.0,
    heatmap: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Returns {start_sec, end_sec, duration, drop_offset_sec, reason, peak_score}.
    """
    target_dur = min(total_duration, (min_clip_dur + max_clip_dur) * 0.5)
    if total_duration <= max_clip_dur + 1.0:
        # Already a Short / compact clip: keep whole clip, place drop around 78-84%
        pcm = _extract_audio_pcm(video_path, max_sec=int(total_duration + 5))
        drop_offset = _detect_drop_inside_window(pcm, total_duration)
        return {
            "start_sec": 0.0,
            "end_sec": round(total_duration, 2),
            "duration": round(total_duration, 2),
            "drop_offset_sec": round(drop_offset, 2),
            "reason": "full_short_peak_drop",
            "peak_score": 1.0,
        }

    hop_sec = 0.25
    pcm = _extract_audio_pcm(video_path)
    energy = _compute_energy_curve(pcm, hop_sec=hop_sec)
    n_frames = len(energy)
    win_frames = max(4, int(target_dur / hop_sec))

    # Build combined score: sustained speech energy + strong climax surge in the last 28%
    best_start = 0.0
    best_score = -1.0
    reason = "audio_surge"

    hm_start = _find_heatmap_peak(heatmap or [], total_duration, target_dur)
    if hm_start is not None:
        best_start = hm_start
        best_score = 1.5
        reason = "youtube_heatmap_peak"
    elif n_frames > win_frames + 4:
        for i in range(0, n_frames - win_frames, 2):
            seg = energy[i : i + win_frames]
            body = seg[: int(win_frames * 0.72)]
            tail = seg[int(win_frames * 0.72) :]
            # Prefer segments with clear speech build-up and a big emotional climax in the tail
            score = float(np.mean(body) * 0.35 + np.percentile(tail, 90) * 0.65)
            # Small bonus if tail jumps sharply over body mean
            jump = max(0.0, float(np.max(tail) - np.mean(body)))
            score += jump * 0.40
            if score > best_score:
                best_score = score
                best_start = i * hop_sec

    best_start = max(0.0, min(max(0.0, total_duration - target_dur), best_start))
    end_sec = min(total_duration, best_start + target_dur)
    actual_dur = max(1.0, end_sec - best_start)

    # Detect exact punchline-to-drop moment inside the selected clip window
    sr = 16000
    s0 = int(best_start * sr)
    s1 = min(len(pcm), int(end_sec * sr))
    drop_offset = _detect_drop_inside_window(pcm[s0:s1], actual_dur)

    return {
        "start_sec": round(best_start, 2),
        "end_sec": round(end_sec, 2),
        "duration": round(actual_dur, 2),
        "drop_offset_sec": round(drop_offset, 2),
        "reason": reason,
        "peak_score": round(float(best_score), 3),
    }


def _detect_drop_inside_window(pcm_window: np.ndarray, clip_dur: float) -> float:
    """
    Finds the best aura bass-drop trigger in [68%, 88%] of the clip duration:
    looks for the biggest jump from a short pause/dip into a loud reaction/applause peak.
    """
    default_drop = max(2.0, clip_dur - min(4.2, max(2.8, clip_dur * 0.16)))
    if len(pcm_window) < 16000 * 3:
        return default_drop

    hop_sec = 0.15
    energy = _compute_energy_curve(pcm_window, hop_sec=hop_sec)
    lo = int((clip_dur * 0.62) / hop_sec)
    hi = min(len(energy) - 2, int((clip_dur * 0.88) / hop_sec))
    if hi <= lo:
        return default_drop

    best_jump = -1.0
    best_t = default_drop
    for idx in range(lo, hi):
        pre = float(np.mean(energy[max(0, idx - 6) : idx]))
        post = float(np.mean(energy[idx : min(len(energy), idx + 8)]))
        jump = post - pre * 0.85
        if jump > best_jump:
            best_jump = jump
            best_t = idx * hop_sec

    # Guarantee at least 2.6 seconds of post-drop payoff
    return max(clip_dur * 0.58, min(clip_dur - 2.6, best_t))

#!/usr/bin/env python3
"""
cloud_runner.py - Headless Cloud Pipeline (GitHub Actions: Online Creation -> Online Posting)

Runs cleanly on Ubuntu Linux (GitHub Actions) and macOS:
  1. Finds fresh YouTube videos (explicit URL/topic override, configured URLs, or daily topic rotation).
  2. Extracts timestamped transcript via YouTube captions or Groq whisper-large-v3-turbo fallback.
  3. Calls Groq (openai/gpt-oss-120b, fallback openai/gpt-oss-20b) to select 2-3 viral motivational
     moments (20-55s) and generate Shorts titles, descriptions, and tags.
  4. Downloads only each selected segment via yt-dlp.
  5. Gets exact word-level timestamps via Groq whisper-large-v3-turbo audio API.
  6. Renders 1080x1920 H.264 Shorts (face framing, beat-synced zoom, grade, vignette, animated
     semantic captions, optional ducked music) with libx264 (Linux) or VideoToolbox (macOS).
  7. Uploads directly to YouTube Shorts via youtube_uploader.py (or saves to cloud_outputs/ on dry run
     or before YouTube OAuth secrets are added).
  8. Persists processed video IDs and uploaded Shorts URLs in cloud_state.json.
"""

import argparse
import datetime as dt
import html
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from collections import deque
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

# Ensure Homebrew paths on macOS local testing
for extra_path in ["/opt/homebrew/bin", "/usr/local/bin"]:
    if extra_path not in os.environ.get("PATH", "") and os.path.exists(extra_path):
        os.environ["PATH"] = extra_path + ":" + os.environ.get("PATH", "")

try:
    import yt_dlp
    from yt_dlp.utils import download_range_func
except ImportError:
    yt_dlp = None
    download_range_func = None

from caption_engine import build_ass_subtitle_file
from face_tracker import compute_face_guided_crop
from music_sync import analyze_music_beats, build_ducked_audio_filter, select_sync_moments
from preset_manager import get_scaled_preset_config
from visual_effects import assemble_complete_video_filtergraph, build_framing_and_crop_filter
from youtube_uploader import has_youtube_credentials, upload_youtube_short

BASE_DIR = Path(__file__).resolve().parent
STATE_PATH = Path(os.environ.get("CLOUD_STATE_PATH", str(BASE_DIR / "cloud_state.json")))
OUTPUT_DIR = Path(os.environ.get("CLOUD_OUTPUT_DIR", str(BASE_DIR / "cloud_outputs")))

GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_AUDIO_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
DEFAULT_GROQ_MODEL = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b").strip() or "openai/gpt-oss-120b"
FALLBACK_GROQ_MODEL = "openai/gpt-oss-20b"
GROQ_WHISPER_MODEL = os.environ.get("GROQ_WHISPER_MODEL", "whisper-large-v3-turbo").strip() or "whisper-large-v3-turbo"

DEFAULT_TOPICS = [
    "discipline motivation podcast interview",
    "mindset success podcast clip",
    "self improvement podcast conversation",
]


def _log(msg: str):
    ts = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    print(f"[{ts}] {msg}", flush=True)


def parse_ts(val: Any) -> float:
    if isinstance(val, (int, float)):
        return max(0.0, float(val))
    s = str(val or "").strip()
    if not s:
        return 0.0
    try:
        if ":" in s:
            parts = [float(p) for p in s.split(":")]
            if len(parts) == 3:
                return parts[0] * 3600 + parts[1] * 60 + parts[2]
            if len(parts) == 2:
                return parts[0] * 60 + parts[1]
        return max(0.0, float(s))
    except Exception:
        return 0.0


def fmt_mmss(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    m, s = divmod(total, 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def safe_stem(title: str, fallback: str = "Motivational_Short") -> str:
    cleaned = re.sub(r"[^A-Za-z0-9 _-]+", "", title).strip()
    cleaned = re.sub(r"[\s_-]+", "_", cleaned).strip("_")[:64]
    return cleaned or fallback


def extract_yt_id(url: str) -> str:
    m = re.search(r"(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{11})", url)
    return m.group(1) if m else ""


def load_state() -> Dict[str, Any]:
    default = {"processed_video_ids": [], "uploads": []}
    if STATE_PATH.exists():
        try:
            data = json.loads(STATE_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("processed_video_ids", [])
                data.setdefault("uploads", [])
                return data
        except Exception as e:
            _log(f"Warning: failed reading state file: {e}")
    return default


def save_state(state: Dict[str, Any]) -> None:
    state["processed_video_ids"] = list(dict.fromkeys(state.get("processed_video_ids", [])))[-500:]
    state["uploads"] = state.get("uploads", [])[-200:]
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, indent=2), encoding="utf-8")


def probe_media(path: str) -> Dict[str, Any]:
    cmd = [
        "ffprobe", "-v", "quiet", "-print_format", "json",
        "-show_streams", "-show_format", path,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    info = json.loads(res.stdout or "{}")
    width, height, duration, has_audio = 1920, 1080, 0.0, False
    for st in info.get("streams", []):
        if st.get("codec_type") == "video":
            width = int(st.get("width") or width)
            height = int(st.get("height") or height)
            duration = max(duration, float(st.get("duration") or 0.0))
        elif st.get("codec_type") == "audio":
            has_audio = True
    fmt_dur = float((info.get("format") or {}).get("duration") or 0.0)
    if fmt_dur > 0:
        duration = fmt_dur
    return {"width": width, "height": height, "duration": duration, "has_audio": has_audio}


def has_videotoolbox() -> bool:
    if platform.system() != "Darwin":
        return False
    res = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True, check=False)
    return "h264_videotoolbox" in (res.stdout or "")


# ==============================================================================
# YOUTUBE SEARCH, TRANSCRIPT & SEGMENT DOWNLOAD
# ==============================================================================

def search_youtube(topic: str, exclude_ids: set, max_results: int = 12) -> List[Dict[str, Any]]:
    opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": True,
        "skip_download": True,
        "noplaylist": True,
    }
    hits: List[Dict[str, Any]] = []
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(f"ytsearch{max_results}:{topic}", download=False)
        for e in (info or {}).get("entries", []) or []:
            if not e:
                continue
            vid = e.get("id") or ""
            if not vid or vid in exclude_ids or e.get("is_live"):
                continue
            dur = float(e.get("duration") or 0.0)
            if dur and (dur < 60 or dur > 3600):
                continue
            url = e.get("url") or f"https://www.youtube.com/watch?v={vid}"
            if not url.startswith("http"):
                url = f"https://www.youtube.com/watch?v={vid}"
            hits.append({"id": vid, "title": e.get("title") or vid, "url": url, "duration": dur})
    return hits


def fetch_video_meta(url: str) -> Dict[str, Any]:
    opts = {"quiet": True, "no_warnings": True, "skip_download": True, "noplaylist": True}
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False) or {}
    return {
        "id": info.get("id") or extract_yt_id(url) or uuid.uuid4().hex[:11],
        "title": info.get("title") or "YouTube Video",
        "url": info.get("webpage_url") or url,
        "duration": float(info.get("duration") or 0.0),
    }


def _clean_sub(raw: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", raw))).strip()


def parse_vtt_to_lines(sub_path: Path, max_chars: int = 16000) -> str:
    content = sub_path.read_text(encoding="utf-8", errors="ignore")
    ts_re = re.compile(r"(\d{1,2}:\d{2}:\d{2}|\d{1,2}:\d{2})[.,]\d{3}\s*-->")
    out, buf, last, cur_ts = [], [], "", None

    def flush():
        nonlocal last, buf
        if cur_ts and buf:
            txt = _clean_sub(" ".join(buf))
            if txt and txt != last and not last.endswith(txt):
                delta = txt[len(last):].strip() if (last and txt.startswith(last)) else txt
                if delta:
                    out.append(f"[{cur_ts}] {delta}")
                last = txt
        buf = []

    for raw in content.splitlines():
        s = raw.strip()
        if not s or s == "WEBVTT" or s.startswith(("Kind:", "Language:", "NOTE")):
            if not s:
                flush()
            continue
        m = ts_re.match(s)
        if m:
            flush()
            cur_ts = fmt_mmss(parse_ts(m.group(1)))
            continue
        if s.isdigit():
            continue
        buf.append(s)
    flush()
    return "\n".join(out)[:max_chars]


def groq_transcribe_audio(
    audio_path: str,
    api_key: str,
    word_timestamps: bool = False,
) -> Dict[str, Any]:
    """Transcribes audio with Groq Whisper (fast, accurate, zero local model weights)."""
    headers = {"Authorization": f"Bearer {api_key}"}
    data: List[Tuple[str, str]] = [
        ("model", GROQ_WHISPER_MODEL),
        ("response_format", "verbose_json"),
    ]
    if word_timestamps:
        data.append(("timestamp_granularities[]", "word"))
        data.append(("timestamp_granularities[]", "segment"))
    else:
        data.append(("timestamp_granularities[]", "segment"))

    with open(audio_path, "rb") as fp:
        resp = requests.post(
            GROQ_AUDIO_URL,
            headers=headers,
            data=data,
            files={"file": (Path(audio_path).name, fp, "application/octet-stream")},
            timeout=120,
        )
    if resp.status_code != 200:
        raise RuntimeError(f"Groq Whisper failed ({resp.status_code}): {resp.text[:300]}")
    return resp.json()


def convert_groq_whisper_to_phrases(whisper_json: Dict[str, Any]) -> List[Dict[str, Any]]:
    words = whisper_json.get("words") or []
    phrases: List[Dict[str, Any]] = []
    if words:
        chunk: List[Dict[str, Any]] = []
        for w in words:
            wt = str(w.get("word", "")).strip()
            if not wt:
                continue
            chunk.append({
                "word": wt,
                "start": round(float(w.get("start", 0.0)), 3),
                "end": round(float(w.get("end", 0.0)), 3),
            })
            if len(chunk) >= 5 or wt.endswith((".", "!", "?")):
                phrases.append({
                    "start": chunk[0]["start"],
                    "end": chunk[-1]["end"],
                    "text": " ".join(x["word"] for x in chunk),
                    "words": chunk,
                })
                chunk = []
        if chunk:
            phrases.append({
                "start": chunk[0]["start"],
                "end": chunk[-1]["end"],
                "text": " ".join(x["word"] for x in chunk),
                "words": chunk,
            })
        return phrases

    for seg in whisper_json.get("segments") or []:
        text = str(seg.get("text", "")).strip()
        if not text:
            continue
        s0 = float(seg.get("start", 0.0))
        s1 = max(s0 + 0.3, float(seg.get("end", s0 + 1.0)))
        tokens = text.split()
        step = (s1 - s0) / max(1, len(tokens))
        wlist = [
            {"word": t, "start": round(s0 + i * step, 3), "end": round(s0 + (i + 1) * step, 3)}
            for i, t in enumerate(tokens)
        ]
        phrases.append({"start": s0, "end": s1, "text": text, "words": wlist})
    return phrases


def fetch_transcript(url: str, work_dir: Path, api_key: str) -> Tuple[str, float]:
    sub_dir = work_dir / "subs"
    sub_dir.mkdir(parents=True, exist_ok=True)
    opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "ignoreerrors": True,
        "writesubtitles": True,
        "writeautomaticsub": True,
        "subtitleslangs": ["en"],
        "subtitlesformat": "vtt/srt",
        "noplaylist": True,
        "outtmpl": str(sub_dir / "%(id)s.%(ext)s"),
    }
    dur = 0.0
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True) or {}
            dur = float(info.get("duration") or 0.0)
    except Exception as e:
        _log(f"Subtitle fetch warning: {e}")

    subs = list(sub_dir.glob("*.vtt")) + list(sub_dir.glob("*.srt"))
    if subs:
        subs.sort(key=lambda p: (0 if ".en" in p.name else 1, p.stat().st_size))
        txt = parse_vtt_to_lines(subs[0])
        if len(txt) >= 120:
            return txt, dur

    # Fallback: download tiny audio and transcribe with Groq Whisper API (25MB cap)
    _log("No captions available (or rate-limited); using Groq Whisper fallback...")
    audio_raw = str(work_dir / "full_audio.%(ext)s")
    a_opts = {
        "quiet": True,
        "no_warnings": True,
        "format": "worstaudio/bestaudio/best",
        "noplaylist": True,
        "outtmpl": audio_raw,
        "max_filesize": 40 * 1024 * 1024,
    }
    with yt_dlp.YoutubeDL(a_opts) as ydl:
        info = ydl.extract_info(url, download=True) or {}
        dur = dur or float(info.get("duration") or 0.0)

    audio_files = [p for p in work_dir.glob("full_audio.*") if p.is_file()]
    if not audio_files:
        return "", dur

    # Re-encode to compact 16kHz mono 32kbps mp3 so Groq's 25MB limit fits ~100 min of speech
    compact_mp3 = str(work_dir / "compact_speech.mp3")
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(audio_files[0]),
         "-vn", "-ac", "1", "-ar", "16000", "-b:a", "32k", "-t", "3600", compact_mp3],
        check=False,
    )
    if not os.path.exists(compact_mp3) or os.path.getsize(compact_mp3) > 24 * 1024 * 1024:
        return "", dur

    wj = groq_transcribe_audio(compact_mp3, api_key=api_key, word_timestamps=False)
    lines = [
        f"[{fmt_mmss(float(s.get('start', 0)))}] {str(s.get('text', '')).strip()}"
        for s in (wj.get("segments") or [])
        if str(s.get("text", "")).strip()
    ]
    return "\n".join(lines)[:16000], dur


def pick_viral_shorts_with_groq(
    transcript: str,
    video_title: str,
    video_dur: float,
    num_clips: int,
    min_sec: int,
    max_sec: int,
    api_key: str,
) -> List[Dict[str, Any]]:
    system_prompt = (
        "You are an expert viral YouTube Shorts editor for motivational content. "
        "Select the strongest self-contained motivational moments from the transcript "
        "and generate a Shorts title, short hook description, and tags for each. "
        "Reply strictly with valid JSON:\n"
        '{"clips": [{"start_time": "MM:SS", "end_time": "MM:SS", '
        '"title": "Short Punchy Title", "description": "1-2 line motivational hook #Shorts", '
        '"tags": ["motivation", "discipline"]}]}'
    )
    user_prompt = (
        f"Source Video: {video_title}\n"
        f"Duration: {fmt_mmss(video_dur) if video_dur else 'unknown'}\n"
        f"Pick up to {num_clips} NON-OVERLAPPING viral motivational clips.\n"
        f"Rules:\n"
        f"- Each clip must be between {min_sec} and {max_sec} seconds.\n"
        f"- Start on a strong hook, end on a complete impactful thought.\n"
        f"- Title: 3-7 punchy English words, no quotes, no emojis.\n"
        f"- Timestamps MUST fall inside the transcript.\n\n"
        f"Transcript:\n{transcript}"
    )
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    last_err = None
    for model in [DEFAULT_GROQ_MODEL, FALLBACK_GROQ_MODEL]:
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.4,
            "response_format": {"type": "json_object"},
        }
        resp = requests.post(GROQ_CHAT_URL, headers=headers, json=payload, timeout=45)
        if resp.status_code == 401:
            raise RuntimeError("Invalid GROQ_API_KEY (401 Unauthorized).")
        if resp.status_code in (400, 404) and model != FALLBACK_GROQ_MODEL:
            last_err = f"{model}: {resp.text[:200]}"
            continue
        if resp.status_code != 200:
            last_err = f"Groq HTTP {resp.status_code}: {resp.text[:300]}"
            break

        content = resp.json()["choices"][0]["message"]["content"]
        raw_clips = json.loads(content).get("clips", [])
        valid: List[Dict[str, Any]] = []
        for item in raw_clips:
            if not isinstance(item, dict):
                continue
            s = parse_ts(item.get("start_time"))
            e = parse_ts(item.get("end_time"))
            title = re.sub(r'["\'#]+', "", str(item.get("title", "")).strip())
            if not title:
                continue
            if video_dur > 0:
                s = max(0.0, min(s, max(0.0, video_dur - 10.0)))
                e = min(video_dur, e)
            dur = e - s
            if dur < max(10, min_sec - 5):
                continue
            if dur > max_sec + 15:
                e = s + max_sec
            if any(not (e <= v["start_sec"] + 2 or s >= v["end_sec"] - 2) for v in valid):
                continue
            valid.append({
                "start_sec": round(s, 2),
                "end_sec": round(e, 2),
                "title": title,
                "safe_title": safe_stem(title, f"Short_{len(valid)+1}"),
                "description": str(item.get("description", "")).strip(),
                "tags": item.get("tags") if isinstance(item.get("tags"), list) else [],
            })
            if len(valid) >= num_clips:
                break
        if valid:
            return valid
        last_err = "Groq returned zero valid non-overlapping clips."

    raise RuntimeError(last_err or "Groq moment selection failed.")


def download_segment(url: str, start_sec: float, end_sec: float, work_dir: Path, tag: str) -> Tuple[Optional[str], float, float]:
    pad_before = min(1.5, start_sec)
    dl_s = max(0.0, start_sec - pad_before)
    dl_e = end_sec + 1.5
    clip_len = max(1.0, end_sec - start_sec)
    base_opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "format": "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[height<=1080][ext=mp4]/best[height<=1080]/best",
        "merge_output_format": "mp4",
        "outtmpl": str(work_dir / f"seg_{tag}.%(ext)s"),
    }
    if download_range_func is not None:
        r_opts = dict(base_opts)
        r_opts["download_ranges"] = download_range_func(None, [(dl_s, dl_e)])
        r_opts["force_keyframes_at_cuts"] = True
        try:
            with yt_dlp.YoutubeDL(r_opts) as ydl:
                ydl.download([url])
            mp4s = [p for p in work_dir.glob(f"seg_{tag}.*") if p.suffix.lower() in {".mp4", ".mkv", ".webm", ".mov"} and p.stat().st_size > 10000]
            if mp4s:
                mp4s.sort(key=lambda p: p.stat().st_size, reverse=True)
                return str(mp4s[0]), pad_before, pad_before + clip_len
        except Exception as e:
            _log(f"Section download failed, falling back to full download: {e}")

    f_opts = dict(base_opts)
    f_opts["outtmpl"] = str(work_dir / f"full_{tag}.%(ext)s")
    with yt_dlp.YoutubeDL(f_opts) as ydl:
        ydl.download([url])
    mp4s = [p for p in work_dir.glob(f"full_{tag}.*") if p.suffix.lower() in {".mp4", ".mkv", ".webm", ".mov"} and p.stat().st_size > 10000]
    if not mp4s:
        return None, 0.0, 0.0
    mp4s.sort(key=lambda p: p.stat().st_size, reverse=True)
    return str(mp4s[0]), start_sec, end_sec


def download_optional_music(music_url: str, work_dir: Path) -> Optional[str]:
    if not music_url:
        return None
    if os.path.exists(music_url):
        return music_url
    dest = work_dir / "bg_music.mp3"
    if music_url.startswith(("http://", "https://")) and ("youtube.com" in music_url or "youtu.be" in music_url):
        opts = {
            "quiet": True,
            "no_warnings": True,
            "format": "bestaudio/best",
            "noplaylist": True,
            "outtmpl": str(work_dir / "bg_music_raw.%(ext)s"),
        }
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([music_url])
            raws = [p for p in work_dir.glob("bg_music_raw.*") if p.is_file()]
            if raws:
                subprocess.run(
                    ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(raws[0]), "-vn", "-t", "180", str(dest)],
                    check=False,
                )
                return str(dest) if dest.exists() else None
        except Exception as e:
            _log(f"Optional music URL skipped: {e}")
    elif music_url.startswith(("http://", "https://")):
        try:
            r = requests.get(music_url, timeout=30)
            if r.status_code == 200 and len(r.content) > 10000:
                dest.write_bytes(r.content)
                return str(dest)
        except Exception as e:
            _log(f"Optional music download skipped: {e}")
    return None


def render_short_clip(
    seg_path: str,
    start_sec: float,
    end_sec: float,
    out_path: str,
    api_key: str,
    work_dir: Path,
    preset_id: str = "motivational_sigma",
    creativity_level: int = 3,
    music_path: Optional[str] = None,
    music_volume: float = 0.16,
) -> Dict[str, Any]:
    v_info = probe_media(seg_path)
    clip_dur = max(1.0, end_sec - start_sec)
    in_w, in_h = v_info["width"], v_info["height"]
    has_audio = v_info["has_audio"]

    # Extract clip audio for Groq word-level transcription
    phrases: List[Dict[str, Any]] = []
    if has_audio:
        seg_audio = str(work_dir / "seg_speech.mp3")
        subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
             "-ss", f"{start_sec:.3f}", "-t", f"{clip_dur:.3f}",
             "-i", seg_path, "-vn", "-ac", "1", "-ar", "16000", "-b:a", "48k", seg_audio],
            check=False,
        )
        if os.path.exists(seg_audio) and os.path.getsize(seg_audio) > 1000:
            try:
                wj = groq_transcribe_audio(seg_audio, api_key=api_key, word_timestamps=True)
                phrases = convert_groq_whisper_to_phrases(wj)
            except Exception as e:
                _log(f"Groq word-level caption error (continuing without captions): {e}")

    preset_cfg = get_scaled_preset_config(preset_id, creativity_level)
    cap_style = dict(preset_cfg["caption_style"])
    # Ensure bold legible font exists on Ubuntu Linux runners
    if platform.system() != "Darwin":
        cap_style["font_name"] = "Liberation Sans"

    _, target_w, target_h = build_framing_and_crop_filter(in_w=in_w, in_h=in_h, aspect_ratio="9:16")
    ass_path = str(work_dir / "captions.ass")
    has_caps = False
    if phrases:
        has_caps = build_ass_subtitle_file(
            phrases=phrases,
            output_ass_path=ass_path,
            font_name=cap_style["font_name"],
            font_size=cap_style["font_size"],
            primary_color=cap_style["primary_color"],
            accent_color=cap_style["accent_color"],
            negative_color=cap_style["negative_color"],
            border_width=cap_style["border_width"],
            shadow_depth=cap_style["shadow_depth"],
            position=cap_style.get("position", "center_lower"),
            animation_style=cap_style["animation_style"],
            play_res_x=target_w,
            play_res_y=target_h,
            uppercase=cap_style["uppercase"],
        )

    pos_x, pos_y, track_desc = compute_face_guided_crop(
        video_path=seg_path,
        start_sec=start_sec,
        duration_sec=min(clip_dur, 15.0),
        aspect_ratio="9:16",
    )

    beat_info = {"bpm": 120.0, "beat_times": [], "downbeats": []}
    if music_path and os.path.exists(music_path):
        beat_info = analyze_music_beats(music_path, start_sec=0.0, duration_sec=clip_dur)

    zoom_cfg = preset_cfg["zoom_dynamics"]
    sync_moments = []
    if zoom_cfg.get("beat_sync") or zoom_cfg.get("mode") in ("punch_in", "beat_punch"):
        sync_moments = select_sync_moments(
            beat_info=beat_info,
            clip_duration=clip_dur,
            creativity_level=creativity_level,
            preset_mode=zoom_cfg.get("mode", "smooth"),
        )

    v_filter, out_w, out_h = assemble_complete_video_filtergraph(
        in_w=in_w,
        in_h=in_h,
        aspect_ratio="9:16",
        pos_x=pos_x,
        pos_y=pos_y,
        preset_config=preset_cfg,
        clip_duration=clip_dur,
        beat_moments=sync_moments,
        ass_subtitle_path=ass_path if has_caps else None,
        out_fps=30.0,
    )

    cmd = ["ffmpeg", "-y", "-hide_banner", "-ss", f"{start_sec:.3f}", "-i", seg_path]
    audio_filter = None
    if music_path and os.path.exists(music_path):
        cmd.extend(["-stream_loop", "-1", "-i", music_path])
        m_cfg = preset_cfg["music_sync"]
        audio_filter = build_ducked_audio_filter(
            clip_duration=clip_dur,
            music_volume=music_volume if music_volume > 0 else m_cfg["default_music_vol"],
            ducking_db=m_cfg["ducking_attenuation_db"],
            fade_in_sec=m_cfg["music_fade_in_sec"],
            fade_out_sec=m_cfg["music_fade_out_sec"],
            has_video_audio=has_audio,
        )
    cmd.extend(["-t", f"{clip_dur:.3f}", "-filter:v", v_filter])
    if audio_filter:
        cmd.extend(["-filter_complex", audio_filter, "-map", "0:v", "-map", "[aout]"])
    elif has_audio:
        cmd.extend(["-c:a", "aac", "-b:a", "192k"])
    else:
        cmd.extend(["-an"])

    if has_videotoolbox():
        cmd.extend(["-c:v", "h264_videotoolbox", "-b:v", "6000k", "-pix_fmt", "yuv420p"])
    else:
        cmd.extend(["-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p"])
    cmd.extend(["-movflags", "+faststart", out_path])

    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    tail: deque = deque(maxlen=15)
    for line in proc.stdout:
        ls = line.strip()
        if ls:
            tail.append(ls)
    proc.wait()
    if proc.returncode != 0 or not os.path.exists(out_path):
        raise RuntimeError(f"FFmpeg render failed ({proc.returncode}): {' | '.join(list(tail)[-4:])}")

    return {
        "duration": round(clip_dur, 2),
        "dimensions": f"{out_w}x{out_h}",
        "captions": has_caps,
        "face_tracking": track_desc,
        "bpm": beat_info.get("bpm", 120.0),
        "beat_sync_moments": sync_moments,
    }


def main():
    parser = argparse.ArgumentParser(description="Cloud YouTube Shorts Auto-Creator & Poster")
    parser.add_argument("--url", type=str, default=os.environ.get("INPUT_URL", "").strip())
    parser.add_argument("--topic", type=str, default=os.environ.get("INPUT_TOPIC", "").strip())
    parser.add_argument("--clips", type=int, default=int(os.environ.get("CLIPS_PER_DAY", "3") or "3"))
    parser.add_argument("--preset", type=str, default=os.environ.get("PRESET_ID", "motivational_sigma").strip())
    parser.add_argument("--dry-run", action="store_true", default=os.environ.get("DRY_RUN", "").lower() in {"1", "true", "yes"})
    args = parser.parse_args()

    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        sys.exit("GROQ_API_KEY environment variable is required.")

    clips_target = max(1, min(3, int(args.clips)))
    min_sec = int(os.environ.get("MIN_CLIP_SEC", "20") or "20")
    max_sec = int(os.environ.get("MAX_CLIP_SEC", "55") or "55")
    creativity = int(os.environ.get("CREATIVITY_LEVEL", "3") or "3")
    music_url = os.environ.get("MUSIC_URL", "").strip()
    music_vol = float(os.environ.get("MUSIC_VOLUME", "0.16") or "0.16")

    can_upload = has_youtube_credentials() and not args.dry_run
    if args.dry_run:
        _log("DRY RUN enabled — clips will be rendered and saved to cloud_outputs/ without uploading.")
    elif not can_upload:
        _log("YouTube OAuth secrets not set — clips will be saved to cloud_outputs/ (artifact fallback).")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    state = load_state()
    processed_ids = set(state.get("processed_video_ids", []))
    work_root = Path(tempfile.mkdtemp(prefix="cloud_clips_"))

    try:
        music_path = download_optional_music(music_url, work_root) if music_url else None

        candidates: List[Dict[str, Any]] = []
        if args.url:
            candidates.append(fetch_video_meta(args.url))
        elif args.topic:
            candidates.extend(search_youtube(args.topic, exclude_ids=processed_ids))
        else:
            env_urls = [u.strip() for u in re.split(r"[\n,]+", os.environ.get("YOUTUBE_URLS", "")) if u.strip()]
            for u in env_urls:
                vid = extract_yt_id(u)
                if vid and vid in processed_ids:
                    continue
                try:
                    candidates.append(fetch_video_meta(u))
                except Exception as e:
                    _log(f"Skipping configured URL {u}: {e}")
            if not candidates:
                env_topics = [t.strip() for t in re.split(r"[\n,]+", os.environ.get("TOPICS", "")) if t.strip()]
                topics = env_topics or DEFAULT_TOPICS
                day_idx = dt.date.today().toordinal() % len(topics)
                for topic in topics[day_idx:] + topics[:day_idx]:
                    _log(f"Searching YouTube topic: {topic}")
                    candidates.extend(search_youtube(topic, exclude_ids=processed_ids))
                    if len(candidates) >= 8:
                        break

        if not candidates:
            sys.exit("No fresh YouTube candidates found.")

        results: List[Dict[str, Any]] = []
        for cand in candidates:
            if len(results) >= clips_target:
                break
            cdir = work_root / f"c_{cand['id']}"
            cdir.mkdir(parents=True, exist_ok=True)
            _log(f"Candidate: {cand['title']} ({cand['url']})")

            try:
                transcript, dur = fetch_transcript(cand["url"], cdir, api_key=api_key)
                video_dur = dur or cand.get("duration", 0.0)
                if len(transcript) < 100:
                    _log("Transcript too short/empty; skipping.")
                    continue

                picks = pick_viral_shorts_with_groq(
                    transcript=transcript,
                    video_title=cand["title"],
                    video_dur=video_dur,
                    num_clips=clips_target - len(results),
                    min_sec=min_sec,
                    max_sec=max_sec,
                    api_key=api_key,
                )
                _log(f"Groq selected {len(picks)} short(s) from '{cand['title']}'")

                for idx, pick in enumerate(picks, start=1):
                    if len(results) >= clips_target:
                        break
                    sdir = cdir / f"s_{idx}"
                    sdir.mkdir(parents=True, exist_ok=True)
                    _log(f"Downloading [{fmt_mmss(pick['start_sec'])}-{fmt_mmss(pick['end_sec'])}] {pick['title']}")
                    seg_path, l_start, l_end = download_segment(cand["url"], pick["start_sec"], pick["end_sec"], sdir, str(idx))
                    if not seg_path:
                        _log("Segment download failed; skipping clip.")
                        continue

                    out_mp4 = str(OUTPUT_DIR / f"{pick['safe_title']}.mp4")
                    if os.path.exists(out_mp4):
                        out_mp4 = str(OUTPUT_DIR / f"{pick['safe_title']}_{idx}.mp4")

                    render_meta = render_short_clip(
                        seg_path=seg_path,
                        start_sec=l_start,
                        end_sec=l_end,
                        out_path=out_mp4,
                        api_key=api_key,
                        work_dir=sdir,
                        preset_id=args.preset,
                        creativity_level=creativity,
                        music_path=music_path,
                        music_volume=music_vol,
                    )
                    _log(f"Rendered {Path(out_mp4).name} ({render_meta['duration']}s, caps={render_meta['captions']})")

                    upload_res = upload_youtube_short(
                        video_path=out_mp4,
                        title=pick["title"],
                        description=pick["description"],
                        tags=pick["tags"],
                        dry_run=not can_upload,
                    )
                    if upload_res.get("uploaded"):
                        _log(f"PUBLISHED: {upload_res['url']} ({upload_res['privacy_status']})")
                        os.remove(out_mp4)  # No need to linger on runner disk after live upload
                    else:
                        _log(f"Prepared (not uploaded): {out_mp4} | title='{upload_res['title']}'")

                    entry = {
                        "date": dt.date.today().isoformat(),
                        "title": pick["title"],
                        "source_url": cand["url"],
                        "source_range": f"{fmt_mmss(pick['start_sec'])}-{fmt_mmss(pick['end_sec'])}",
                        "uploaded": bool(upload_res.get("uploaded")),
                        "youtube_url": upload_res.get("url", ""),
                        "privacy_status": upload_res.get("privacy_status", ""),
                        "render": render_meta,
                    }
                    results.append(entry)
                    state["uploads"].append(entry)

                processed_ids.add(cand["id"])
            except Exception as e:
                if "401" in str(e) and "GROQ" in str(e).upper():
                    raise
                _log(f"Candidate error (moving to next): {e}")
            finally:
                shutil.rmtree(cdir, ignore_errors=True)

        state["processed_video_ids"] = list(processed_ids)
        save_state(state)

        summary = {
            "date": dt.date.today().isoformat(),
            "clips_processed": len(results),
            "uploaded_count": sum(1 for r in results if r["uploaded"]),
            "results": results,
        }
        (OUTPUT_DIR / "run_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(json.dumps(summary, indent=2))
        if not results:
            sys.exit("Zero clips were created in this run.")
    finally:
        shutil.rmtree(work_root, ignore_errors=True)


if __name__ == "__main__":
    main()

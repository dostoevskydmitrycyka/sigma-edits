"""
pipeline/discover.py - Internet Clip Discovery & Cloud Downloader

Finds fresh source videos for a niche using:
  1. Explicit URLs passed via GitHub Actions dispatch input (`custom_urls`)
  2. Configured `seed_urls` in `config/niches.json`
  3. Live YouTube searches via `yt-dlp` (`ytsearchN:...`)

Deduplicates against already-edited video IDs in `data/catalog.json`.
Supports `YTDLP_COOKIES_B64` environment variable (optional GitHub Secret) and
fallback `player_client` settings to maximize reliability on GitHub Actions IPs.
"""

from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set


def prepare_cookies_file(work_dir: Path) -> Optional[str]:
    """
    Restores YouTube cookies using the shared `YT_COOKIES_TXT` secret auto-synced
    from `onelineclips/mycliper` (`dostoevskydmitrycyka/one-line-clipper`).
    Also supports pre-staged `cookies.txt` or `YTDLP_COOKIES_B64` fallback.
    """
    work_dir.mkdir(parents=True, exist_ok=True)
    local_cookie = Path("cookies.txt")
    if local_cookie.exists() and local_cookie.stat().st_size > 100:
        return str(local_cookie.resolve())

    raw_txt = os.environ.get("YT_COOKIES_TXT", "").strip()
    if raw_txt and ("\t" in raw_txt or "# Netscape" in raw_txt):
        cookie_path = work_dir / ".yt_cookies.txt"
        cookie_path.write_text(raw_txt + "\n", encoding="utf-8")
        try:
            os.chmod(cookie_path, 0o600)
        except Exception:
            pass
        return str(cookie_path)

    raw_b64 = os.environ.get("YTDLP_COOKIES_B64", "").strip()
    if raw_b64:
        try:
            decoded = base64.b64decode(raw_b64).decode("utf-8", errors="ignore")
            if "# Netscape" in decoded or "\t" in decoded:
                cookie_path = work_dir / ".yt_cookies.txt"
                cookie_path.write_text(decoded, encoding="utf-8")
                try:
                    os.chmod(cookie_path, 0o600)
                except Exception:
                    pass
                return str(cookie_path)
        except Exception as exc:
            print(f"[discover] Ignoring invalid YTDLP_COOKIES_B64: {exc}", file=sys.stderr)
    return None


def _base_ytdlp_args(cookies_path: Optional[str]) -> List[str]:
    args = [
        "yt-dlp",
        "--no-playlist",
        "--no-warnings",
        "--geo-bypass",
        "--socket-timeout",
        "25",
        "--retries",
        "3",
    ]
    if cookies_path:
        args.extend(["--cookies", cookies_path])
    return args


def _search_query(
    query: str,
    limit: int,
    cookies_path: Optional[str],
) -> List[Dict[str, Any]]:
    cmd = _base_ytdlp_args(cookies_path) + [
        "--flat-playlist",
        "--dump-json",
        f"ytsearch{limit}:{query}",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
    items: List[Dict[str, Any]] = []
    if res.returncode != 0:
        print(f"[discover] Search failed for '{query}': {res.stderr[:240]}", file=sys.stderr)
        return items
    for line in res.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            data = json.loads(line)
            vid = data.get("id")
            if not vid:
                continue
            items.append(
                {
                    "id": vid,
                    "title": data.get("title") or vid,
                    "url": data.get("url") or f"https://www.youtube.com/watch?v={vid}",
                    "duration": float(data.get("duration") or 0.0),
                    "view_count": int(data.get("view_count") or 0),
                    "channel": data.get("channel") or data.get("uploader") or "Unknown",
                }
            )
        except Exception:
            continue
    return items


def _fetch_metadata(url: str, cookies_path: Optional[str]) -> Optional[Dict[str, Any]]:
    for client in (None, "tv,android", "ios,web"):
        cmd = _base_ytdlp_args(cookies_path) + ["--dump-json", "--skip-download"]
        if client:
            cmd.extend(["--extractor-args", f"youtube:player_client={client}"])
        cmd.append(url)
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if res.returncode == 0 and res.stdout.strip():
            try:
                data = json.loads(res.stdout.splitlines()[0])
                return {
                    "id": data.get("id") or "",
                    "title": data.get("title") or "Untitled",
                    "url": data.get("webpage_url") or url,
                    "duration": float(data.get("duration") or 0.0),
                    "view_count": int(data.get("view_count") or 0),
                    "channel": data.get("channel") or data.get("uploader") or "Unknown",
                    "heatmap": data.get("heatmap") or [],
                }
            except Exception:
                continue
    return None


def find_candidates(
    niche: Dict[str, Any],
    seen_source_ids: Set[str],
    custom_urls: Optional[List[str]] = None,
    cookies_path: Optional[str] = None,
    max_candidates: int = 8,
) -> List[Dict[str, Any]]:
    """Returns deduplicated, duration-filtered candidate source videos for a niche."""
    min_d = float(niche.get("min_source_duration", 18))
    max_d = float(niche.get("max_source_duration", 1200))
    candidates: List[Dict[str, Any]] = []
    local_seen: Set[str] = set(seen_source_ids)

    def maybe_add(url: str, raw_meta: Optional[Dict[str, Any]] = None) -> None:
        if len(candidates) >= max_candidates:
            return
        meta = raw_meta or _fetch_metadata(url, cookies_path)
        if not meta:
            return
        vid = str(meta.get("id") or "").strip()
        if not vid or vid in local_seen:
            return
        dur = float(meta.get("duration") or 0.0)
        if dur > 0 and (dur < min_d or dur > max_d):
            return
        # Ensure canonical watch URL for youtube IDs
        if len(vid) == 11 and "youtube" not in meta["url"] and "youtu.be" not in meta["url"]:
            meta["url"] = f"https://www.youtube.com/watch?v={vid}"
        local_seen.add(vid)
        candidates.append(meta)

    # 1. Explicit user-dispatched URLs first
    for u in custom_urls or []:
        u = u.strip()
        if u:
            maybe_add(u)

    # 2. Niche seed URLs
    for u in niche.get("seed_urls", []):
        u = u.strip()
        if u:
            maybe_add(u)

    # 3. Live search queries across YouTube
    if len(candidates) < max_candidates:
        found: List[Dict[str, Any]] = []
        for query in niche.get("search_queries", []):
            found.extend(_search_query(query, limit=6, cookies_path=cookies_path))
        # Sort by view count descending so we pick viral/proven clips
        found.sort(key=lambda x: x.get("view_count", 0), reverse=True)
        for item in found:
            if item["id"] in local_seen:
                continue
            dur = float(item.get("duration") or 0.0)
            if dur > 0 and (dur < min_d or dur > max_d):
                continue
            maybe_add(item["url"], raw_meta=item)
            if len(candidates) >= max_candidates:
                break

    return candidates


def download_video(
    url: str,
    out_dir: Path,
    video_id: str,
    cookies_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Downloads a full compact <=720p MP4 (avoiding fragile --download-sections 403s)
    plus rich JSON metadata (including YouTube heatmap if exposed).
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    out_tmpl = str(out_dir / f"{video_id}.%(ext)s")

    strategies = [
        ("default", None),
        ("tv_web_safari", "youtube:player_client=tv,web_safari"),
        ("mweb_tv", "youtube:player_client=mweb,tv"),
        ("android_vr_ios", "youtube:player_client=android_vr,ios"),
        ("web_embedded_tv", "youtube:player_client=web_embedded,tv"),
    ]
    last_err = ""
    for label, ext_arg in strategies:
        cmd = _base_ytdlp_args(cookies_path) + [
            "-f",
            "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[height<=720][ext=mp4]/best[height<=720]/best",
            "--merge-output-format",
            "mp4",
            "--js-runtimes",
            "node",
            "--remote-components",
            "ejs:github",
            "--write-info-json",
            "-o",
            out_tmpl,
        ]
        if ext_arg:
            cmd.extend(["--extractor-args", ext_arg])
        cmd.append(url)
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
        mp4_path = out_dir / f"{video_id}.mp4"
        if res.returncode == 0 and mp4_path.exists() and mp4_path.stat().st_size > 20_000:
            info_path = out_dir / f"{video_id}.info.json"
            heatmap = []
            title = video_id
            channel = "Unknown"
            duration = 0.0
            if info_path.exists():
                try:
                    info = json.loads(info_path.read_text(encoding="utf-8"))
                    heatmap = info.get("heatmap") or []
                    title = info.get("title") or title
                    channel = info.get("channel") or info.get("uploader") or channel
                    duration = float(info.get("duration") or 0.0)
                except Exception:
                    pass
            return {
                "path": str(mp4_path),
                "heatmap": heatmap,
                "title": title,
                "channel": channel,
                "duration": duration,
                "strategy": label,
            }
        last_err = (res.stderr or res.stdout or "")[-400:]
        print(f"[discover] Download attempt '{label}' failed for {url}: {last_err}", file=sys.stderr)

    raise RuntimeError(f"All yt-dlp download strategies failed for {url}: {last_err}")

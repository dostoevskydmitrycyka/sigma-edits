"""
pipeline/run_cloud.py - End-to-End Cloud Orchestrator for GitHub Actions

Workflow:
  1. Load `config/niches.json` and `data/catalog.json`.
  2. Discover fresh viral clips across the internet for target niche(s).
  3. Find the best aura/sigma moment + drop trigger inside each video.
  4. Render the finished sigma/aura edit (MP4 + JPG thumbnail).
  5. Upload assets to GitHub Release (`sigma-clips`) for permanent public CDN URLs.
  6. Update `data/catalog.json` with rich metadata, captions, and hashtags.

Zero local machine required — designed to run on `ubuntu-latest` GitHub Actions.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

import requests

from pipeline.discover import download_video, find_candidates, prepare_cookies_file
from pipeline.moment_finder import find_best_aura_moment
from pipeline.sigma_editor import render_sigma_edit

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = BASE_DIR / "config" / "niches.json"
CATALOG_PATH = BASE_DIR / "data" / "catalog.json"
WORK_ROOT = BASE_DIR / "work"


def _slugify(text: str, max_len: int = 44) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", (text or "clip").lower()).strip("-")
    return (s[:max_len].strip("-")) or "sigma-clip"


def _now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _load_json(path: Path, fallback: Dict[str, Any]) -> Dict[str, Any]:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return fallback


def _save_json(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _ensure_github_release(owner: str, repo: str, tag: str, token: str) -> Optional[Dict[str, Any]]:
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
    }
    url = f"https://api.github.com/repos/{owner}/{repo}/releases/tags/{tag}"
    resp = requests.get(url, headers=headers, timeout=20)
    if resp.status_code == 200:
        return resp.json()
    create_url = f"https://api.github.com/repos/{owner}/{repo}/releases"
    payload = {
        "tag_name": tag,
        "name": "Sigma Edits Cloud Clip Library",
        "body": "Permanent public cloud storage for Sigma & Aura edits rendered by GitHub Actions.",
        "draft": False,
        "prerelease": False,
    }
    c_resp = requests.post(create_url, headers=headers, json=payload, timeout=25)
    if c_resp.status_code in (200, 201):
        return c_resp.json()
    print(f"[run_cloud] Failed to ensure release '{tag}': {c_resp.status_code} {c_resp.text[:300]}", file=sys.stderr)
    return None


def _upload_release_asset(release: Dict[str, Any], file_path: str, content_type: str, token: str) -> Optional[str]:
    upload_tmpl = release.get("upload_url", "")
    upload_base = upload_tmpl.split("{")[0]
    if not upload_base:
        return None
    filename = os.path.basename(file_path)
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "Content-Type": content_type,
    }
    with open(file_path, "rb") as fh:
        resp = requests.post(
            f"{upload_base}?name={filename}",
            headers=headers,
            data=fh,
            timeout=180,
        )
    if resp.status_code in (200, 201):
        return resp.json().get("browser_download_url")
    print(f"[run_cloud] Upload failed for {filename}: {resp.status_code} {resp.text[:300]}", file=sys.stderr)
    return None


def _build_post_caption(niche: Dict[str, Any], source_title: str, transcript: str) -> str:
    clean_title = re.sub(r"#\S+", "", source_title).strip()
    hook = clean_title[:78] if clean_title else f"{niche['name']} Aura"
    tags = " ".join(niche.get("hashtags", ["#sigma", "#aura", "#viral"]))
    if transcript:
        snippet = transcript[:95].strip()
        return f"{hook}\n\n\"{snippet}...\"\n\n{tags}"
    return f"{hook}\n\n{tags}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Cloud Sigma Edits Runner")
    parser.add_argument("--niche", default="all", help="Niche slug or 'all'")
    parser.add_argument("--count", type=int, default=0, help="Override max clips per niche")
    parser.add_argument("--urls", default="", help="Optional comma/newline-separated custom source URLs")
    parser.add_argument("--watermark", default="", help="Optional watermark handle override")
    parser.add_argument("--sticker", default="", help="Optional sticker pack override")
    parser.add_argument("--music", default="", help="Optional music style override")
    parser.add_argument("--dry-run", action="store_true", help="Render locally in work/ without uploading to Release")
    parser.add_argument("--smoke-test", action="store_true", help="Verify FFmpeg/libass/phonk/sticker stack using a synthetic test clip")
    args = parser.parse_args()

    config = _load_json(CONFIG_PATH, {"defaults": {}, "niches": []})
    defaults = config.get("defaults", {})
    owner = os.environ.get("REPO_OWNER") or defaults.get("github_owner", "dostoevskydmitrycyka")
    repo = os.environ.get("REPO_NAME") or defaults.get("github_repo", "sigma-edits")
    release_tag = defaults.get("release_tag", "sigma-clips")
    gh_token = os.environ.get("GITHUB_TOKEN", "").strip()

    if args.smoke_test:
        WORK_ROOT.mkdir(parents=True, exist_ok=True)
        smoke_dir = WORK_ROOT / "smoke"
        smoke_dir.mkdir(parents=True, exist_ok=True)
        src_mp4 = str(smoke_dir / "src.mp4")
        out_mp4 = str(smoke_dir / "sigma_smoke.mp4")
        out_jpg = str(smoke_dir / "sigma_smoke.jpg")
        # Create a 12s animated test source clip with audio
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30:duration=12",
                "-f", "lavfi", "-i", "sine=frequency=260:sample_rate=44100:duration=12",
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-shortest", src_mp4,
            ],
            check=True,
            timeout=60,
        )
        niche = (config.get("niches") or [{}])[0]
        sample_chunks = [
            {"start": 0.4, "end": 2.4, "text": "HAM TO BHAI"},
            {"start": 2.6, "end": 5.0, "text": "NA CA BAN PAYE"},
            {"start": 5.2, "end": 7.8, "text": "SIGMA AURA DROP"},
        ]
        meta = render_sigma_edit(
            source_video_path=src_mp4,
            start_sec=0.0,
            end_sec=12.0,
            drop_offset_sec=8.4,
            output_mp4_path=out_mp4,
            output_thumb_path=out_jpg,
            niche=niche,
            work_dir=smoke_dir / "edit",
            watermark_override=args.watermark.strip() or "@sigma_preview",
            chunks_override=sample_chunks,
        )
        print("SMOKE_TEST_OK:", json.dumps(meta, indent=2))
        if os.environ.get("VERIFY_RELEASE_UPLOAD") == "1" and gh_token:
            rel = _ensure_github_release(owner, repo, release_tag, gh_token)
            if not rel:
                raise RuntimeError("Release ensure failed during smoke test.")
            test_name = "_smoke_upload_check.jpg"
            test_file = str(smoke_dir / test_name)
            shutil.copy2(out_jpg, test_file)
            up_url = _upload_release_asset(rel, test_file, "image/jpeg", gh_token)
            if not up_url:
                raise RuntimeError("Release asset upload failed during smoke test.")
            check = requests.head(up_url, allow_redirects=True, timeout=20)
            print("RELEASE_UPLOAD_CHECK_HTTP:", check.status_code, up_url)
            # Clean up temporary smoke-check asset so sigma-clips stays spotless
            headers = {"Authorization": f"Bearer {gh_token}", "Accept": "application/vnd.github+json"}
            assets = requests.get(f"https://api.github.com/repos/{owner}/{repo}/releases/{rel['id']}/assets", headers=headers, timeout=20).json()
            for a in assets if isinstance(assets, list) else []:
                if a.get("name") == test_name:
                    requests.delete(f"https://api.github.com/repos/{owner}/{repo}/releases/assets/{a['id']}", headers=headers, timeout=20)
                    print("RELEASE_UPLOAD_CHECK_CLEANED:", a["id"])
        return 0

    catalog = _load_json(
        CATALOG_PATH,
        {
            "version": 1,
            "updated_at": None,
            "repo": f"{owner}/{repo}",
            "release_tag": release_tag,
            "stats": {},
            "clips": [],
        },
    )

    seen_ids: Set[str] = {str(c.get("source_id", "")) for c in catalog.get("clips", []) if c.get("source_id")}
    custom_urls = [u.strip() for u in re.split(r"[\s,]+", args.urls or "") if u.strip().startswith("http")]

    target_niches = [
        n
        for n in config.get("niches", [])
        if args.niche in ("all", "", n.get("slug"), n.get("id"))
    ]
    if not target_niches:
        print(f"[run_cloud] No matching niche found for '{args.niche}'", file=sys.stderr)
        return 1

    WORK_ROOT.mkdir(parents=True, exist_ok=True)
    cookies_path = prepare_cookies_file(WORK_ROOT)

    release = None
    if not args.dry_run and gh_token:
        release = _ensure_github_release(owner, repo, release_tag, gh_token)
        if not release:
            print("[run_cloud] Warning: Could not access GitHub Release; clips won't have CDN URLs.", file=sys.stderr)

    new_clips: List[Dict[str, Any]] = []
    errors: List[str] = []

    for niche in target_niches:
        niche_slug = niche["slug"]
        want_count = args.count if args.count > 0 else int(niche.get("max_clips_per_run", 2))
        print(f"\n=== Niche: {niche['name']} ({niche_slug}) | target={want_count} ===")

        candidates = find_candidates(
            niche=niche,
            seen_source_ids=seen_ids,
            custom_urls=custom_urls if (args.niche == niche_slug or not args.urls or niche == target_niches[0]) else None,
            cookies_path=cookies_path,
            max_candidates=max(want_count * 3, 6),
        )
        print(f"[run_cloud] Found {len(candidates)} candidate(s) for {niche_slug}")

        rendered_for_niche = 0
        for cand in candidates:
            if rendered_for_niche >= want_count:
                break
            vid = cand["id"]
            src_url = cand["url"]
            job_work = WORK_ROOT / f"{niche_slug}_{vid}_{uuid.uuid4().hex[:6]}"
            dl_dir = job_work / "dl"
            try:
                print(f"[run_cloud] Downloading {vid}: {cand['title']}")
                dl = download_video(src_url, dl_dir, vid, cookies_path=cookies_path)
                total_dur = dl["duration"] or cand.get("duration") or 30.0
                if total_dur < 6.0:
                    print(f"[run_cloud] Skipping too-short video {vid} ({total_dur}s)")
                    continue

                moment = find_best_aura_moment(
                    video_path=dl["path"],
                    total_duration=total_dur,
                    min_clip_dur=float(niche.get("clip_duration_min", 16)),
                    max_clip_dur=float(niche.get("clip_duration_max", 28)),
                    heatmap=dl.get("heatmap") or cand.get("heatmap"),
                )
                print(
                    f"[run_cloud] Best moment: {moment['start_sec']}s -> {moment['end_sec']}s "
                    f"(drop +{moment['drop_offset_sec']}s, reason={moment['reason']})"
                )

                clip_id = f"{_slugify(niche_slug, 20)}-{_slugify(dl['title'], 24)}-{uuid.uuid4().hex[:6]}"
                out_dir = WORK_ROOT / "out"
                out_mp4 = str(out_dir / f"{clip_id}.mp4")
                out_jpg = str(out_dir / f"{clip_id}.jpg")

                wm_val = args.watermark.strip() if args.watermark.strip() else None
                stk_val = args.sticker.strip() if args.sticker.strip() else None
                mus_val = args.music.strip() if args.music.strip() else None

                render_meta = render_sigma_edit(
                    source_video_path=dl["path"],
                    start_sec=moment["start_sec"],
                    end_sec=moment["end_sec"],
                    drop_offset_sec=moment["drop_offset_sec"],
                    output_mp4_path=out_mp4,
                    output_thumb_path=out_jpg,
                    niche=niche,
                    work_dir=job_work / "edit",
                    watermark_override=wm_val,
                    sticker_override=stk_val,
                    music_override=mus_val,
                )

                video_url = ""
                thumb_url = ""
                if not args.dry_run and release and gh_token:
                    video_url = _upload_release_asset(release, out_mp4, "video/mp4", gh_token) or ""
                    if os.path.exists(out_jpg):
                        thumb_url = _upload_release_asset(release, out_jpg, "image/jpeg", gh_token) or ""
                    if not video_url:
                        raise RuntimeError("Rendered successfully but GitHub Release asset upload failed.")
                else:
                    video_url = f"file://{out_mp4}"
                    thumb_url = f"file://{out_jpg}" if os.path.exists(out_jpg) else ""

                entry = {
                    "id": clip_id,
                    "niche_slug": niche_slug,
                    "niche_name": niche["name"],
                    "title": re.sub(r"#\S+", "", dl["title"]).strip()[:88] or dl["title"][:88],
                    "caption": _build_post_caption(niche, dl["title"], render_meta.get("transcript_preview", "")),
                    "hashtags": niche.get("hashtags", []),
                    "video_url": video_url,
                    "thumbnail_url": thumb_url,
                    "source_id": vid,
                    "source_url": src_url,
                    "source_channel": dl["channel"],
                    "source_start_sec": moment["start_sec"],
                    "source_end_sec": moment["end_sec"],
                    "moment_reason": moment["reason"],
                    "created_at": _now_iso(),
                    "status": "ready",
                    "edit": render_meta,
                }
                new_clips.append(entry)
                seen_ids.add(vid)
                rendered_for_niche += 1
                print(f"[run_cloud] DONE clip={clip_id} dur={render_meta['duration']}s url={video_url}")
            except Exception as exc:
                msg = f"{niche_slug}/{vid}: {exc}"
                print(f"[run_cloud] ERROR {msg}", file=sys.stderr)
                errors.append(msg)
            finally:
                shutil.rmtree(job_work, ignore_errors=True)

    # Prepend newest edits so dashboard stays fresh-first
    catalog["updated_at"] = _now_iso()
    catalog["repo"] = f"{owner}/{repo}"
    catalog["release_tag"] = release_tag
    catalog["clips"] = new_clips + catalog.get("clips", [])
    status = "success" if new_clips else ("partial_error" if errors else "no_new_clips")
    friendly_err = errors[0][:240] if errors else "No unseen clips matched the niche search queries."
    if errors and any("not a bot" in e.lower() or "sign in to confirm" in e.lower() for e in errors):
        friendly_err = (
            "YouTube requested sign-in on GitHub's runner IP. "
            "Refresh YouTube login in MyCliper and click 'Sync YT Secret -> Both Repos' to update YT_COOKIES_TXT."
        )
    catalog["stats"] = {
        "total_clips": len(catalog["clips"]),
        "last_run_at": _now_iso(),
        "last_run_status": status,
        "last_run_created": len(new_clips),
        "last_run_message": (
            f"Rendered {len(new_clips)} cloud sigma edit(s)."
            if new_clips
            else friendly_err
        ),
    }

    if not args.dry_run:
        _save_json(CATALOG_PATH, catalog)
    else:
        print(json.dumps({"dry_run_new_clips": new_clips, "errors": errors}, indent=2))

    # Cleanup downloaded secrets/temp files (only delete .yt_cookies.txt created by us)
    if cookies_path and os.path.basename(cookies_path) == ".yt_cookies.txt" and os.path.exists(cookies_path):
        try:
            os.remove(cookies_path)
        except Exception:
            pass

    print(f"\n[run_cloud] Finished: status={status} new={len(new_clips)} errors={len(errors)}")
    return 0 if new_clips or not errors else 2


if __name__ == "__main__":
    raise SystemExit(main())

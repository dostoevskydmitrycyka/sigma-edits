#!/usr/bin/env python3
"""
youtube_uploader.py - Lightweight YouTube Shorts Resumable Uploader (Data API v3)

Uses pure HTTP via `requests` with OAuth2 refresh tokens stored in GitHub Secrets:
  - YOUTUBE_CLIENT_ID
  - YOUTUBE_CLIENT_SECRET
  - YOUTUBE_REFRESH_TOKEN
  - YOUTUBE_PRIVACY_STATUS (optional: "public" | "unlisted" | "private", default "public")
"""

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

TOKEN_URL = "https://oauth2.googleapis.com/token"
RESUMABLE_UPLOAD_URL = (
    "https://www.googleapis.com/upload/youtube/v3/videos"
    "?uploadType=resumable&part=snippet,status"
)


def has_youtube_credentials() -> bool:
    return bool(
        os.environ.get("YOUTUBE_CLIENT_ID", "").strip()
        and os.environ.get("YOUTUBE_CLIENT_SECRET", "").strip()
        and os.environ.get("YOUTUBE_REFRESH_TOKEN", "").strip()
    )


def get_access_token(
    client_id: Optional[str] = None,
    client_secret: Optional[str] = None,
    refresh_token: Optional[str] = None,
) -> str:
    cid = (client_id or os.environ.get("YOUTUBE_CLIENT_ID", "")).strip()
    csec = (client_secret or os.environ.get("YOUTUBE_CLIENT_SECRET", "")).strip()
    rtok = (refresh_token or os.environ.get("YOUTUBE_REFRESH_TOKEN", "")).strip()

    if not (cid and csec and rtok):
        raise RuntimeError(
            "Missing YouTube OAuth secrets: YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, YOUTUBE_REFRESH_TOKEN."
        )

    resp = requests.post(
        TOKEN_URL,
        data={
            "client_id": cid,
            "client_secret": csec,
            "refresh_token": rtok,
            "grant_type": "refresh_token",
        },
        timeout=30,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"YouTube OAuth refresh failed ({resp.status_code}): {resp.text[:300]}")
    data = resp.json()
    token = data.get("access_token")
    if not token:
        raise RuntimeError(f"YouTube OAuth response missing access_token: {data}")
    return token


def build_shorts_metadata(
    title: str,
    description: str = "",
    tags: Optional[List[str]] = None,
    privacy_status: Optional[str] = None,
    category_id: str = "22",
) -> Dict[str, Any]:
    clean_title = title.strip()
    if "#shorts" not in clean_title.lower() and len(clean_title) <= 91:
        clean_title = f"{clean_title} #Shorts"
    clean_title = clean_title[:100]

    desc_body = description.strip()
    if "#shorts" not in desc_body.lower():
        suffix = "\n\n#Shorts #Motivation #Discipline #Mindset"
        desc_body = f"{desc_body}{suffix}".strip()
    desc_body = desc_body[:4900]

    merged_tags: List[str] = []
    for t in (tags or []) + ["shorts", "motivation", "discipline", "mindset"]:
        t_clean = str(t).strip().lstrip("#")[:40]
        if t_clean and t_clean.lower() not in {x.lower() for x in merged_tags}:
            merged_tags.append(t_clean)
    merged_tags = merged_tags[:15]

    privacy = (privacy_status or os.environ.get("YOUTUBE_PRIVACY_STATUS", "public")).strip().lower()
    if privacy not in {"public", "unlisted", "private"}:
        privacy = "public"

    return {
        "snippet": {
            "title": clean_title,
            "description": desc_body,
            "tags": merged_tags,
            "categoryId": str(category_id),
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
        },
    }


def upload_youtube_short(
    video_path: str,
    title: str,
    description: str = "",
    tags: Optional[List[str]] = None,
    privacy_status: Optional[str] = None,
    dry_run: bool = False,
) -> Dict[str, Any]:
    vp = Path(video_path)
    if not vp.exists():
        raise FileNotFoundError(f"Video file not found for upload: {video_path}")

    file_size = vp.stat().st_size
    metadata = build_shorts_metadata(
        title=title,
        description=description,
        tags=tags,
        privacy_status=privacy_status,
    )

    if dry_run:
        return {
            "uploaded": False,
            "dry_run": True,
            "title": metadata["snippet"]["title"],
            "privacy_status": metadata["status"]["privacyStatus"],
            "size_bytes": file_size,
            "metadata": metadata,
        }

    access_token = get_access_token()

    # Step 1: Start resumable upload session
    init_headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json; charset=UTF-8",
        "X-Upload-Content-Length": str(file_size),
        "X-Upload-Content-Type": "video/mp4",
    }
    init_resp = requests.post(
        RESUMABLE_UPLOAD_URL,
        headers=init_headers,
        data=json.dumps(metadata).encode("utf-8"),
        timeout=30,
    )
    if init_resp.status_code not in (200, 201):
        raise RuntimeError(f"YouTube upload init failed ({init_resp.status_code}): {init_resp.text[:400]}")

    upload_url = init_resp.headers.get("Location")
    if not upload_url:
        raise RuntimeError("YouTube resumable upload init returned no Location header.")

    # Step 2: Upload MP4 bytes
    with vp.open("rb") as fp:
        put_resp = requests.put(
            upload_url,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Length": str(file_size),
                "Content-Type": "video/mp4",
            },
            data=fp,
            timeout=300,
        )

    if put_resp.status_code not in (200, 201):
        raise RuntimeError(f"YouTube upload failed ({put_resp.status_code}): {put_resp.text[:400]}")

    result = put_resp.json()
    video_id = result.get("id", "")
    return {
        "uploaded": True,
        "video_id": video_id,
        "url": f"https://youtube.com/shorts/{video_id}" if video_id else "",
        "title": metadata["snippet"]["title"],
        "privacy_status": metadata["status"]["privacyStatus"],
    }

"""
pipeline/transcribe.py - Word-Level Speech Transcription + Hinglish Romanization

Uses faster-whisper (CPU int8) on GitHub Actions runners. When `caption_language`
is set to `"hinglish"`, Hindi Devanagari output is transliterated cleanly into
natural uppercase-ready Roman Hindi (e.g., "HAM TO BHAI NA CA BAN PAYE") matching
viral Indian sigma/aura Reels & Shorts.
"""

from __future__ import annotations

import re
import sys
from typing import Any, Dict, List

# Common Devanagari-to-Hinglish polish map applied after algorithmic transliteration
HINGLISH_REPLACEMENTS = {
    "hama": "ham",
    "tuma": "tum",
    "kucha": "kuch",
    "bhii": "bhi",
    "bhaaee": "bhai",
    "bhaii": "bhai",
    "nahiim": "nahin",
    "nahin": "nahin",
    "hain": "hai",
    "main": "main",
    "maim": "main",
    "aura": "aura",
    "pyaara": "pyar",
    "saara": "sara",
    "baata": "baat",
    "saatha": "saath",
    "aaja": "aaj",
    "kala": "kal",
    "saba": "sab",
    "jaba": "jab",
    "kaba": "kab",
    "taba": "tab",
    "hamaara": "hamara",
    "hamaarii": "hamari",
    "tumhaara": "tumhara",
    "zindagii": "zindagi",
    "jindagii": "jindagi",
    "duniyaa": "duniya",
    "paayaa": "paya",
    "paaye": "paye",
    "gaya": "gaya",
    "karanaa": "karna",
    "karanee": "karni",
    "karane": "karne",
    "hotaa": "hota",
    "hotii": "hoti",
    "banaa": "bana",
    "bana": "ban",
    "apanaa": "apna",
    "apanii": "apni",
    "apane": "apne",
    "lagataa": "lagta",
    "sira": "sir",
    "sara": "sir",
    "alaka": "alakh",
    "alakha": "alakh",
    "bacco": "bachho",
    "bachcho": "bachho",
    "paaee": "paye",
    "yaara": "yaar",
    "jaanaa": "jana",
    "aanaa": "aana",
    "motaivation": "motivation",
}

_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")


def _devanagari_to_hinglish(text: str) -> str:
    """Converts Devanagari script to crisp, readable Roman Hindi (Hinglish)."""
    if not _DEVANAGARI_RE.search(text):
        return text

    roman = text
    try:
        from indic_transliteration import sanscript
        from indic_transliteration.sanscript import transliterate

        # ITRANS avoids diacritics, then we clean schwa endings and double vowels
        raw = transliterate(text, sanscript.DEVANAGARI, sanscript.ITRANS)
        # Strip ITRANS casing artifacts & punctuation markers
        raw = raw.replace(".n", "n").replace("M", "n").replace("~N", "n").replace("~n", "n")
        raw = raw.replace("A", "aa").replace("I", "ee").replace("U", "oo")
        raw = raw.replace("RRi", "ri").replace("R^i", "ri")
        raw = raw.replace("chh", "chh").replace("Sh", "sh").replace("shh", "sh")
        raw = raw.lower()
        # Normalize long doubled vowels softly
        raw = re.sub(r"aa+", "a", raw)
        raw = re.sub(r"ee+", "i", raw)
        raw = re.sub(r"oo+", "u", raw)
        raw = re.sub(r"ii+", "i", raw)
        raw = re.sub(r"uu+", "u", raw)
        roman = raw
    except Exception:
        return text

    cleaned_tokens: List[str] = []
    for tok in roman.split():
        m = re.match(r"^([^a-z0-9]*)([a-z0-9']+)([^a-z0-9]*)$", tok)
        if not m:
            cleaned_tokens.append(tok)
            continue
        pre, word, post = m.groups()
        if word in HINGLISH_REPLACEMENTS:
            word = HINGLISH_REPLACEMENTS[word]
        elif len(word) >= 4 and word.endswith("a") and not word.endswith(("ya", "wa", "ha", "na", "ta", "ka", "ra", "la")):
            # Light schwa deletion for natural spoken Hindi feel
            word = word[:-1]
        cleaned_tokens.append(f"{pre}{word}{post}")
    return " ".join(cleaned_tokens)


def transcribe_clip(
    media_path: str,
    caption_language: str = "hinglish",
    model_size: str = "base",
) -> List[Dict[str, Any]]:
    """
    Transcribes a trimmed clip file and returns word-level chunks (2-4 words each)
    tailored for neon-glow cycling captions.
    """
    words_out: List[Dict[str, Any]] = []
    try:
        from faster_whisper import WhisperModel

        model = WhisperModel(model_size, device="cpu", compute_type="int8")
        whisper_lang = None
        if caption_language == "en":
            whisper_lang = "en"
        elif caption_language in {"hi", "hinglish"}:
            whisper_lang = "hi"

        segments, _info = model.transcribe(
            media_path,
            language=whisper_lang,
            beam_size=4,
            word_timestamps=True,
            vad_filter=True,
            vad_parameters=dict(min_silence_duration_ms=250),
        )

        for seg in segments:
            if seg.words:
                for w in seg.words:
                    raw = (w.word or "").strip()
                    if not raw:
                        continue
                    if caption_language == "hinglish":
                        raw = _devanagari_to_hinglish(raw)
                    words_out.append(
                        {
                            "word": raw,
                            "start": round(float(w.start), 3),
                            "end": round(float(w.end), 3),
                        }
                    )
            elif (seg.text or "").strip():
                txt = seg.text.strip()
                if caption_language == "hinglish":
                    txt = _devanagari_to_hinglish(txt)
                toks = txt.split()
                step = max(0.12, (seg.end - seg.start) / max(1, len(toks)))
                for i, tok in enumerate(toks):
                    words_out.append(
                        {
                            "word": tok,
                            "start": round(float(seg.start + i * step), 3),
                            "end": round(float(seg.start + (i + 1) * step), 3),
                        }
                    )
    except Exception as exc:
        print(f"[transcribe] Whisper failed ({exc}); continuing without captions.", file=sys.stderr)
        return []

    return chunk_words_for_sigma(words_out)


def chunk_words_for_sigma(
    words: List[Dict[str, Any]],
    max_words: int = 3,
    max_chars: int = 20,
    pause_split_sec: float = 0.42,
) -> List[Dict[str, Any]]:
    """Groups words into tight punchy 2-4 word neon-glow caption bursts."""
    chunks: List[Dict[str, Any]] = []
    buf: List[Dict[str, Any]] = []
    buf_chars = 0

    def flush() -> None:
        nonlocal buf, buf_chars
        if not buf:
            return
        text = " ".join(w["word"] for w in buf).strip()
        if text:
            chunks.append(
                {
                    "start": buf[0]["start"],
                    "end": max(buf[-1]["end"], buf[0]["start"] + 0.32),
                    "text": text,
                }
            )
        buf = []
        buf_chars = 0

    for w in words:
        w_text = w["word"].strip()
        if not w_text:
            continue
        if buf:
            gap = w["start"] - buf[-1]["end"]
            if gap > pause_split_sec or len(buf) >= max_words or (buf_chars + len(w_text) + 1) > max_chars:
                flush()
        buf.append(w)
        buf_chars += len(w_text) + 1
    flush()
    return chunks

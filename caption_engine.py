"""
caption_engine.py - Modern Animated Caption Engine for Social Media & Fan Edits

Features:
  - Local faster-whisper transcription with word-level timestamps.
  - Uploaded SRT / LRC file parsing and time-alignment.
  - Word-level highlighting (Karaoke style).
  - Semantic keyword emphasis:
      * White (&H00FFFFFF) for ordinary speech.
      * Red / Crimson for dramatic & negative words.
      * Yellow / Gold / Preset accent for impactful keywords.
  - ASS/SSA subtitle generation with customizable font, size, shadows, and animations.
  - Safe-zone positioning to never obscure the speaker's face.
  - Caption preview generator for the UI.
"""

import os
import re
import sys
import html
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

import pysrt

# Semantic keyword dictionaries for intelligent accent coloring
NEGATIVE_WORDS = {
    "danger", "dangerous", "fear", "pain", "death", "die", "died", "dying",
    "loss", "lost", "never", "ruin", "ruined", "hate", "alone", "betray",
    "betrayed", "broken", "broke", "dark", "darkness", "blood", "hell",
    "worst", "failure", "fail", "failed", "trap", "trapped", "lie", "lies",
    "guilt", "suffer", "suffering", "kill", "killed", "grave", "enemy",
    "bleeding", "shame", "cry", "crying", "scared", "toxic", "destroy", "destroyed"
}

IMPORTANT_WORDS = {
    "power", "powerful", "money", "success", "successful", "focus", "focused",
    "build", "dream", "truth", "win", "winner", "unstoppable", "mindset",
    "rule", "rules", "king", "queen", "discipline", "future", "grind",
    "greatness", "millionaire", "billionaire", "master", "mastery", "champion",
    "respect", "loyalty", "legend", "freedom", "fearless", "strength",
    "strong", "purpose", "energy", "hustle", "believe", "glory", "alpha", "rise"
}


def clean_word(w: str) -> str:
    """Strips punctuation and whitespace for keyword lookup."""
    return re.sub(r"[^\w]", "", w).lower()


def classify_word(w: str) -> str:
    """Classifies a word as 'negative', 'important', or 'normal'."""
    cw = clean_word(w)
    if cw in NEGATIVE_WORDS:
        return "negative"
    if cw in IMPORTANT_WORDS:
        return "important"
    return "normal"


def transcribe_with_local_whisper(
    media_path: str,
    start_sec: float = 0.0,
    duration_sec: Optional[float] = None,
    model_size: str = "tiny"
) -> List[Dict[str, Any]]:
    """
    Transcribes media locally using faster-whisper with word-level timestamps.
    Returns list of phrases:
    [
      {
        "start": 0.5,
        "end": 2.1,
        "text": "The secret to power",
        "words": [
           {"word": "The", "start": 0.5, "end": 0.7},
           {"word": "secret", "start": 0.7, "end": 1.2},
           {"word": "to", "start": 1.2, "end": 1.4},
           {"word": "power", "start": 1.4, "end": 2.1}
        ]
      }
    ]
    """
    results: List[Dict[str, Any]] = []
    if not os.path.exists(media_path):
        return results

    try:
        from faster_whisper import WhisperModel
        # Use CPU with int8 quantization for ultra-fast, zero-overhead execution
        model = WhisperModel(model_size, device="cpu", compute_type="int8")

        # If a segment offset is needed, extract or pass start/duration
        segments, info = model.transcribe(
            media_path,
            beam_size=5,
            word_timestamps=True,
            vad_filter=True,
            vad_parameters=dict(min_silence_duration_ms=300)
        )

        for s in segments:
            # Shift relative to start_sec
            s_start = max(0.0, s.start - start_sec)
            s_end = max(0.0, s.end - start_sec)
            if duration_sec and s_start > duration_sec:
                break
            if s.end < start_sec:
                continue

            word_list = []
            if s.words:
                for w in s.words:
                    w_start = max(0.0, w.start - start_sec)
                    w_end = max(0.0, w.end - start_sec)
                    if duration_sec and w_start > duration_sec:
                        break
                    if w.end < start_sec:
                        continue
                    word_list.append({
                        "word": w.word.strip(),
                        "start": round(w_start, 3),
                        "end": round(w_end, 3)
                    })

            # If no word-level details, generate line phrase
            if not word_list and s.text.strip():
                tokens = s.text.strip().split()
                line_dur = max(0.5, s_end - s_start)
                token_step = line_dur / max(1, len(tokens))
                for i, tok in enumerate(tokens):
                    word_list.append({
                        "word": tok,
                        "start": round(s_start + i * token_step, 3),
                        "end": round(s_start + (i + 1) * token_step, 3)
                    })

            if word_list:
                results.append({
                    "start": word_list[0]["start"],
                    "end": word_list[-1]["end"],
                    "text": " ".join([w["word"] for w in word_list]),
                    "words": word_list
                })

    except Exception as e:
        print(f"[caption_engine] Faster-Whisper local transcription failed: {e}", file=sys.stderr)

    return results


def parse_srt_to_phrases(
    srt_path: str,
    start_sec: float = 0.0,
    duration_sec: Optional[float] = None
) -> List[Dict[str, Any]]:
    """
    Parses an uploaded SRT file, shifts timestamps by start_sec,
    and slices into word-level phrases.
    """
    phrases: List[Dict[str, Any]] = []
    if not os.path.exists(srt_path):
        return phrases

    try:
        subs = pysrt.open(srt_path, encoding="utf-8")
    except Exception:
        try:
            subs = pysrt.open(srt_path, encoding="latin-1")
        except Exception:
            return phrases

    for item in subs:
        i_start = (item.start.hours * 3600 + item.start.minutes * 60 + item.start.seconds + item.start.milliseconds / 1000.0) - start_sec
        i_end = (item.end.hours * 3600 + item.end.minutes * 60 + item.end.seconds + item.end.milliseconds / 1000.0) - start_sec

        if duration_sec and i_start > duration_sec:
            break
        if i_end <= 0.0:
            continue

        raw_text = item.text.replace("\n", " ").strip()
        tokens = [t for t in raw_text.split() if t]
        if not tokens:
            continue

        token_dur = max(0.1, (i_end - i_start) / len(tokens))
        word_list = []
        for idx, tok in enumerate(tokens):
            w_start = i_start + (idx * token_dur)
            w_end = w_start + token_dur
            word_list.append({
                "word": tok,
                "start": round(w_start, 3),
                "end": round(w_end, 3)
            })

        phrases.append({
            "start": round(max(0.0, i_start), 3),
            "end": round(min(duration_sec or 9999.0, i_end), 3),
            "text": raw_text,
            "words": word_list
        })

    return phrases


def format_ass_time(seconds: float) -> str:
    """Formats seconds to ASS timecode: H:MM:SS.cc"""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    cs = int(round((seconds - int(seconds)) * 100))
    if cs >= 100:
        cs = 99
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _chunk_phrase_words(
    phrase: Dict[str, Any],
    max_words_per_cue: int = 5
) -> List[Dict[str, Any]]:
    """Splits long phrases into short, punchy social-media caption cues."""
    words = phrase.get("words", [])
    if not words:
        return []
    if len(words) <= max_words_per_cue:
        return [{"start": phrase["start"], "end": phrase["end"], "words": words}]

    cues: List[Dict[str, Any]] = []
    for i in range(0, len(words), max_words_per_cue):
        chunk = words[i:i + max_words_per_cue]
        c_start = chunk[0].get("start", phrase["start"])
        c_end = chunk[-1].get("end", phrase["end"])
        if c_end <= c_start:
            c_end = c_start + 0.35
        cues.append({"start": c_start, "end": c_end, "words": chunk})
    return cues


def build_ass_subtitle_file(
    phrases: List[Dict[str, Any]],
    output_ass_path: str,
    font_name: str = "Helvetica Neue",
    font_size: int = 24,
    primary_color: str = "&H00FFFFFF",
    accent_color: str = "&H0000D0FF",
    negative_color: str = "&H002020FF",
    border_color: str = "&H00000000",
    border_width: float = 2.4,
    shadow_depth: float = 1.5,
    margin_v: Optional[int] = None,
    position: str = "bottom_third",
    animation_style: str = "pop",
    play_res_x: int = 1080,
    play_res_y: int = 1920,
    uppercase: bool = False,
    max_words_per_cue: int = 5
) -> bool:
    """
    Compiles styled phrases into a rich Advanced SubStation Alpha (.ass) file
    with word-level timing, semantic keyword highlights, and animated punch effects.
    Scales preset point sizes cleanly to match high-resolution PlayRes canvases.
    """
    # Scale compact UI preset sizes (20-30pt) up to crisp video-resolution ASS pixels
    if font_size < 45 and max(play_res_x, play_res_y) >= 1000:
        res_scale = min(play_res_x, play_res_y) / 420.0
        eff_font_size = int(round(font_size * res_scale))
        eff_border = round(border_width * min(2.2, max(1.2, res_scale * 0.72)), 1)
        eff_shadow = round(shadow_depth * min(2.0, max(1.1, res_scale * 0.65)), 1)
    else:
        eff_font_size = int(font_size)
        eff_border = round(border_width, 1)
        eff_shadow = round(shadow_depth, 1)

    margin_lr = max(50, int(round(play_res_x * 0.07)))
    if margin_v is not None:
        eff_margin_v = int(margin_v)
    elif position == "center_lower":
        eff_margin_v = int(round(play_res_y * 0.22))
    elif position == "fade_aligned":
        eff_margin_v = int(round(play_res_y * 0.16))
    else:
        eff_margin_v = int(round(play_res_y * 0.12))

    ass_header = f"""[Script Info]
Title: Fan Edit Studio Captions
ScriptType: v4.00+
WrapStyle: 0
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709
PlayResX: {play_res_x}
PlayResY: {play_res_y}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_name},{eff_font_size},{primary_color},&H000000FF,{border_color},&H80000000,-1,0,0,0,100,100,0,0,1,{eff_border:.1f},{eff_shadow:.1f},2,{margin_lr},{margin_lr},{eff_margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []
    prev_end = 0.0

    for phrase in phrases:
        for cue in _chunk_phrase_words(phrase, max_words_per_cue=max_words_per_cue):
            words = cue["words"]
            if not words:
                continue

            cue_start = max(prev_end, float(cue["start"]))
            cue_end = max(cue_start + 0.25, float(cue["end"]))
            prev_end = cue_end

            p_start_str = format_ass_time(cue_start)
            p_end_str = format_ass_time(cue_end)

            # Build animated text with keyword highlighting
            text_parts = []
            for w_info in words:
                raw_w = str(w_info["word"]).replace("\\", "").replace("{", "(").replace("}", ")")
                w_text = raw_w.upper() if uppercase else raw_w
                w_type = classify_word(raw_w)

                # Color override
                if w_type == "negative":
                    color_tag = f"{{\\c{negative_color}}}"
                elif w_type == "important":
                    color_tag = f"{{\\c{accent_color}}}"
                else:
                    color_tag = f"{{\\c{primary_color}}}"

                # Animation override per word
                if animation_style == "pop":
                    # Subtle pop animation on word entrance
                    anim_tag = "{\\t(0,80,\\fscx108\\fscy108)\\t(80,160,\\fscx100\\fscy100)}"
                else:
                    anim_tag = ""

                text_parts.append(f"{color_tag}{anim_tag}{w_text}{{\\c{primary_color}}}")

            line_content = " ".join(text_parts)
            event_line = f"Dialogue: 0,{p_start_str},{p_end_str},Default,,0,0,0,,{line_content}"
            events.append(event_line)

    full_ass = ass_header + "\n".join(events) + "\n"

    try:
        Path(output_ass_path).parent.mkdir(parents=True, exist_ok=True)
        with open(output_ass_path, "w", encoding="utf-8") as f:
            f.write(full_ass)
        return True
    except Exception as e:
        print(f"[caption_engine] Error writing ASS file: {e}", file=sys.stderr)
        return False


def generate_caption_html_preview(
    sample_text: str = "The real secret to success is unstoppable discipline.",
    font_name: str = "Impact",
    font_size: int = 26,
    primary_color_ass: str = "&H00FFFFFF",
    accent_color_ass: str = "&H0000D0FF",
    negative_color_ass: str = "&H002020FF",
    uppercase: bool = False
) -> str:
    """
    Renders an HTML preview of the styled captions for immediate UI feedback.
    Converts ASS hex colors &HAABBGGRR to CSS hex #RRGGBB.
    """
    def ass_to_css_color(ass_color: str, default: str = "#ffffff") -> str:
        try:
            val = ass_color.replace("&H", "").replace("&h", "")
            if len(val) == 8:
                # AABBGGRR -> RRGGBB
                bb = val[2:4]
                gg = val[4:6]
                rr = val[6:8]
                return f"#{rr}{gg}{bb}"
            elif len(val) == 6:
                # BBGGRR -> RRGGBB
                bb = val[0:2]
                gg = val[2:4]
                rr = val[4:6]
                return f"#{rr}{gg}{bb}"
        except Exception:
            pass
        return default

    pri_css = ass_to_css_color(primary_color_ass, "#ffffff")
    acc_css = ass_to_css_color(accent_color_ass, "#facc15")
    neg_css = ass_to_css_color(negative_color_ass, "#ef4444")

    words = sample_text.split()
    spans = []
    for w in words:
        disp_w = w.upper() if uppercase else w
        w_type = classify_word(w)
        if w_type == "negative":
            color = neg_css
            weight = "800"
        elif w_type == "important":
            color = acc_css
            weight = "800"
        else:
            color = pri_css
            weight = "700"

        spans.append(
            f'<span style="color: {color}; font-weight: {weight}; margin: 0 3px; '
            f'text-shadow: -1.5px -1.5px 0 #000, 1.5px -1.5px 0 #000, -1.5px 1.5px 0 #000, 1.5px 1.5px 0 #000, 0 3px 6px rgba(0,0,0,0.8);">'
            f'{html.escape(disp_w)}</span>'
        )

    font_family_css = f"'{font_name}', -apple-system, sans-serif"
    return f"""
    <div style="background: rgba(0,0,0,0.75); padding: 14px 20px; border-radius: 8px; text-align: center; font-family: {font_family_css}; font-size: {font_size}px; letter-spacing: 0.5px; border: 1px solid rgba(255,255,255,0.1);">
      {" ".join(spans)}
    </div>
    """

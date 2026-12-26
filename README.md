# SIGMA EDITS — 100% Cloud Aura & Sigma Edit Clipper

Everything runs **100% in the cloud** (zero local software required):

1. **GitHub Actions** (`.github/workflows/sigma-clipper.yml`) searches the internet for fresh videos per niche, auto-detects the viral punchline/drop window, renders the **sigma / aura edit** with FFmpeg + Whisper + libass, and uploads permanent MP4s + thumbnails to the `sigma-clips` **GitHub Release**.
2. **Vercel Web Platform** (`web/`) gives you dedicated **niche edit pages**, hover-autoplay Reels/Shorts preview, 1-click MP4 downloads, caption/hashtag copying, watermark configuration, and cloud run triggers.

---

## Signature Sigma / Aura Effects Built In

- **Two-Layer Neon-Glow Cycling Italic Uppercase Captions** (`Anton` font, thick blurred neon outer glow rotating Blue → Pink → Orange → Cyan → Yellow → Green → Purple, crisp white core, scale-pop entrance).
- **Hinglish (Roman Hindi) + English Transcription** (`faster-whisper` word-level STT + Devanagari → Hinglish transliteration).
- **Topaz-Style HDR Clarity Color Grade** (subtle denoise + crisp unsharp + deep crushed blacks + vignette; presets: `topaz_hdr`, `dark_noir`, `aura_cyan`, `crimson_rage`).
- **Phonk / Brazilian Funk / Dark Sigma Beat-Drop Climax**:
  - Royalty-free synthesized drift phonk & funk tracks (808 sub, cowbell riff, trap kit, riser, **0.26s silence cutout**, massive bass drop) OR custom music URLs.
  - White flash burst at exact drop timestamp.
  - Beat-synced damped camera shake + slow-mo payoff ramp.
  - Glossy transparent aura sticker overlay (`aura_blue_emoji`, `skull`, `crown`, or `none`) bouncing in on the drop.
- **OpenCV Face-Tracked Framing** (`4:5` or `9:16`) + **Configurable Watermark Handle** per niche page.
- **Auto Moment Finder**: YouTube "Most Replayed" heatmap peaks + RMS/applause surge + pause-to-drop detector.

---

## One-Click Deploy Web Dashboard to Vercel

1. Go to **[vercel.com/new](https://vercel.com/new)** and import `dostoevskydmitrycyka/sigma-edits`.
2. Set **Root Directory** to `web`.
3. Click **Deploy**.
4. *(Optional, for in-dashboard "Run Cloud Edit" & saving watermarks)* Add a **fine-grained GitHub PAT** (only `dostoevskydmitrycyka/sigma-edits`, with **Actions: Read & write** and **Contents: Read & write**) as `GITHUB_TOKEN` in **Vercel → Project Settings → Environment Variables**.

---

## Optional GitHub Secret (If YouTube Rate-Limits Cloud Runner IPs)

GitHub Actions uses datacenter IPs; if `yt-dlp` ever asks to sign in on a runner:
1. Export YouTube Netscape `cookies.txt` from a throwaway browser profile.
2. Encode with `base64 -w0 cookies.txt`.
3. Add it as repository secret **`YTDLP_COOKIES_B64`** under **Settings → Secrets and variables → Actions**.

---

## Repo Layout

```text
config/niches.json          # Niche pages, watermarks, search queries, FX, music styles
data/catalog.json           # Live catalog of cloud-rendered clips (auto-updated by Actions)
pipeline/                   # Python cloud discovery, moment finder, Hinglish STT, phonk synth, FFmpeg renderer
assets/                     # Pre-generated glossy aura stickers & Anton font
.github/workflows/          # Cloud clipper + web build CI
web/                        # Vercel-hosted Next.js 15 App Router dashboard
```

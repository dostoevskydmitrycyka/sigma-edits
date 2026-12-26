"use client";

import { useState } from "react";
import { Save, Plus, Trash2, Copy, Check, ExternalLink, Loader2 } from "lucide-react";
import type { NicheConfig, NichesFile } from "@/lib/types";
import { NavBar } from "./NavBar";

interface SettingsClientProps {
  initialData: NichesFile;
  canWrite: boolean;
  repoUrl: string;
}

function makeBlankNiche(): NicheConfig {
  const id = `niche-${Math.floor(Math.random() * 9000 + 1000)}`;
  return {
    id,
    slug: id,
    name: "New Niche Page",
    description: "Describe your sigma / aura edit niche here.",
    accent_color: "#38bdf8",
    secondary_color: "#ec4899",
    aspect_ratio: "9:16",
    edit_mode: "aura_drop",
    watermark_text: "",
    watermark_position: "bottom_center",
    watermark_opacity: 0.72,
    caption_language: "hinglish",
    caption_style: "neon_glow_cycle",
    glow_palette: ["#3B82F6", "#EC4899", "#F97316", "#06B6D4", "#22C55E"],
    grade_preset: "topaz_hdr",
    sticker_pack: "aura_blue_emoji",
    music_style: "phonk_hard",
    music_urls: [],
    clip_duration_min: 16,
    clip_duration_max: 26,
    max_clips_per_run: 2,
    min_source_duration: 20,
    max_source_duration: 900,
    search_queries: ["sigma motivation speech"],
    seed_urls: [],
    hashtags: ["#sigma", "#aura", "#viral", "#edits"],
  };
}

export function SettingsClient({ initialData, canWrite, repoUrl }: SettingsClientProps) {
  const [data, setData] = useState<NichesFile>(initialData);
  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState<{ ok: boolean; message: string } | null>(null);
  const [copiedJson, setCopiedJson] = useState(false);

  const updateNiche = (idx: number, patch: Partial<NicheConfig>) => {
    setData((prev) => {
      const next = [...prev.niches];
      next[idx] = { ...next[idx], ...patch };
      return { ...prev, niches: next };
    });
  };

  const addNiche = () => {
    setData((prev) => ({ ...prev, niches: [...prev.niches, makeBlankNiche()] }));
  };

  const removeNiche = (idx: number) => {
    setData((prev) => ({ ...prev, niches: prev.niches.filter((_, i) => i !== idx) }));
  };

  const saveToGitHub = async () => {
    setSaving(true);
    setFeedback(null);
    try {
      const res = await fetch("/api/niches", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(data),
      });
      const json = await res.json();
      setFeedback({ ok: Boolean(json.ok), message: json.message || "Saved." });
    } catch (err) {
      setFeedback({ ok: false, message: err instanceof Error ? err.message : "Save failed." });
    } finally {
      setSaving(false);
    }
  };

  const copyJson = () => {
    navigator.clipboard.writeText(JSON.stringify(data, null, 2));
    setCopiedJson(true);
    setTimeout(() => setCopiedJson(false), 1800);
  };

  return (
    <div className="min-h-screen">
      <NavBar niches={data.niches} repoUrl={repoUrl} />

      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
          <div>
            <span className="font-mono text-[10px] uppercase tracking-[0.2em] text-sky-400">
              Cloud Config · config/niches.json
            </span>
            <h1 className="mt-1 font-display text-4xl tracking-wide text-white">
              NICHE PAGES &amp; WATERMARKS
            </h1>
            <p className="mt-1 max-w-2xl text-xs text-slate-400">
              Configure each edit page&apos;s watermark handle, aspect ratio, caption language, sticker drop, music
              style, and auto-search queries.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              onClick={addNiche}
              className="inline-flex items-center gap-1.5 rounded-xl border border-line bg-panel px-4 py-2 text-xs font-semibold text-white hover:border-slate-500"
            >
              <Plus className="h-3.5 w-3.5" />
              Add Niche Page
            </button>
            <button
              onClick={copyJson}
              className="inline-flex items-center gap-1.5 rounded-xl border border-line bg-panel px-4 py-2 text-xs font-semibold text-slate-300 hover:border-slate-500 hover:text-white"
            >
              {copiedJson ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
              Copy JSON
            </button>
            <button
              onClick={saveToGitHub}
              disabled={saving}
              className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-sky-500 via-fuchsia-500 to-amber-500 px-4 py-2 text-xs font-semibold text-obsidian hover:brightness-110 disabled:opacity-60"
            >
              {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />}
              Save to GitHub
            </button>
          </div>
        </div>

        {!canWrite && (
          <div className="mt-5 rounded-xl border border-amber-500/35 bg-amber-500/10 p-3.5 text-xs text-amber-200">
            <strong>Read-only mode:</strong> Add <code className="rounded bg-black/40 px-1.5 py-0.5 font-mono">GITHUB_TOKEN</code>{" "}
            in Vercel → Project Settings → Environment Variables to save directly to GitHub. Until then, click{" "}
            <strong>Copy JSON</strong> and paste into{" "}
            <a
              href={`${repoUrl}/edit/main/config/niches.json`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 underline"
            >
              config/niches.json <ExternalLink className="h-3 w-3" />
            </a>
            .
          </div>
        )}

        {feedback && (
          <div
            className={`mt-4 rounded-xl border p-3 text-xs ${
              feedback.ok
                ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-200"
                : "border-rose-500/40 bg-rose-500/10 text-rose-200"
            }`}
          >
            {feedback.message}
          </div>
        )}

        <div className="mt-6 space-y-5">
          {data.niches.map((n, idx) => (
            <div key={`${n.id}-${idx}`} className="rounded-2xl border border-line bg-panel p-5">
              <div className="flex items-start justify-between gap-4 border-b border-line/70 pb-4">
                <div className="flex items-center gap-3">
                  <span
                    className="h-4 w-4 rounded-full"
                    style={{ backgroundColor: n.accent_color, boxShadow: `0 0 12px ${n.accent_color}` }}
                  />
                  <div>
                    <h2 className="font-display text-2xl tracking-wide text-white">{n.name.toUpperCase()}</h2>
                    <span className="font-mono text-[10px] text-slate-400">/niche/{n.slug}</span>
                  </div>
                </div>
                <button
                  onClick={() => removeNiche(idx)}
                  className="inline-flex items-center gap-1 rounded-lg border border-line px-2.5 py-1.5 text-[11px] text-rose-300 hover:border-rose-500/60"
                >
                  <Trash2 className="h-3 w-3" /> Remove
                </button>
              </div>

              <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-3">
                <Field label="Page Name">
                  <input
                    value={n.name}
                    onChange={(e) => updateNiche(idx, { name: e.target.value })}
                    className="input"
                  />
                </Field>
                <Field label="URL Slug">
                  <input
                    value={n.slug}
                    onChange={(e) => updateNiche(idx, { slug: e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, "-"), id: e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, "-") })}
                    className="input font-mono"
                  />
                </Field>
                <Field label="Watermark Handle (leave blank until ready)">
                  <input
                    value={n.watermark_text}
                    onChange={(e) => updateNiche(idx, { watermark_text: e.target.value })}
                    placeholder="@your_edit_page"
                    className="input font-mono"
                  />
                </Field>

                <Field label="Watermark Position">
                  <select
                    value={n.watermark_position}
                    onChange={(e) => updateNiche(idx, { watermark_position: e.target.value as NicheConfig["watermark_position"] })}
                    className="input"
                  >
                    <option value="bottom_center">Bottom Center</option>
                    <option value="bottom_right">Bottom Right</option>
                    <option value="center_low">Center Lower</option>
                    <option value="top_left">Top Left</option>
                    <option value="top_right">Top Right</option>
                  </select>
                </Field>
                <Field label="Aspect Ratio">
                  <select
                    value={n.aspect_ratio}
                    onChange={(e) => updateNiche(idx, { aspect_ratio: e.target.value as NicheConfig["aspect_ratio"] })}
                    className="input"
                  >
                    <option value="4:5">4:5 (Feed / Aura)</option>
                    <option value="9:16">9:16 (Reels / Shorts)</option>
                    <option value="1:1">1:1 (Square)</option>
                  </select>
                </Field>
                <Field label="Caption Language">
                  <select
                    value={n.caption_language}
                    onChange={(e) => updateNiche(idx, { caption_language: e.target.value as NicheConfig["caption_language"] })}
                    className="input"
                  >
                    <option value="hinglish">Hinglish (Roman Hindi)</option>
                    <option value="en">English</option>
                    <option value="hi">Hindi (Devanagari)</option>
                  </select>
                </Field>

                <Field label="Color Grade Preset">
                  <select
                    value={n.grade_preset}
                    onChange={(e) => updateNiche(idx, { grade_preset: e.target.value as NicheConfig["grade_preset"] })}
                    className="input"
                  >
                    <option value="topaz_hdr">Topaz HDR Clarity</option>
                    <option value="dark_noir">Dark Sigma Noir</option>
                    <option value="aura_cyan">Aura Cyan</option>
                    <option value="crimson_rage">Crimson Rage</option>
                  </select>
                </Field>
                <Field label="Drop Sticker Overlay">
                  <select
                    value={n.sticker_pack}
                    onChange={(e) => updateNiche(idx, { sticker_pack: e.target.value as NicheConfig["sticker_pack"] })}
                    className="input"
                  >
                    <option value="aura_blue_emoji">Glossy Blue Aura Emoji</option>
                    <option value="skull">Sigma Cyan-Eyes Skull</option>
                    <option value="crown">Gold Aura Crown</option>
                    <option value="none">None (Clean)</option>
                  </select>
                </Field>
                <Field label="Music Style">
                  <select
                    value={n.music_style}
                    onChange={(e) => updateNiche(idx, { music_style: e.target.value as NicheConfig["music_style"] })}
                    className="input"
                  >
                    <option value="phonk_hard">Hard Drift Phonk</option>
                    <option value="brazilian_funk">Brazilian Funk</option>
                    <option value="dark_sigma">Dark Sigma Bass</option>
                    <option value="custom_url">Custom Music URL</option>
                  </select>
                </Field>

                <Field label="Edit Mode">
                  <select
                    value={n.edit_mode}
                    onChange={(e) => updateNiche(idx, { edit_mode: e.target.value as NicheConfig["edit_mode"] })}
                    className="input"
                  >
                    <option value="aura_drop">Aura Drop (Dialogue → Phonk Drop)</option>
                    <option value="montage_flash">Montage Flash (Beat Flash Cuts)</option>
                  </select>
                </Field>
                <Field label="Clips Per Cloud Run">
                  <input
                    type="number"
                    min={1}
                    max={5}
                    value={n.max_clips_per_run}
                    onChange={(e) => updateNiche(idx, { max_clips_per_run: Number(e.target.value) || 1 })}
                    className="input font-mono"
                  />
                </Field>
                <Field label="Accent Color">
                  <input
                    type="color"
                    value={n.accent_color}
                    onChange={(e) => updateNiche(idx, { accent_color: e.target.value })}
                    className="h-9 w-full cursor-pointer rounded-lg border border-line bg-obsidian p-1"
                  />
                </Field>
              </div>

              <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
                <Field label="Auto-Search Queries (one per line)">
                  <textarea
                    rows={3}
                    value={n.search_queries.join("\n")}
                    onChange={(e) =>
                      updateNiche(idx, {
                        search_queries: e.target.value.split("\n").map((s) => s.trim()).filter(Boolean),
                      })
                    }
                    className="input font-mono text-[11px]"
                  />
                </Field>
                <Field label="Seed Video URLs (optional, one per line)">
                  <textarea
                    rows={3}
                    value={n.seed_urls.join("\n")}
                    onChange={(e) =>
                      updateNiche(idx, {
                        seed_urls: e.target.value.split("\n").map((s) => s.trim()).filter(Boolean),
                      })
                    }
                    placeholder="https://www.youtube.com/watch?v=..."
                    className="input font-mono text-[11px]"
                  />
                </Field>
              </div>

              <div className="mt-4">
                <Field label="Hashtags (space separated)">
                  <input
                    value={n.hashtags.join(" ")}
                    onChange={(e) =>
                      updateNiche(idx, {
                        hashtags: e.target.value.split(/\s+/).filter(Boolean),
                      })
                    }
                    className="input font-mono text-[11px]"
                  />
                </Field>
              </div>
            </div>
          ))}
        </div>
      </main>

      <style jsx global>{`
        .input {
          width: 100%;
          margin-top: 4px;
          border-radius: 0.5rem;
          border: 1px solid #1d2030;
          background: #060609;
          padding: 0.5rem 0.7rem;
          font-size: 0.75rem;
          color: #f4f6fb;
          outline: none;
        }
        .input:focus {
          border-color: #38bdf8;
        }
      `}</style>
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="block">
      <span className="font-mono text-[10px] uppercase tracking-wider text-slate-400">{label}</span>
      {children}
    </label>
  );
}

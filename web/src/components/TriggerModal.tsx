"use client";

import { useState } from "react";
import { X, CloudLightning, ExternalLink, Loader2 } from "lucide-react";
import type { NicheConfig } from "@/lib/types";

interface TriggerModalProps {
  open: boolean;
  onClose: () => void;
  niches: NicheConfig[];
  defaultNiche?: string;
  repoUrl: string;
}

export function TriggerModal({ open, onClose, niches, defaultNiche, repoUrl }: TriggerModalProps) {
  const [niche, setNiche] = useState(defaultNiche || niches[0]?.slug || "alakh-sir-aura");
  const [count, setCount] = useState("1");
  const [customUrls, setCustomUrls] = useState("");
  const [watermark, setWatermark] = useState("");
  const [sticker, setSticker] = useState("");
  const [music, setMusic] = useState("");
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<{ ok: boolean; message: string } | null>(null);

  if (!open) return null;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setFeedback(null);
    try {
      const res = await fetch("/api/trigger", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ niche, count, custom_urls: customUrls, watermark, sticker, music }),
      });
      const data = await res.json();
      setFeedback({ ok: Boolean(data.ok), message: data.message || "Request sent." });
    } catch (err) {
      setFeedback({ ok: false, message: err instanceof Error ? err.message : "Network error." });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-4 backdrop-blur-md" onClick={onClose}>
      <div
        className="w-full max-w-lg rounded-2xl border border-line bg-panel p-6 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between">
          <div>
            <h2 className="font-display text-2xl tracking-wide text-white">RUN CLOUD EDIT</h2>
            <p className="mt-0.5 text-xs text-slate-400">
              Dispatches GitHub Actions to find clips, apply sigma FX, and upload MP4s directly to the cloud.
            </p>
          </div>
          <button
            onClick={onClose}
            className="flex h-8 w-8 items-center justify-center rounded-lg border border-line text-slate-400 hover:text-white"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={submit} className="mt-5 space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <label className="block">
              <span className="font-mono text-[10px] uppercase tracking-wider text-slate-400">Niche Page</span>
              <select
                value={niche}
                onChange={(e) => setNiche(e.target.value)}
                className="mt-1 w-full rounded-lg border border-line bg-obsidian px-3 py-2 text-sm text-white focus:border-sky-500 focus:outline-none"
              >
                <option value="all">All Niche Pages</option>
                {niches.map((n) => (
                  <option key={n.slug} value={n.slug}>
                    {n.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className="font-mono text-[10px] uppercase tracking-wider text-slate-400">Clips Per Niche</span>
              <select
                value={count}
                onChange={(e) => setCount(e.target.value)}
                className="mt-1 w-full rounded-lg border border-line bg-obsidian px-3 py-2 text-sm text-white focus:border-sky-500 focus:outline-none"
              >
                <option value="1">1 Clip</option>
                <option value="2">2 Clips</option>
                <option value="3">3 Clips</option>
                <option value="5">5 Clips</option>
              </select>
            </label>
          </div>

          <label className="block">
            <span className="font-mono text-[10px] uppercase tracking-wider text-slate-400">
              Custom URLs (Optional — blank = auto-search internet)
            </span>
            <textarea
              value={customUrls}
              onChange={(e) => setCustomUrls(e.target.value)}
              rows={2}
              placeholder="https://www.youtube.com/watch?v=..."
              className="mt-1 w-full rounded-lg border border-line bg-obsidian px-3 py-2 text-xs text-white placeholder:text-slate-600 focus:border-sky-500 focus:outline-none"
            />
          </label>

          <div className="grid grid-cols-3 gap-2.5">
            <label className="block">
              <span className="font-mono text-[10px] uppercase tracking-wider text-slate-400">Watermark</span>
              <input
                value={watermark}
                onChange={(e) => setWatermark(e.target.value)}
                placeholder="@handle"
                className="mt-1 w-full rounded-lg border border-line bg-obsidian px-2.5 py-2 text-xs text-white placeholder:text-slate-600 focus:border-sky-500 focus:outline-none"
              />
            </label>
            <label className="block">
              <span className="font-mono text-[10px] uppercase tracking-wider text-slate-400">Sticker</span>
              <select
                value={sticker}
                onChange={(e) => setSticker(e.target.value)}
                className="mt-1 w-full rounded-lg border border-line bg-obsidian px-2 py-2 text-xs text-white focus:border-sky-500 focus:outline-none"
              >
                <option value="">Default</option>
                <option value="aura_blue_emoji">Blue Aura Emoji</option>
                <option value="skull">Sigma Skull</option>
                <option value="crown">Gold Crown</option>
                <option value="none">None</option>
              </select>
            </label>
            <label className="block">
              <span className="font-mono text-[10px] uppercase tracking-wider text-slate-400">Music</span>
              <select
                value={music}
                onChange={(e) => setMusic(e.target.value)}
                className="mt-1 w-full rounded-lg border border-line bg-obsidian px-2 py-2 text-xs text-white focus:border-sky-500 focus:outline-none"
              >
                <option value="">Default</option>
                <option value="phonk_hard">Hard Phonk</option>
                <option value="brazilian_funk">Brazilian Funk</option>
                <option value="dark_sigma">Dark Sigma</option>
              </select>
            </label>
          </div>

          {feedback && (
            <div
              className={`rounded-xl border p-3 text-xs ${
                feedback.ok
                  ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-200"
                  : "border-amber-500/40 bg-amber-500/10 text-amber-200"
              }`}
            >
              {feedback.message}
              {!feedback.ok && (
                <a
                  href={`${repoUrl}/actions/workflows/sigma-clipper.yml`}
                  target="_blank"
                  rel="noreferrer"
                  className="mt-2 inline-flex items-center gap-1 font-semibold underline"
                >
                  Or run directly in GitHub Actions <ExternalLink className="h-3 w-3" />
                </a>
              )}
            </div>
          )}

          <div className="flex items-center justify-between pt-2">
            <a
              href={`${repoUrl}/actions`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 text-xs text-slate-400 hover:text-white"
            >
              View Actions Logs <ExternalLink className="h-3 w-3" />
            </a>
            <button
              type="submit"
              disabled={busy}
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-sky-500 via-fuchsia-500 to-amber-500 px-5 py-2.5 text-sm font-semibold text-obsidian transition hover:brightness-110 disabled:opacity-60"
            >
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <CloudLightning className="h-4 w-4" />}
              Dispatch Cloud Run
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

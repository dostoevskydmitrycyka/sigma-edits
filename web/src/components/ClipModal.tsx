"use client";

import { useState } from "react";
import { X, Download, Copy, Check, ExternalLink, Zap, Music, Sparkles, Type } from "lucide-react";
import type { ClipEntry } from "@/lib/types";
import { formatBytes, formatRelativeTime } from "@/lib/github";

interface ClipModalProps {
  clip: ClipEntry | null;
  onClose: () => void;
}

export function ClipModal({ clip, onClose }: ClipModalProps) {
  const [copied, setCopied] = useState(false);
  if (!clip) return null;

  const copyAll = () => {
    navigator.clipboard.writeText(clip.caption || clip.title);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 p-4 backdrop-blur-md"
      onClick={onClose}
    >
      <div
        className="relative grid max-h-[92vh] w-full max-w-5xl grid-cols-1 overflow-hidden rounded-2xl border border-line bg-panel shadow-2xl md:grid-cols-[minmax(0,1fr)_360px]"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-center bg-black p-2">
          <video
            key={clip.video_url}
            src={clip.video_url}
            poster={clip.thumbnail_url || undefined}
            controls
            autoPlay
            playsInline
            className="max-h-[82vh] w-auto rounded-lg"
          />
        </div>

        <div className="flex max-h-[92vh] flex-col overflow-y-auto border-l border-line p-5">
          <div className="flex items-start justify-between gap-3">
            <div>
              <span className="font-mono text-[10px] uppercase tracking-[0.18em] text-sky-400">
                {clip.niche_name}
              </span>
              <h2 className="mt-1 text-lg font-bold leading-snug text-white">{clip.title}</h2>
              <p className="mt-0.5 font-mono text-[11px] text-slate-400">
                Created {formatRelativeTime(clip.created_at)} · {formatBytes(clip.edit?.file_size_bytes || 0)}
              </p>
            </div>
            <button
              onClick={onClose}
              className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-line text-slate-400 hover:border-slate-500 hover:text-white"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          <div className="mt-5 grid grid-cols-2 gap-2.5">
            <Stat icon={<Zap className="h-3.5 w-3.5 text-amber-400" />} label="Phonk Drop" value={`${clip.edit?.drop_time_sec?.toFixed(2)}s`} />
            <Stat icon={<Music className="h-3.5 w-3.5 text-fuchsia-400" />} label="Track / BPM" value={`${clip.edit?.bpm} · ${clip.edit?.music_style}`} />
            <Stat icon={<Sparkles className="h-3.5 w-3.5 text-sky-400" />} label="Grade / FX" value={`${clip.edit?.grade_preset} · ${clip.edit?.sticker_pack}`} />
            <Stat icon={<Type className="h-3.5 w-3.5 text-emerald-400" />} label="Captions" value={`${clip.edit?.captions_count} bursts (${clip.edit?.caption_language})`} />
          </div>

          <div className="mt-5">
            <div className="flex items-center justify-between">
              <span className="font-mono text-[10px] uppercase tracking-wider text-slate-400">
                Ready-to-Post Caption & Hashtags
              </span>
              <button
                onClick={copyAll}
                className="flex items-center gap-1 rounded-md border border-line bg-obsidian px-2 py-1 text-[11px] text-slate-300 hover:text-white"
              >
                {copied ? <Check className="h-3 w-3 text-emerald-400" /> : <Copy className="h-3 w-3" />}
                {copied ? "Copied" : "Copy"}
              </button>
            </div>
            <pre className="mt-2 whitespace-pre-wrap rounded-xl border border-line bg-obsidian p-3 font-sans text-xs leading-relaxed text-slate-200">
              {clip.caption}
            </pre>
          </div>

          <div className="mt-5 rounded-xl border border-line bg-obsidian/70 p-3 text-xs text-slate-400">
            <p className="font-mono text-[10px] uppercase tracking-wider text-slate-500">Source Clip</p>
            <p className="mt-1 text-slate-200">{clip.source_channel}</p>
            <p className="mt-0.5 font-mono text-[11px]">
              Window: {clip.source_start_sec.toFixed(1)}s → {clip.source_end_sec.toFixed(1)}s ({clip.moment_reason})
            </p>
            <p className="mt-0.5 font-mono text-[11px]">
              Watermark: {clip.edit?.watermark_text ? clip.edit.watermark_text : "None yet (set in Pages & Watermark)"}
            </p>
            <a
              href={clip.source_url}
              target="_blank"
              rel="noreferrer"
              className="mt-2 inline-flex items-center gap-1 text-sky-400 hover:text-sky-300"
            >
              Open original video <ExternalLink className="h-3 w-3" />
            </a>
          </div>

          <div className="mt-auto flex gap-2 pt-5">
            <a
              href={clip.video_url}
              download
              className="flex flex-1 items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-sky-500 via-fuchsia-500 to-amber-500 px-4 py-2.5 text-sm font-semibold text-obsidian transition hover:brightness-110"
            >
              <Download className="h-4 w-4" />
              Download MP4
            </a>
          </div>
        </div>
      </div>
    </div>
  );
}

function Stat({ icon, label, value }: { icon: React.ReactNode; label: string; value: string }) {
  return (
    <div className="rounded-xl border border-line bg-obsidian p-2.5">
      <div className="flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-wider text-slate-400">
        {icon}
        {label}
      </div>
      <div className="mt-1 truncate text-xs font-semibold text-white">{value}</div>
    </div>
  );
}

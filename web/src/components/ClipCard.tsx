"use client";

import { useState } from "react";
import { Play, Zap, Copy, Check, Download } from "lucide-react";
import type { ClipEntry } from "@/lib/types";
import { formatBytes } from "@/lib/github";

interface ClipCardProps {
  clip: ClipEntry;
  accentColor?: string;
  onSelect: (clip: ClipEntry) => void;
}

export function ClipCard({ clip, accentColor = "#38bdf8", onSelect }: ClipCardProps) {
  const [hovering, setHovering] = useState(false);
  const [copied, setCopied] = useState(false);
  const isFourFive = clip.edit?.aspect_ratio === "4:5";

  const copyCaption = (e: React.MouseEvent) => {
    e.stopPropagation();
    navigator.clipboard.writeText(clip.caption || clip.title);
    setCopied(true);
    setTimeout(() => setCopied(false), 1600);
  };

  return (
    <article
      onClick={() => onSelect(clip)}
      onMouseEnter={() => setHovering(true)}
      onMouseLeave={() => setHovering(false)}
      className="group relative flex cursor-pointer flex-col overflow-hidden rounded-2xl border border-line bg-panel transition duration-200 hover:-translate-y-0.5 hover:border-slate-600"
    >
      <div className={`relative w-full overflow-hidden bg-black ${isFourFive ? "aspect-[4/5]" : "aspect-[9/16]"}`}>
        {hovering && clip.video_url ? (
          <video
            src={clip.video_url}
            autoPlay
            muted
            loop
            playsInline
            className="h-full w-full object-cover"
          />
        ) : clip.thumbnail_url ? (
          <img
            src={clip.thumbnail_url}
            alt={clip.title}
            className="h-full w-full object-cover transition duration-500 group-hover:scale-[1.03]"
          />
        ) : (
          <div className="flex h-full w-full items-center justify-center bg-gradient-to-br from-slate-900 to-black text-slate-600">
            <Play className="h-10 w-10" />
          </div>
        )}

        <div className="pointer-events-none absolute inset-x-0 top-0 flex items-center justify-between bg-gradient-to-b from-black/75 via-black/30 to-transparent p-3">
          <span
            className="inline-flex items-center gap-1 rounded-full border border-white/15 bg-black/55 px-2.5 py-0.5 font-mono text-[10px] uppercase tracking-wider text-white backdrop-blur"
          >
            <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: accentColor }} />
            {clip.edit?.aspect_ratio || "9:16"} · {Math.round(clip.edit?.duration || 0)}s
          </span>
          <span className="inline-flex items-center gap-1 rounded-full bg-black/60 px-2 py-0.5 font-mono text-[10px] text-amber-300 backdrop-blur">
            <Zap className="h-2.5 w-2.5" />
            Drop {clip.edit?.drop_time_sec?.toFixed(1) ?? "0"}s
          </span>
        </div>

        <div className="pointer-events-none absolute inset-0 flex items-center justify-center opacity-0 transition group-hover:opacity-100">
          <div className="flex h-12 w-12 items-center justify-center rounded-full border border-white/30 bg-black/60 backdrop-blur">
            <Play className="ml-0.5 h-5 w-5 fill-white text-white" />
          </div>
        </div>

        <div className="pointer-events-none absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/90 via-black/45 to-transparent p-3.5 pt-10">
          <p className="line-clamp-2 text-sm font-semibold leading-snug text-white">{clip.title}</p>
          <div className="mt-1.5 flex items-center gap-2 font-mono text-[10px] text-slate-300">
            <span>{clip.niche_name}</span>
            <span>·</span>
            <span>{clip.edit?.bpm ?? 130} BPM</span>
            <span>·</span>
            <span>{formatBytes(clip.edit?.file_size_bytes || 0)}</span>
          </div>
        </div>
      </div>

      <div className="flex items-center justify-between gap-2 border-t border-line/70 px-3 py-2.5">
        <span className="truncate font-mono text-[10px] uppercase tracking-wider text-slate-400">
          {clip.edit?.sticker_pack && clip.edit.sticker_pack !== "none"
            ? `${clip.edit.sticker_pack.replace(/_/g, " ")}`
            : "clean drop"}{" "}
          · {clip.edit?.caption_language || "hinglish"}
        </span>
        <div className="flex items-center gap-1.5">
          <button
            onClick={copyCaption}
            className="flex h-7 w-7 items-center justify-center rounded-md border border-line bg-obsidian text-slate-300 transition hover:border-slate-500 hover:text-white"
            title="Copy caption & hashtags"
          >
            {copied ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
          </button>
          <a
            href={clip.video_url}
            download
            onClick={(e) => e.stopPropagation()}
            className="flex h-7 w-7 items-center justify-center rounded-md border border-line bg-obsidian text-slate-300 transition hover:border-slate-500 hover:text-white"
            title="Download MP4"
          >
            <Download className="h-3.5 w-3.5" />
          </a>
        </div>
      </div>
    </article>
  );
}

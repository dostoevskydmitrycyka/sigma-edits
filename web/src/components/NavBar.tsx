"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { CloudLightning, Settings, Github, Sparkles } from "lucide-react";
import type { NicheConfig } from "@/lib/types";

interface NavBarProps {
  niches: NicheConfig[];
  repoUrl: string;
  onOpenTrigger?: () => void;
}

export function NavBar({ niches, repoUrl, onOpenTrigger }: NavBarProps) {
  const pathname = usePathname();

  return (
    <header className="sticky top-0 z-40 border-b border-line/80 bg-obsidian/85 backdrop-blur-xl">
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
        <Link href="/" className="flex items-center gap-2.5 shrink-0">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-gradient-to-br from-sky-500 via-fuchsia-500 to-amber-500 p-[1px]">
            <div className="flex h-full w-full items-center justify-center rounded-[7px] bg-obsidian">
              <Sparkles className="h-4 w-4 text-sky-400" />
            </div>
          </div>
          <div className="leading-none">
            <span className="font-display text-xl tracking-wide text-white glow-text">SIGMA EDITS</span>
            <span className="block font-mono text-[10px] uppercase tracking-[0.2em] text-slate-400">
              100% Cloud Studio
            </span>
          </div>
        </Link>

        <nav className="hidden items-center gap-1 overflow-x-auto md:flex">
          <Link
            href="/"
            className={`rounded-full px-3.5 py-1.5 text-xs font-medium transition ${
              pathname === "/"
                ? "bg-white/10 text-white"
                : "text-slate-400 hover:bg-white/5 hover:text-white"
            }`}
          >
            All Feed
          </Link>
          {niches.map((n) => {
            const active = pathname === `/niche/${n.slug}`;
            return (
              <Link
                key={n.slug}
                href={`/niche/${n.slug}`}
                className={`flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-medium transition whitespace-nowrap ${
                  active ? "bg-white/10 text-white" : "text-slate-400 hover:bg-white/5 hover:text-white"
                }`}
              >
                <span
                  className="h-2 w-2 rounded-full"
                  style={{ backgroundColor: n.accent_color, boxShadow: `0 0 8px ${n.accent_color}` }}
                />
                {n.name}
              </Link>
            );
          })}
        </nav>

        <div className="flex items-center gap-2 shrink-0">
          <a
            href={repoUrl}
            target="_blank"
            rel="noreferrer"
            className="hidden h-9 w-9 items-center justify-center rounded-lg border border-line bg-panel text-slate-300 transition hover:border-slate-500 hover:text-white sm:flex"
            title="View GitHub Repo"
          >
            <Github className="h-4 w-4" />
          </a>
          <Link
            href="/settings"
            className={`flex h-9 items-center gap-1.5 rounded-lg border px-3 text-xs font-medium transition ${
              pathname === "/settings"
                ? "border-sky-500/50 bg-sky-500/15 text-sky-200"
                : "border-line bg-panel text-slate-300 hover:border-slate-500 hover:text-white"
            }`}
          >
            <Settings className="h-3.5 w-3.5" />
            <span className="hidden sm:inline">Pages & Watermark</span>
          </Link>
          {onOpenTrigger && (
            <button
              onClick={onOpenTrigger}
              className="flex h-9 items-center gap-1.5 rounded-lg bg-gradient-to-r from-sky-500 via-fuchsia-500 to-amber-500 px-3.5 text-xs font-semibold text-obsidian transition hover:brightness-110"
            >
              <CloudLightning className="h-3.5 w-3.5" />
              Run Cloud Edit
            </button>
          )}
        </div>
      </div>
    </header>
  );
}

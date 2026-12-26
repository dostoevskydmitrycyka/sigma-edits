"use client";

import { useState, useMemo } from "react";
import Link from "next/link";
import { ArrowUpRight, CloudLightning, Film, RefreshCw, Search, Sparkles } from "lucide-react";
import type { CatalogData, ClipEntry, NicheConfig } from "@/lib/types";
import { formatRelativeTime } from "@/lib/github";
import { NavBar } from "./NavBar";
import { ClipCard } from "./ClipCard";
import { ClipModal } from "./ClipModal";
import { TriggerModal } from "./TriggerModal";

interface FeedClientProps {
  initialCatalog: CatalogData;
  niches: NicheConfig[];
  repoUrl: string;
  activeNicheSlug?: string;
}

export function FeedClient({ initialCatalog, niches, repoUrl, activeNicheSlug }: FeedClientProps) {
  const [catalog, setCatalog] = useState<CatalogData>(initialCatalog);
  const [selectedClip, setSelectedClip] = useState<ClipEntry | null>(null);
  const [triggerOpen, setTriggerOpen] = useState(false);
  const [filterNiche, setFilterNiche] = useState<string>(activeNicheSlug || "all");
  const [query, setQuery] = useState("");
  const [refreshing, setRefreshing] = useState(false);

  const activeNiche = niches.find((n) => n.slug === activeNicheSlug);

  const nicheColorMap = useMemo(() => {
    const m: Record<string, string> = {};
    niches.forEach((n) => {
      m[n.slug] = n.accent_color;
    });
    return m;
  }, [niches]);

  const filteredClips = useMemo(() => {
    return catalog.clips.filter((c) => {
      if (filterNiche !== "all" && c.niche_slug !== filterNiche) return false;
      if (query.trim()) {
        const q = query.toLowerCase();
        return (
          c.title.toLowerCase().includes(q) ||
          c.niche_name.toLowerCase().includes(q) ||
          (c.caption || "").toLowerCase().includes(q)
        );
      }
      return true;
    });
  }, [catalog.clips, filterNiche, query]);

  const refresh = async () => {
    setRefreshing(true);
    try {
      const res = await fetch("/api/catalog", { cache: "no-store" });
      if (res.ok) setCatalog(await res.json());
    } finally {
      setRefreshing(false);
    }
  };

  const statusColor =
    catalog.stats.last_run_status === "success"
      ? "bg-emerald-400"
      : catalog.stats.last_run_status === "partial_error"
      ? "bg-amber-400"
      : "bg-sky-400";

  return (
    <div className="min-h-screen">
      <NavBar niches={niches} repoUrl={repoUrl} onOpenTrigger={() => setTriggerOpen(true)} />

      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
        {activeNiche ? (
          <section className="relative overflow-hidden rounded-3xl border border-line bg-panel p-6 sm:p-8">
            <div
              className="pointer-events-none absolute -right-20 -top-20 h-64 w-64 rounded-full opacity-20 blur-3xl"
              style={{ backgroundColor: activeNiche.accent_color }}
            />
            <div className="relative flex flex-col justify-between gap-6 md:flex-row md:items-end">
              <div>
                <div className="inline-flex items-center gap-2 rounded-full border border-line bg-obsidian px-3 py-1 font-mono text-[10px] uppercase tracking-widest text-slate-300">
                  <span className="h-2 w-2 rounded-full" style={{ backgroundColor: activeNiche.accent_color }} />
                  Niche Edit Page · {activeNiche.aspect_ratio} · {activeNiche.caption_language}
                </div>
                <h1 className="mt-3 font-display text-4xl tracking-wide text-white sm:text-5xl">
                  {activeNiche.name.toUpperCase()}
                </h1>
                <p className="mt-2 max-w-2xl text-sm text-slate-300">{activeNiche.description}</p>
                <div className="mt-4 flex flex-wrap items-center gap-2">
                  {activeNiche.glow_palette.map((hex) => (
                    <span
                      key={hex}
                      className="h-4 w-4 rounded-full border border-white/20"
                      style={{ backgroundColor: hex, boxShadow: `0 0 10px ${hex}` }}
                      title={`Neon glow ${hex}`}
                    />
                  ))}
                  <span className="ml-2 font-mono text-[11px] text-slate-400">
                    Watermark:{" "}
                    <strong className="text-white">
                      {activeNiche.watermark_text || "Not set yet"}
                    </strong>
                  </span>
                  <span className="font-mono text-[11px] text-slate-500">·</span>
                  <span className="font-mono text-[11px] text-slate-400">
                    FX: {activeNiche.grade_preset} / {activeNiche.sticker_pack} / {activeNiche.music_style}
                  </span>
                </div>
              </div>
              <div className="flex shrink-0 gap-2">
                <Link
                  href="/settings"
                  className="rounded-xl border border-line bg-obsidian px-4 py-2.5 text-xs font-semibold text-slate-200 hover:border-slate-500"
                >
                  Edit Page & Watermark
                </Link>
                <button
                  onClick={() => setTriggerOpen(true)}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-sky-500 via-fuchsia-500 to-amber-500 px-4 py-2.5 text-xs font-semibold text-obsidian hover:brightness-110"
                >
                  <CloudLightning className="h-3.5 w-3.5" />
                  Generate New Clip
                </button>
              </div>
            </div>
          </section>
        ) : (
          <>
            <section className="relative overflow-hidden rounded-3xl border border-line bg-panel p-6 sm:p-8">
              <div className="flex flex-col justify-between gap-6 lg:flex-row lg:items-end">
                <div>
                  <div className="inline-flex items-center gap-2 rounded-full border border-line bg-obsidian px-3 py-1 font-mono text-[10px] uppercase tracking-widest text-slate-300">
                    <span className={`h-2 w-2 rounded-full ${statusColor}`} />
                    GitHub Actions Cloud Pipeline · {catalog.stats.last_run_status.replace(/_/g, " ")}
                  </div>
                  <h1 className="mt-3 font-display text-4xl tracking-wide text-white sm:text-6xl glow-text">
                    AUTO SIGMA &amp; AURA EDITS
                  </h1>
                  <p className="mt-2 max-w-2xl text-sm text-slate-300">
                    Zero local processing. GitHub Actions discovers viral clips, adds Topaz-style HDR clarity,
                    neon-glow cycling Hinglish captions, phonk bass-drop shake &amp; aura stickers, and publishes
                    straight to this dashboard.
                  </p>
                </div>

                <div className="grid grid-cols-3 gap-3 shrink-0">
                  <MiniStat label="Cloud Clips" value={String(catalog.clips.length)} />
                  <MiniStat label="Niche Pages" value={String(niches.length)} />
                  <MiniStat label="Last Run" value={formatRelativeTime(catalog.stats.last_run_at)} />
                </div>
              </div>
              {catalog.stats.last_run_message && (
                <p className="mt-4 font-mono text-[11px] text-slate-400">
                  Latest status: <span className="text-slate-200">{catalog.stats.last_run_message}</span>
                </p>
              )}
            </section>

            <section className="mt-8">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="font-mono text-xs uppercase tracking-[0.2em] text-slate-400">Niche Edit Pages</h2>
                <Link href="/settings" className="text-xs text-sky-400 hover:text-sky-300">
                  Manage pages &amp; watermarks →
                </Link>
              </div>
              <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                {niches.map((n) => {
                  const count = catalog.clips.filter((c) => c.niche_slug === n.slug).length;
                  return (
                    <Link
                      key={n.slug}
                      href={`/niche/${n.slug}`}
                      className="group relative overflow-hidden rounded-2xl border border-line bg-panel p-5 transition hover:border-slate-500"
                    >
                      <div
                        className="pointer-events-none absolute -right-8 -top-8 h-28 w-28 rounded-full opacity-15 blur-2xl transition group-hover:opacity-30"
                        style={{ backgroundColor: n.accent_color }}
                      />
                      <div className="relative flex items-start justify-between">
                        <div>
                          <span className="font-mono text-[10px] uppercase tracking-wider text-slate-400">
                            {n.aspect_ratio} · {n.caption_language} · {n.music_style.replace(/_/g, " ")}
                          </span>
                          <h3 className="mt-1 font-display text-2xl tracking-wide text-white">{n.name.toUpperCase()}</h3>
                        </div>
                        <ArrowUpRight className="h-4 w-4 text-slate-500 transition group-hover:text-white" />
                      </div>
                      <p className="relative mt-2 line-clamp-2 text-xs text-slate-400">{n.description}</p>
                      <div className="relative mt-4 flex items-center justify-between border-t border-line/70 pt-3 font-mono text-[11px]">
                        <span className="text-slate-300">{count} rendered clip{count === 1 ? "" : "s"}</span>
                        <div className="flex gap-1">
                          {n.glow_palette.slice(0, 5).map((hex) => (
                            <span
                              key={hex}
                              className="h-2.5 w-2.5 rounded-full"
                              style={{ backgroundColor: hex }}
                            />
                          ))}
                        </div>
                      </div>
                    </Link>
                  );
                })}
              </div>
            </section>
          </>
        )}

        <section className="mt-8">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex flex-wrap items-center gap-2">
              {!activeNiche && (
                <>
                  <FilterPill active={filterNiche === "all"} onClick={() => setFilterNiche("all")} label="All" />
                  {niches.map((n) => (
                    <FilterPill
                      key={n.slug}
                      active={filterNiche === n.slug}
                      onClick={() => setFilterNiche(n.slug)}
                      label={n.name}
                      color={n.accent_color}
                    />
                  ))}
                </>
              )}
              {activeNiche && (
                <span className="font-mono text-xs uppercase tracking-[0.2em] text-slate-400">
                  {filteredClips.length} Edit{filteredClips.length === 1 ? "" : "s"} Ready
                </span>
              )}
            </div>

            <div className="flex items-center gap-2">
              <div className="relative flex-1 sm:w-64">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-500" />
                <input
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Search clips or captions..."
                  className="h-9 w-full rounded-lg border border-line bg-panel pl-8 pr-3 text-xs text-white placeholder:text-slate-500 focus:border-sky-500 focus:outline-none"
                />
              </div>
              <button
                onClick={refresh}
                className="flex h-9 items-center gap-1.5 rounded-lg border border-line bg-panel px-3 text-xs text-slate-300 hover:border-slate-500 hover:text-white"
                title="Refresh catalog from GitHub"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? "animate-spin" : ""}`} />
                Sync
              </button>
            </div>
          </div>

          {filteredClips.length === 0 ? (
            <div className="mt-6 flex flex-col items-center justify-center rounded-3xl border border-dashed border-line bg-panel/60 px-6 py-20 text-center">
              <div className="flex h-14 w-14 items-center justify-center rounded-2xl border border-line bg-obsidian">
                <Film className="h-6 w-6 text-sky-400" />
              </div>
              <h3 className="mt-4 font-display text-2xl tracking-wide text-white">NO CLIPS RENDERED YET</h3>
              <p className="mt-1 max-w-md text-xs text-slate-400">
                Kick off your first GitHub Actions cloud run to auto-discover clips, apply neon-glow sigma FX, and
                publish MP4s straight here.
              </p>
              <button
                onClick={() => setTriggerOpen(true)}
                className="mt-5 inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-sky-500 via-fuchsia-500 to-amber-500 px-5 py-2.5 text-sm font-semibold text-obsidian hover:brightness-110"
              >
                <Sparkles className="h-4 w-4" />
                Run First Cloud Edit
              </button>
            </div>
          ) : (
            <div className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
              {filteredClips.map((clip) => (
                <ClipCard
                  key={clip.id}
                  clip={clip}
                  accentColor={nicheColorMap[clip.niche_slug]}
                  onSelect={setSelectedClip}
                />
              ))}
            </div>
          )}
        </section>
      </main>

      <ClipModal clip={selectedClip} onClose={() => setSelectedClip(null)} />
      <TriggerModal
        open={triggerOpen}
        onClose={() => setTriggerOpen(false)}
        niches={niches}
        defaultNiche={activeNicheSlug}
        repoUrl={repoUrl}
      />
    </div>
  );
}

function MiniStat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl border border-line bg-obsidian/80 px-4 py-3 text-center">
      <div className="font-display text-2xl tracking-wide text-white">{value}</div>
      <div className="font-mono text-[10px] uppercase tracking-wider text-slate-400">{label}</div>
    </div>
  );
}

function FilterPill({
  active,
  onClick,
  label,
  color,
}: {
  active: boolean;
  onClick: () => void;
  label: string;
  color?: string;
}) {
  return (
    <button
      onClick={onClick}
      className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium transition ${
        active
          ? "border-white/25 bg-white/10 text-white"
          : "border-line bg-panel text-slate-400 hover:border-slate-500 hover:text-white"
      }`}
    >
      {color && <span className="h-2 w-2 rounded-full" style={{ backgroundColor: color }} />}
      {label}
    </button>
  );
}

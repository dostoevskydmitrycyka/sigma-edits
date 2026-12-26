import type { CatalogData, NichesFile } from "./types";

export const REPO_OWNER = process.env.GITHUB_OWNER || "dostoevskydmitrycyka";
export const REPO_NAME = process.env.GITHUB_REPO || "sigma-edits";
export const REPO_BRANCH = process.env.GITHUB_BRANCH || "main";
export const REPO_SLUG = `${REPO_OWNER}/${REPO_NAME}`;
export const REPO_URL = `https://github.com/${REPO_SLUG}`;

const RAW_BASE = `https://raw.githubusercontent.com/${REPO_SLUG}/${REPO_BRANCH}`;

const FALLBACK_CATALOG: CatalogData = {
  version: 1,
  updated_at: null,
  repo: REPO_SLUG,
  release_tag: "sigma-clips",
  stats: {
    total_clips: 0,
    last_run_at: null,
    last_run_status: "idle",
    last_run_message: "Unable to reach GitHub raw catalog yet.",
  },
  clips: [],
};

const FALLBACK_NICHES: NichesFile = {
  defaults: {
    watermark_text: "",
    watermark_position: "bottom_center",
    watermark_opacity: 0.72,
    github_owner: REPO_OWNER,
    github_repo: REPO_NAME,
    release_tag: "sigma-clips",
  },
  niches: [],
};

export async function fetchCatalog(): Promise<CatalogData> {
  try {
    const res = await fetch(`${RAW_BASE}/data/catalog.json`, {
      cache: "no-store",
      headers: { Accept: "application/json" },
    });
    if (!res.ok) return FALLBACK_CATALOG;
    return (await res.json()) as CatalogData;
  } catch {
    return FALLBACK_CATALOG;
  }
}

export async function fetchNiches(): Promise<NichesFile> {
  try {
    const res = await fetch(`${RAW_BASE}/config/niches.json`, {
      cache: "no-store",
      headers: { Accept: "application/json" },
    });
    if (!res.ok) return FALLBACK_NICHES;
    return (await res.json()) as NichesFile;
  } catch {
    return FALLBACK_NICHES;
  }
}

export function hasWriteToken(): boolean {
  return Boolean(process.env.GITHUB_TOKEN && process.env.GITHUB_TOKEN.trim().length > 10);
}

export async function dispatchCloudRun(inputs: {
  niche: string;
  count: string;
  custom_urls?: string;
  watermark?: string;
  sticker?: string;
  music?: string;
}): Promise<{ ok: boolean; status: number; message: string }> {
  const token = process.env.GITHUB_TOKEN?.trim();
  if (!token) {
    return {
      ok: false,
      status: 401,
      message:
        "Add GITHUB_TOKEN (fine-grained PAT with Actions:write + Contents:write) to Vercel Environment Variables to trigger runs directly from this dashboard.",
    };
  }
  const url = `https://api.github.com/repos/${REPO_SLUG}/actions/workflows/sigma-clipper.yml/dispatches`;
  const resp = await fetch(url, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${token}`,
      Accept: "application/vnd.github+json",
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      ref: REPO_BRANCH,
      inputs: {
        niche: inputs.niche || "alakh-sir-aura",
        count: String(inputs.count || "1"),
        custom_urls: inputs.custom_urls || "",
        watermark: inputs.watermark || "",
        sticker: inputs.sticker || "",
        music: inputs.music || "",
      },
    }),
  });
  if (resp.status === 204 || resp.ok) {
    return {
      ok: true,
      status: resp.status,
      message: "Cloud GitHub Actions edit job dispatched! New clips will appear automatically in ~2-5 min.",
    };
  }
  const errText = await resp.text();
  return { ok: false, status: resp.status, message: errText.slice(0, 260) };
}

export async function commitNichesFile(nextData: NichesFile): Promise<{ ok: boolean; status: number; message: string }> {
  const token = process.env.GITHUB_TOKEN?.trim();
  if (!token) {
    return {
      ok: false,
      status: 401,
      message:
        "Set GITHUB_TOKEN in Vercel Environment Variables to save niche pages & watermarks directly to GitHub.",
    };
  }
  const apiUrl = `https://api.github.com/repos/${REPO_SLUG}/contents/config/niches.json`;
  const headers = {
    Authorization: `Bearer ${token}`,
    Accept: "application/vnd.github+json",
    "Content-Type": "application/json",
  };

  let sha: string | undefined;
  const getRes = await fetch(`${apiUrl}?ref=${REPO_BRANCH}`, { headers, cache: "no-store" });
  if (getRes.ok) {
    const meta = (await getRes.json()) as { sha?: string };
    sha = meta.sha;
  }

  const contentB64 = Buffer.from(JSON.stringify(nextData, null, 2) + "\n", "utf-8").toString("base64");
  const putRes = await fetch(apiUrl, {
    method: "PUT",
    headers,
    body: JSON.stringify({
      message: "chore(niches): update niche pages & watermark config via Vercel dashboard [skip ci]",
      content: contentB64,
      branch: REPO_BRANCH,
      ...(sha ? { sha } : {}),
    }),
  });

  if (putRes.ok) {
    return { ok: true, status: putRes.status, message: "Saved niche pages & watermark config to GitHub." };
  }
  const errText = await putRes.text();
  return { ok: false, status: putRes.status, message: errText.slice(0, 260) };
}

export function formatBytes(bytes: number): string {
  if (!bytes || bytes <= 0) return "—";
  const mb = bytes / (1024 * 1024);
  return mb >= 1 ? `${mb.toFixed(1)} MB` : `${Math.round(bytes / 1024)} KB`;
}

export function formatRelativeTime(iso: string | null): string {
  if (!iso) return "Never";
  const diffSec = Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 1000));
  if (diffSec < 60) return `${diffSec}s ago`;
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`;
  if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}h ago`;
  return `${Math.floor(diffSec / 86400)}d ago`;
}

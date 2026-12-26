export interface EditMeta {
  duration: number;
  drop_time_sec: number;
  width: number;
  height: number;
  aspect_ratio: string;
  bpm: number;
  music_style: string;
  music_source: string;
  sticker_pack: string;
  grade_preset: string;
  watermark_text: string;
  caption_language: string;
  captions_count: number;
  transcript_preview: string;
  face_center: [number, number];
  file_size_bytes: number;
}

export interface ClipEntry {
  id: string;
  niche_slug: string;
  niche_name: string;
  title: string;
  caption: string;
  hashtags: string[];
  video_url: string;
  thumbnail_url: string;
  source_id: string;
  source_url: string;
  source_channel: string;
  source_start_sec: number;
  source_end_sec: number;
  moment_reason: string;
  created_at: string;
  status: string;
  edit: EditMeta;
}

export interface CatalogData {
  version: number;
  updated_at: string | null;
  repo: string;
  release_tag: string;
  stats: {
    total_clips: number;
    last_run_at: string | null;
    last_run_status: string;
    last_run_created?: number;
    last_run_message?: string;
  };
  clips: ClipEntry[];
}

export interface NicheConfig {
  id: string;
  slug: string;
  name: string;
  description: string;
  accent_color: string;
  secondary_color: string;
  aspect_ratio: "4:5" | "9:16" | "1:1" | "16:9";
  edit_mode: "aura_drop" | "montage_flash";
  watermark_text: string;
  watermark_position: "bottom_center" | "bottom_right" | "top_left" | "top_right" | "center_low";
  watermark_opacity: number;
  caption_language: "hinglish" | "en" | "hi";
  caption_style: string;
  glow_palette: string[];
  grade_preset: "topaz_hdr" | "dark_noir" | "aura_cyan" | "crimson_rage";
  sticker_pack: "aura_blue_emoji" | "skull" | "crown" | "none";
  music_style: "phonk_hard" | "brazilian_funk" | "dark_sigma" | "custom_url";
  music_urls: string[];
  clip_duration_min: number;
  clip_duration_max: number;
  max_clips_per_run: number;
  min_source_duration: number;
  max_source_duration: number;
  search_queries: string[];
  seed_urls: string[];
  hashtags: string[];
}

export interface NichesFile {
  defaults: {
    watermark_text: string;
    watermark_position: string;
    watermark_opacity: number;
    github_owner: string;
    github_repo: string;
    release_tag: string;
  };
  niches: NicheConfig[];
}

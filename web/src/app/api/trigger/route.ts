import { NextRequest, NextResponse } from "next/server";
import { dispatchCloudRun, hasWriteToken } from "@/lib/github";

export const dynamic = "force-dynamic";

export async function GET() {
  return NextResponse.json({ can_trigger: hasWriteToken() });
}

export async function POST(req: NextRequest) {
  try {
    const body = (await req.json()) as {
      niche?: string;
      count?: string | number;
      custom_urls?: string;
      watermark?: string;
      sticker?: string;
      music?: string;
    };
    const result = await dispatchCloudRun({
      niche: body.niche || "alakh-sir-aura",
      count: String(body.count ?? 1),
      custom_urls: body.custom_urls || "",
      watermark: body.watermark || "",
      sticker: body.sticker || "",
      music: body.music || "",
    });
    return NextResponse.json(result, { status: result.ok ? 200 : result.status });
  } catch (err) {
    return NextResponse.json(
      { ok: false, message: err instanceof Error ? err.message : "Trigger failed." },
      { status: 500 }
    );
  }
}

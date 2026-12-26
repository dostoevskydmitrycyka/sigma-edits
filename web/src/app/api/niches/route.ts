import { NextRequest, NextResponse } from "next/server";
import { commitNichesFile, fetchNiches, hasWriteToken } from "@/lib/github";
import type { NichesFile } from "@/lib/types";

export const dynamic = "force-dynamic";

export async function GET() {
  const data = await fetchNiches();
  return NextResponse.json({ ...data, can_write: hasWriteToken() });
}

export async function PUT(req: NextRequest) {
  try {
    const body = (await req.json()) as NichesFile;
    if (!body || !Array.isArray(body.niches)) {
      return NextResponse.json({ ok: false, message: "Invalid niches payload." }, { status: 400 });
    }
    const result = await commitNichesFile(body);
    return NextResponse.json(result, { status: result.ok ? 200 : result.status });
  } catch (err) {
    return NextResponse.json(
      { ok: false, message: err instanceof Error ? err.message : "Failed to save config." },
      { status: 500 }
    );
  }
}

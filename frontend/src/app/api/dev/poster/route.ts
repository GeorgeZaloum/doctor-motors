import { writeFile, mkdir } from "node:fs/promises";
import path from "node:path";

import { type NextRequest, NextResponse } from "next/server";

/**
 * Dev tool (never in production): saves a hero poster rendered by the live 3D stage (`/?poster=1`, see
 * PosterCapture in components/three/studio.tsx) to public/posters/. Only the four known file names are accepted.
 */
const NAMES = new Set(["hero-landscape-day", "hero-landscape-night", "hero-portrait-day", "hero-portrait-night"]);

export async function POST(request: NextRequest) {
  if (process.env.NODE_ENV === "production") return new NextResponse(null, { status: 404 });
  const host = request.nextUrl.hostname;
  if (host !== "localhost" && host !== "127.0.0.1") return new NextResponse(null, { status: 404 });
  const body = (await request.json().catch(() => null)) as { name?: string; image?: string } | null;
  const match = body?.image?.match(/^data:image\/webp;base64,([A-Za-z0-9+/=]+)$/);
  if (!body?.name || !NAMES.has(body.name) || !match) return NextResponse.json({ error: "bad request" }, { status: 400 });
  const dir = path.join(process.cwd(), "public", "posters");
  await mkdir(dir, { recursive: true });
  await writeFile(path.join(dir, `${body.name}.webp`), Buffer.from(match[1], "base64"));
  return NextResponse.json({ saved: `/posters/${body.name}.webp` });
}

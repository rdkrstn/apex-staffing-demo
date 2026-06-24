import { NextResponse } from "next/server";

/**
 * Server-side proxy: POST /api/search -> match service POST /search.
 *
 * The browser calls this same-origin route, avoiding the CORS preflight that
 * blocked the previous direct browser fetch to http://localhost:8000/search.
 * The Next server forwards to match server-to-server (no CORS). Upstream is a
 * runtime server-side env (NOT NEXT_PUBLIC_*), mirroring the repo's
 * <SERVICE>_URL convention (e.g. CANDIDATE_URL=http://candidate:8001).
 */
export async function POST(req: Request) {
  const upstream = process.env.MATCH_URL?.replace(/\/+$/, "") ?? "http://localhost:8000";

  let payload: unknown;
  try {
    payload = await req.json();
  } catch {
    return NextResponse.json({ error: "Invalid JSON body." }, { status: 400 });
  }

  // Mirror the page contract: { query: string (non-empty), limit?: number }.
  const query =
    typeof (payload as { query?: unknown }).query === "string"
      ? (payload as { query: string }).query.trim()
      : "";
  if (!query) {
    return NextResponse.json({ error: "Body must include a non-empty 'query'." }, { status: 400 });
  }
  const limitRaw = (payload as { limit?: unknown }).limit;
  const limit =
    typeof limitRaw === "number" && Number.isFinite(limitRaw) && limitRaw > 0 ? limitRaw : 3;

  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 30_000);

  try {
    const res = await fetch(`${upstream}/search`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query, limit }),
      signal: controller.signal,
    });

    clearTimeout(timeout);

    if (!res.ok) {
      const text = await res.text().catch(() => "");
      return NextResponse.json(
        { error: `Match service returned ${res.status} ${res.statusText}${text ? ` — ${text.slice(0, 200)}` : ""}` },
        { status: 502 }
      );
    }

    const data: unknown = await res.json();
    return NextResponse.json(data);
  } catch (err) {
    clearTimeout(timeout);
    const aborted = err instanceof Error && err.name === "AbortError";
    return NextResponse.json(
      { error: aborted ? "Match service timed out." : "Could not reach the match service." },
      { status: 502 }
    );
  }
}
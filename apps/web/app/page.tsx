"use client";

import { useState, useCallback, type FormEvent } from "react";
import { Search, Loader2, AlertCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { cn } from "@/lib/utils";

/** Shape returned by the match service `/search` endpoint. */
interface MatchResult {
  candidate_id: string;
  name: string;
  role_target?: string | null;
  score: number;
  evidence_quote: string;
}

type Status = "idle" | "loading" | "error" | "done";

/**
 * Same-origin proxy route -> match /search. The browser posts here (no CORS);
 * the Next server forwards to the match service server-side. See
 * app/api/search/route.ts.
 */
const SEARCH_ENDPOINT = "/api/search";

/** Format a 0–1 score as a two-decimal number (e.g. 0.87). */
function formatScore(score: number): string {
  const n = Number.isFinite(score) ? Math.max(0, Math.min(1, score)) : 0;
  return n.toFixed(2);
}

export default function Page() {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState<Status>("idle");
  const [results, setResults] = useState<MatchResult[]>([]);
  const [error, setError] = useState<string>("");

  const onSubmit = useCallback(async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const q = query.trim();
    if (!q || status === "loading") return;

    setStatus("loading");
    setError("");

    try {
      const res = await fetch(SEARCH_ENDPOINT, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: q, limit: 3 }),
      });

      if (!res.ok) {
        const text = await res.text().catch(() => "");
        throw new Error(
          `Match service returned ${res.status} ${res.statusText}${text ? ` — ${text.slice(0, 200)}` : ""}`
        );
      }

      const data: unknown = await res.json();
      if (!Array.isArray(data)) {
        throw new Error("Match service returned a non-array response.");
      }

      setResults(data as MatchResult[]);
      setStatus("done");
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Unknown error";
      setError(msg);
      setResults([]);
      setStatus("error");
    }
  }, [query, status]);

  const loading = status === "loading";

  return (
    <main className="mx-auto w-full max-w-3xl px-5 py-16 sm:py-20">
      <header className="mb-10">
        <p className="mb-2 inline-flex items-center gap-2 text-xs font-medium uppercase tracking-[0.2em] text-accent">
          <span className="h-1.5 w-1.5 rounded-full bg-accent" aria-hidden="true" />
          Apex Staffing
        </p>
        <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">
          Candidate Match
        </h1>
        <p className="mt-2 text-sm text-ink-soft">
          Describe the role. We surface the top-3 candidates with evidence.
        </p>
      </header>

      <form onSubmit={onSubmit} className="mb-8" role="search">
        <label htmlFor="query" className="sr-only">
          Search query — describe the role or skills you need
        </label>
        <div className="flex flex-col gap-3 sm:flex-row">
          <Input
            id="query"
            name="query"
            type="text"
            autoComplete="off"
            placeholder="e.g. Senior backend engineer with Go and Kafka"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            disabled={loading}
            className="sm:flex-1"
          />
          <Button type="submit" size="lg" disabled={loading} className="sm:w-40">
            {loading ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                Searching…
              </>
            ) : (
              <>
                <Search className="h-4 w-4" aria-hidden="true" />
                Search
              </>
            )}
          </Button>
        </div>
      </form>

      <section aria-live="polite" aria-atomic="true">
        {status === "error" && (
          <Card className="border-red-500/40 bg-red-500/5">
            <div className="flex items-start gap-3 p-5">
              <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-red-400" aria-hidden="true" />
              <div>
                <p className="text-sm font-semibold text-red-200">
                  Couldn’t reach the match service.
                </p>
                <p className="mt-1 text-sm text-ink-soft">{error}</p>
                <p className="mt-2 text-xs text-muted">
                  Check that the search service is reachable from the web app.
                </p>
              </div>
            </div>
          </Card>
        )}

        {status === "done" && results.length === 0 && (
          <Card>
            <div className="p-6 text-center text-sm text-ink-soft">
              No candidates matched this query. Try rephrasing the role.
            </div>
          </Card>
        )}

        {results.length > 0 && (
          <ul className="flex flex-col gap-4">
            {results.map((r, i) => (
              <li key={r.candidate_id ?? i} className="animate-fade-in-up" style={{ animationDelay: `${i * 60}ms` }}>
                <ResultCard result={r} rank={i + 1} />
              </li>
            ))}
          </ul>
        )}

        {status === "idle" && (
          <p className="px-1 text-sm text-muted">
            Results will appear here.
          </p>
        )}
      </section>
    </main>
  );
}

function ResultCard({ result, rank }: { result: MatchResult; rank: number }) {
  const pct = Math.round(
    Math.max(0, Math.min(1, Number.isFinite(result.score) ? result.score : 0)) * 100
  );

  return (
    <Card>
      <CardHeader>
        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0">
            <div className="mb-1 flex items-center gap-2 text-xs font-medium text-muted">
              <span className="font-mono text-accent">#{rank}</span>
              {result.role_target ? (
                <span className="truncate">{result.role_target}</span>
              ) : null}
            </div>
            <CardTitle className="truncate">{result.name}</CardTitle>
          </div>
          <div className="shrink-0 text-right">
            <div className="font-mono text-2xl font-semibold tabular-nums text-ink">
              {formatScore(result.score)}
            </div>
            <div className="mt-1 h-1.5 w-24 overflow-hidden rounded-full bg-line">
              <div
                className="h-full rounded-full bg-accent"
                style={{ width: `${pct}%` }}
                aria-hidden="true"
              />
            </div>
          </div>
        </div>
      </CardHeader>
      <CardContent>
        <blockquote className="border-l-2 border-accent/60 pl-4 text-sm italic text-ink-soft">
          “{result.evidence_quote}”
        </blockquote>
      </CardContent>
    </Card>
  );
}
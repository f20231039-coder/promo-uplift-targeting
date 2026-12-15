// Proxies the browser's question to the Python agent API (FastAPI), so the page never talks to it directly.
// Agent API: NUDGE_API_URL if set; on Vercel the site's own /api/agent (Python function); locally uvicorn on :8000.
// 127.0.0.1, not localhost: Node may resolve localhost to ::1 while uvicorn listens on IPv4 only.
const SITE = process.env.VERCEL_PROJECT_PRODUCTION_URL;
const API_URL = process.env.NUDGE_API_URL ?? (SITE ? `https://${SITE}/api/agent` : "http://127.0.0.1:8000");
// On Vercel's free plan a function may run 60 s; locally the agent gets up to 2 minutes.
const HOSTED = Boolean(process.env.VERCEL);
export const maxDuration = 60;

export async function POST(request: Request) {
  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return Response.json({ detail: "Request body must be JSON." }, { status: 400 });
  }

  try {
    const upstream = await fetch(`${API_URL}/ask`, {
      method: "POST",
      headers: {
        "content-type": "application/json",
        // the visitor's address, so the hosted API can apply its per-visitor hourly limit
        "x-visitor-ip": request.headers.get("x-forwarded-for")?.split(",")[0].trim() ?? "local",
      },
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(HOSTED ? 55_000 : 120_000),
      cache: "no-store",
    });
    const data = await upstream.json().catch(() => ({ detail: "The agent API returned an invalid response." }));
    return Response.json(data, { status: upstream.status });
  } catch (err) {
    if (err instanceof DOMException && err.name === "TimeoutError") {
      const detail = HOSTED
        ? "The agent is taking too long. It may be waking up after a quiet spell; try again in a minute."
        : "The agent took longer than 2 minutes. Try a simpler question.";
      return Response.json({ detail }, { status: 504 });
    }
    return Response.json(
      {
        detail: HOSTED
          ? "The agent is starting up. Try again in a minute."
          : "Can't reach the agent API. Start it with: uv run uvicorn nudge.sql_agent.api:app --port 8000",
      },
      { status: 503 },
    );
  }
}

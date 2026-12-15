// Proxies the browser's question to the Python agent API (FastAPI), so the page never talks to it directly.
// 127.0.0.1, not localhost: Node may resolve localhost to ::1 while uvicorn listens on IPv4 only.
const API_URL = process.env.NUDGE_API_URL ?? "http://127.0.0.1:8000";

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
      signal: AbortSignal.timeout(120_000),
      cache: "no-store",
    });
    const data = await upstream.json().catch(() => ({ detail: "The agent API returned an invalid response." }));
    return Response.json(data, { status: upstream.status });
  } catch (err) {
    if (err instanceof DOMException && err.name === "TimeoutError") {
      return Response.json({ detail: "The agent took longer than 2 minutes. Try a simpler question." }, { status: 504 });
    }
    return Response.json(
      { detail: "Can't reach the agent API. Start it with: uv run uvicorn nudge.sql_agent.api:app --port 8000" },
      { status: 503 },
    );
  }
}

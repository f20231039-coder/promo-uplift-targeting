// Which language models the agent API has keys for, so the page only offers models that can answer.
// Agent API: NUDGE_API_URL if set; on Vercel the site's own /api/agent (Python function); locally uvicorn on :8000.
// 127.0.0.1, not localhost: Node may resolve localhost to ::1 while uvicorn listens on IPv4 only.
const SITE = process.env.VERCEL_PROJECT_PRODUCTION_URL;
const API_URL = process.env.NUDGE_API_URL ?? (SITE ? `https://${SITE}/api/agent` : "http://127.0.0.1:8000");

export async function GET() {
  try {
    const res = await fetch(`${API_URL}/health`, { signal: AbortSignal.timeout(5_000), cache: "no-store" });
    const data = await res.json();
    return Response.json({ providers: Array.isArray(data.providers) ? data.providers : [], public: data.public === true });
  } catch {
    // asleep or starting: on the hosted site the model is still chosen automatically
    return Response.json({ providers: [], public: Boolean(process.env.VERCEL) });
  }
}

// Which language models the agent API has keys for, so the page only offers models that can answer.
const API_URL = process.env.NUDGE_API_URL ?? "http://127.0.0.1:8000";

export async function GET() {
  try {
    const res = await fetch(`${API_URL}/health`, { signal: AbortSignal.timeout(5_000), cache: "no-store" });
    const data = await res.json();
    return Response.json({ providers: Array.isArray(data.providers) ? data.providers : [], public: data.public === true });
  } catch {
    return Response.json({ providers: [], public: false });
  }
}

# Web app: "Who Needs the Nudge?"

Next.js story page for the project, with the "Ask the data" Text-to-SQL agent built in.

```bash
npm install
npm run dev        # http://localhost:3000  (needs the agent API on :8000, see the main README)
npm run build      # production build
npm run demo       # records the captioned demo video and README screenshots (Playwright + Edge)
```

`NUDGE_API_URL` points the `/api/ask` proxy at the agent API (default `http://127.0.0.1:8000`).

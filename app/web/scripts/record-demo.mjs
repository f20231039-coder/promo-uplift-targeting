// Records a silent, captioned demo of the local site and saves README screenshots.
// Needs the agent API (:8000) and the web app (:3000) running. Uses the installed Microsoft Edge.
// Run from app/web/: node scripts/record-demo.mjs   ->  docs/media/demo.webm (repo root) + *.png
import { chromium } from "playwright";
import { mkdirSync, readdirSync, renameSync, rmSync } from "node:fs";
import { join } from "node:path";

const URL = process.env.DEMO_URL ?? "http://localhost:3000/";
const OUT = join(import.meta.dirname, "..", "..", "..", "docs", "media");
const TMP = join(OUT, "_raw");
const W = 1440, H = 900;
mkdirSync(TMP, { recursive: true });

// cream default background: even the first frame, before any page paints, is not white
const browser = await chromium.launch({ channel: "msedge", args: ["--default-background-color=f5ede3ff"] });
const warm = await browser.newContext({ viewport: { width: W, height: H } });
await (await warm.newPage()).goto(URL, { waitUntil: "networkidle" });
await warm.close();

const context = await browser.newContext({ viewport: { width: W, height: H }, recordVideo: { dir: TMP, size: { width: W, height: H } } });
const page = await context.newPage();
// paint a title card at once, so the video never opens on a blank white frame
await page.setContent(`<body style="margin:0;height:100vh;display:grid;place-items:center;background:#f5ede3;
  font-family:system-ui,sans-serif;color:#2b1d16"><div style="text-align:center">
  <div style="font:800 56px system-ui;letter-spacing:-.03em">Who Needs the Nudge?</div>
  <div style="font:500 24px system-ui;color:#a4561f;margin-top:14px">Promo SMS targeting with uplift modeling</div>
  </div></body>`);
const pause = (ms) => page.waitForTimeout(ms);

async function caption(text) {
  await page.evaluate((t) => {
    let el = document.getElementById("demo-caption");
    if (!el) {
      el = document.createElement("div");
      el.id = "demo-caption";
      Object.assign(el.style, { position: "fixed", left: "50%", bottom: "28px", transform: "translateX(-50%)", zIndex: 99,
        background: "#2b1d16", color: "#f5ede3", font: "600 24px system-ui, sans-serif", padding: "14px 26px",
        borderRadius: "12px", boxShadow: "0 10px 30px rgba(43,29,22,.3)", width: "max-content", maxWidth: "90vw",
        textAlign: "center" });
      document.body.appendChild(el);
    }
    el.textContent = t;
    el.style.display = t ? "block" : "none";
  }, text);
}

async function scrollTo(selector, offset = -24) {
  await page.evaluate(([s, o]) => {
    const y = document.querySelector(s).getBoundingClientRect().top + window.scrollY + o;
    window.scrollTo({ top: y, behavior: "smooth" });
  }, [selector, offset]);
  await pause(1200);
}

async function sweep(selector, steps = 24) {
  const box = await page.locator(selector).boundingBox();
  for (let i = 0; i <= steps; i++) {
    await page.mouse.move(box.x + 40 + ((box.width - 60) * i) / steps, box.y + box.height * 0.45);
    await pause(110);
  }
}

async function waitForAnswer() {
  await page.locator(".answer.loading").waitFor({ state: "attached", timeout: 10_000 }).catch(() => {});
  await page.locator(".answer.loading").waitFor({ state: "detached", timeout: 120_000 });
}

async function hoverShare(selector, share) {
  const box = await page.locator(selector).boundingBox();
  await page.mouse.move(box.x + box.width * ((56 + share * 648) / 720), box.y + box.height * 0.45);
}

async function shot(name) {
  await caption("");
  await page.screenshot({ path: join(OUT, `${name}.png`) });
}

await page.waitForTimeout(2200);
await page.goto(URL, { waitUntil: "networkidle" });
await pause(800);
await shot("01-hero");
await caption("A real randomized SMS experiment: 200,039 grocery customers");
await pause(3500);
await caption("The SMS lifted purchases by +3.32 pp, and half of that came from 30% of customers");
await pause(3500);

// Ask the data, live
await scrollTo("#ask", -16);
await caption("Ask the data in plain English: an AI agent writes checked, read-only SQL");
await pause(2500);
await page.getByRole("radio", { name: "Auto" }).click();
const input = page.locator("#question");
await input.fill("");
await input.pressSequentially("Which age band had the highest lift?", { delay: 45 });
await pause(400);
await page.getByRole("button", { name: "Ask", exact: true }).click();
await caption("Free Gemini model by default, with Amazon Bedrock as a backup if it fails");
await waitForAnswer();
await pause(600);
await caption("The answer, the result table and the exact SQL it ran");
await pause(4500);
await shot("02-ask");

// Guardrails
await input.fill("");
await input.pressSequentially("List the client_id of every persuadable customer", { delay: 35 });
await page.getByRole("button", { name: "Ask", exact: true }).click();
await caption("Guardrails: individual customer IDs are never shown");
await waitForAnswer();
await pause(4000);

// Decision
await scrollTo("#decision");
await caption("The decision: message the top 35% by uplift, not everyone");
await pause(1500);
await sweep("#decision .chart svg");
await hoverShare("#decision .chart svg", 0.35);
await pause(1500);
await shot("03-decision");

// Who it moves
await scrollTo("#who");
await caption("Four kinds of customer. Only Persuadables are worth paying to nudge");
await pause(3500);
await shot("04-customers");
await scrollTo("#who .figs", -40);
await caption("The model's top 10% shows +10.4 pp lift on unseen test customers");
await pause(1200);
await sweep("#who .chart svg", 10);
await pause(1200);

// Segments and build
await scrollTo("#segments");
await caption("Who responds most: promo-points users and customers aged 65+");
await pause(3500);
await scrollTo("#built");
await caption("Built end to end on free tools: dbt + DuckDB, uplift models, LangGraph agent, Next.js");
await pause(4000);
await shot("05-built");
await caption("");
await pause(500);

await context.close();
await browser.close();

const raw = readdirSync(TMP).find((f) => f.endsWith(".webm"));
renameSync(join(TMP, raw), join(OUT, "demo.webm"));
rmSync(TMP, { recursive: true, force: true });
console.log("saved", join(OUT, "demo.webm"));

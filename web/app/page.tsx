import { AskCard } from "./components/ask-card";
import { DecileChart, ProfitChart, SegmentChart } from "./components/charts";
import { quadrants } from "./data";

const BUILT = [
  { title: "Data pipeline", text: "45.8M purchase lines into tested dbt models in DuckDB.", icon: <><ellipse cx="12" cy="6" rx="7" ry="3" /><path d="M5 6v12c0 1.7 3.1 3 7 3s7-1.3 7-3V6" /></> },
  { title: "Experiment readout", text: "Randomization check, bootstrap intervals, CUPED, segment lifts.", icon: <path d="M10 3v6l-5 9a2 2 0 0 0 1.7 3h10.6a2 2 0 0 0 1.7-3l-5-9V3M9 3h6" /> },
  { title: "Uplift models", text: "Five learners and an ensemble, chosen on cross-validation, scored once on test.", icon: <path d="M3 20h18M6 16l4-5 3 3 5-7" /> },
  { title: "Guarded AI agent", text: "LangGraph Text-to-SQL with SQL guardrails and a 65-question test set.", icon: <path d="M12 3l8 4v5c0 4.5-3.4 8.3-8 9-4.6-.7-8-4.5-8-9V7z" /> },
];

export default function Home() {
  return (
    <div className="wrap">
      <header className="top">
        <span className="brand">Who Needs the Nudge?</span>
        <nav aria-label="Sections">
          <a href="#decision">Decision</a>
          <a href="#who">Who it moves</a>
          <a href="#segments">Segments</a>
          <a href="#built">How it&apos;s built</a>
        </nav>
        <a className="pillbtn" href="#ask">Ask the data</a>
      </header>

      <main>
        <section className="open">
          <div className="herogrid">
            <div>
              <span className="tag">Uplift modeling · real randomized experiment</span>
              <h1>A promo SMS lifted sales <span className="hl">+3.32&nbsp;pp</span>. Half of that came from 30% of customers.</h1>
              <p className="sub">200,039 grocery customers, half sent a promo SMS at random. I measured the effect, found who it moves, and turned it into a costed targeting decision.</p>
              <div className="herobtns">
                <a className="btn dark" href="#decision">See the decision</a>
                <a className="btn light" href="#built">How it&apos;s built</a>
              </div>
            </div>
            <div className="tiles">
              <div className="tile hot"><b>+3.32 pp</b><span>lift from the SMS</span><small>95% CI 2.90–3.75</small></div>
              <div className="tile"><b>33</b><span>extra buyers per 1,000 texts</span><small>63.7% vs 60.3% bought</small></div>
              <div className="tile"><b>+₽42.6k</b><span>profit, top 35% by uplift</span><small>per 100k customers · ₽ (original)</small></div>
              <div className="tile"><b>−₽213</b><span>if you text everyone</span><small>same assumptions</small></div>
            </div>
          </div>
          <AskCard />
        </section>

        <section className="sec" id="decision">
          <h2>Message the top 35%, not everyone.</h2>
          <p className="lead">Rank customers by how much the SMS changes their behaviour, then cut. Hover the curve for any share.</p>
          <div className="figs">
            <div className="card">
              <ProfitChart />
              <div className="key">
                <span><i style={{ background: "var(--accent)" }} />Uplift model</span>
                <span><i style={{ background: "var(--muted)" }} />&ldquo;Likely buyer&rdquo; list</span>
              </div>
            </div>
            <div className="nums">
              <div className="num"><b className="pos">+₽42.6k</b><span>top 35% by uplift</span></div>
              <div className="num"><b>−₽213</b><span>send to everyone</span></div>
              <div className="num"><b>−₽28.7k</b><span>likely-buyer list, same size</span></div>
              <p className="fine">Per 100k customers, ₽ (original), untouched test set. Margin 20% and SMS cost are assumptions.</p>
            </div>
          </div>
        </section>

        <section className="sec" id="who">
          <h2>Four kinds of customer. One worth paying for.</h2>
          <div className="strip" aria-hidden="true">
            {quadrants.map((q) => (
              <div key={q.key} className={q.key === "persuadable" ? "go" : ""} style={{ flex: `${q.share} 1 0` }}>
                <b>{q.share >= 10 ? `${Math.round(q.share)}%` : ""}</b>
              </div>
            ))}
          </div>
          <div className="typecards">
            {quadrants.map((q) => (
              <div key={q.key} className={`card ${q.key === "persuadable" ? "go" : ""}`}>
                <h3>{q.name}<span>{Math.round(q.share)}%</span></h3>
                <p>{q.note}</p>
                <div className="stat">
                  <span>{q.n.toLocaleString("en")} customers · +{q.lift} pp</span>
                  <b>{q.action}</b>
                </div>
              </div>
            ))}
          </div>
          <div className="figs" style={{ marginTop: 56 }}>
            <div className="card"><DecileChart /></div>
            <div className="nums">
              <div className="num"><b className="pos">+10.4 pp</b><span>lift in the top 10% the model picks</span></div>
              <div className="num"><b>1–4 pp</b><span>everyone else</span></div>
              <p className="fine">Bars: observed on unseen test customers. Ticks: model prediction.</p>
            </div>
          </div>
        </section>

        <section className="sec" id="segments">
          <h2>Who responds most.</h2>
          <p className="lead">Lift by customer segment with 95% intervals. The average is +3.3 pp; some groups respond almost twice as strongly.</p>
          <div className="twocol">
            <div className="card"><SegmentChart /></div>
            <div className="callout">
              <div>
                <b>+6.3 pp</b>
                <p style={{ marginTop: 10 }}>for customers who already use promo points: the strongest response of any group.</p>
              </div>
              <p>Older customers (65+) follow at +5.9 pp. The most frequent shoppers barely react (+1.3 pp); they buy anyway.</p>
            </div>
          </div>
        </section>

        <section className="sec" id="built">
          <h2>How it&apos;s built.</h2>
          <p className="lead">End to end, on free tools: from 45.8 million raw purchase lines to a decision and an AI tool you can question.</p>
          <div className="built">
            {BUILT.map((b, i) => (
              <div key={b.title} className="card">
                <div className="n">0{i + 1}</div>
                <h3>
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">{b.icon}</svg>
                  {b.title}
                </h3>
                <p>{b.text}</p>
              </div>
            ))}
          </div>
        </section>
      </main>

      <footer className="close">
        <div className="line">
          <span><b>Who Needs the Nudge?</b> · dbt · DuckDB · Python · LightGBM · CausalML · LangGraph · FastAPI · Next.js</span>
          <span>Data: X5 RetailHero (public). No customer IDs shown.</span>
        </div>
      </footer>
    </div>
  );
}

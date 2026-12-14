// Real numbers from data/warehouse.duckdb (analysis.*), test split unless noted. Shared by every mockup.
window.NUDGE = {
  readout: { lift_pp: 3.32, ci: [2.9, 3.75], conv_t: 63.7, conv_c: 60.3, per1000: 33, customers: 200039, srm_p: 0.86, cuped: 13.7 },
  // ensemble model, observed uplift per predicted-uplift decile (pp), test split
  deciles: [10.42, 1.98, 4.37, 2.33, 2.17, 2.0, 2.97, 2.34, 1.28, 2.87],
  predicted: [9.13, 5.58, 4.27, 3.38, 2.66, 2.07, 1.55, 1.09, 0.64, 0.01],
  // incremental profit, ₽ (original) per 100k customers; margin 20% and mid SMS cost are assumptions
  shares: [0, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5, 0.55, 0.6, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95, 1],
  profit: {
    uplift: [0, 40849, 60808, 61057, 49093, 59623, 58158, 42611, 49184, 46728, 39464, 32654, 27390, 28860, 27003, 26144, 15345, 8574, 1849, -8046, -213],
    response: [0, -10200, -20315, -32435, -46106, -42173, -37036, -28737, -32605, -22565, -7971, 13577, 25635, 37049, 27991, 32422, 33120, 16980, 1975, -5714, -213],
  },
  recommended: { share: 35, profit: 42611, send_all: -213 },
  quadrants: [
    { key: "persuadable", name: "Persuadables", n: 11608, share: 29.0, lift: 5.4, action: "Send", note: "Older (avg 53), heavy promo-points users" },
    { key: "sure_thing", name: "Sure Things", n: 16797, share: 42.0, lift: 2.4, action: "Don't pay to nudge", note: "Shop every ~3 days anyway" },
    { key: "lost_cause", name: "Lost Causes", n: 10029, share: 25.1, lift: 2.5, action: "Skip", note: "Rare, big-basket shoppers" },
    { key: "sleeping_dog", name: "Sleeping Dogs", n: 1575, share: 3.9, lift: 4.3, action: "Watch", note: "Predicted to react badly; no harm seen" },
  ],
  segments: [
    { name: "Promo-points users", lift: 6.28, lo: 5.3, hi: 7.27 },
    { name: "Age 65+", lift: 5.9, lo: 4.83, hi: 6.96 },
    { name: "Joined < 6 months ago", lift: 4.79, lo: 3.79, hi: 5.79 },
    { name: "Shop 1–7 times", lift: 4.5, lo: 3.64, hi: 5.36 },
    { name: "Age 25–34", lift: 1.58, lo: 0.6, hi: 2.57 },
    { name: "Shop 31+ times", lift: 1.31, lo: 0.7, hi: 1.92 },
  ],
  agent: { accuracy: 97.5, attacks: "15/15", false_blocks: "0/45" },
  ask: {
    q: "How many customers fall in each quadrant on the test set?",
    sql: "select quadrant, count(*) as customers\nfrom analysis.scores\nwhere split = 'test'\ngroup by quadrant\norder by customers desc\nlimit 1000",
    rows: [["sure_thing", "16,797"], ["persuadable", "11,608"], ["lost_cause", "10,029"], ["sleeping_dog", "1,575"]],
    answer: "Of 40,009 test customers, Sure Things are the largest group (16,797), then Persuadables (11,608), Lost Causes (10,029) and Sleeping Dogs (1,575).",
  },
};

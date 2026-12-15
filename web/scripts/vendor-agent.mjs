// Copies the agent code from the repo (src/nudge, dbt column docs) into _agent/ for the Vercel Python function.
// Runs in Vercel's install step (vercel.json); _agent/ is git-ignored.
import { cpSync, existsSync, mkdirSync, rmSync } from "node:fs";
import { dirname, join } from "node:path";

const web = join(import.meta.dirname, "..");
const repo = join(web, "..");
const out = join(web, "_agent");
const nudge = join(repo, "src", "nudge");
if (!existsSync(nudge)) {
  console.error(`vendor-agent: ${nudge} not found. In Vercel, keep "Include files outside the root directory" on.`);
  process.exit(1);
}
rmSync(out, { recursive: true, force: true });
const copy = (from, to, opts = {}) => {
  mkdirSync(dirname(to), { recursive: true });
  cpSync(from, to, { recursive: true, ...opts });
};
for (const f of ["__init__.py", "config.py", "config.yaml"]) copy(join(nudge, f), join(out, "src", "nudge", f));
copy(join(nudge, "sql_agent"), join(out, "src", "nudge", "sql_agent"), {
  filter: (p) => !/(__pycache__|[\\/]eval$)/.test(p),
});
const marts = join("nudge_dbt", "models", "marts", "_marts.yml");
copy(join(repo, marts), join(out, marts));
console.log("vendor-agent: copied agent code into _agent/");

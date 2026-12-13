"""Draw the dbt model lineage (sources -> staging -> intermediate -> marts) from target/manifest.json."""
import json
from pathlib import Path

import matplotlib.pyplot as plt

m = json.loads(Path("nudge_dbt/target/manifest.json").read_text(encoding="utf-8"))
nodes = {k: v for k, v in {**m["nodes"], **m["sources"]}.items() if v["resource_type"] in ("model", "source")}
layer = {"source": 0, "staging": 1, "intermediate": 2, "marts": 3}
color = ["#9e9e9e", "#b9dede", "#6cc2c2", "#1b9e9e"]

def lay(v):
    return 0 if v["resource_type"] == "source" else layer[v["fqn"][1]]

cols: dict[int, list[str]] = {}
for k, v in sorted(nodes.items(), key=lambda kv: kv[1]["name"]):
    cols.setdefault(lay(v), []).append(k)
pos = {k: (c * 3.2, -i * 1.1 + (len(ks) - 1) * 0.55) for c, ks in cols.items() for i, k in enumerate(ks)}
fig, ax = plt.subplots(figsize=(13, 5.5))
for k, v in nodes.items():
    for parent in v.get("depends_on", {}).get("nodes", []):
        if parent in pos:
            (x0, y0), (x1, y1) = pos[parent], pos[k]
            if abs(x0 - x1) < 1e-9:  # same layer: go vertically between the two boxes
                d = 0.28 if y0 > y1 else -0.28
                start, end, style = (x0, y0 - d), (x1, y1 + d), "arc3,rad=0.5"
            else:
                start, end, style = (x0 + 1.15, y0), (x1 - 1.15, y1), "arc3,rad=0.08"
            ax.annotate("", end, start, zorder=1,
                        arrowprops=dict(arrowstyle="->", color="#999", lw=0.8, connectionstyle=style))
for k, (x, y) in pos.items():
    v = nodes[k]
    name = f"raw.{v['name']}" if v["resource_type"] == "source" else v["name"]
    ax.text(x, y, name, ha="center", va="center", fontsize=9, zorder=3,
            bbox=dict(boxstyle="round,pad=0.35", fc=color[lay(v)], ec="none"))
for c, title in enumerate(["sources (raw CSVs)", "staging", "intermediate", "marts"]):
    ax.text(c * 3.2, max(y for _, y in pos.values()) + 1.0, title, ha="center", fontsize=11, weight="bold")
ys = [y for _, y in pos.values()]
ax.set_xlim(-1.7, 3 * 3.2 + 1.7)
ax.set_ylim(min(ys) - 0.8, max(ys) + 1.5)
ax.axis("off")
ax.set_title("dbt lineage: 45.8M purchase lines → one feature row per customer", fontsize=12)
plt.savefig("docs/lineage.png", dpi=130)
print("docs/lineage.png")

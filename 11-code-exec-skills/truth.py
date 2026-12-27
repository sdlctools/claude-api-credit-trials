"""Ground truth for the analyze job, computed locally from data/api-runs.csv."""
import csv, json, statistics, pathlib
rows = list(csv.DictReader(open(pathlib.Path(__file__).parent / "data/api-runs.csv")))
for r in rows:
    for k in ("cost_usd", "latency_s", "output_tokens"):
        r[k] = float(r[k])
cm = {}
for r in rows:
    cm[r["model"]] = cm.get(r["model"], 0) + r["cost_usd"]
t9 = [r for r in rows if r["trial"] == "09-model-ladder"]
rv = {}
for r in t9:
    if r["task"] == "review-real":
        rv.setdefault(r["config"], []).append((float(r["score"]), r["cost_usd"]))
best = sorted(rv.items(), key=lambda kv: (-statistics.mean(s for s, _ in kv[1]), statistics.mean(c for _, c in kv[1])))[0]
corr = statistics.correlation([r["output_tokens"] for r in t9], [r["latency_s"] for r in t9])
tot = sum(r["cost_usd"] for r in rows)
web = sum(r["cost_usd"] for r in rows if r["trial"] == "10-web-research")
pp = {}
for r in t9:
    if r["score"] != "":
        c, s = pp.get(r["config"], (0, 0))
        pp[r["config"]] = (c + r["cost_usd"], s + float(r["score"]))
cheap = min(pp, key=lambda k: pp[k][0] / pp[k][1])
print(json.dumps({"cost_by_model": {k: round(v, 4) for k, v in cm.items()}, "best_review_config": best[0],
                  "best_review_mean_cost": round(statistics.mean(c for _, c in best[1]), 4),
                  "corr_output_latency": round(corr, 3), "web_share": round(web / tot, 4), "cheapest_per_point": cheap}))

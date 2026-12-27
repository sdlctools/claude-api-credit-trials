"""Check a generated workbook: sheets, formulas, cached values against values computed from data/api-runs.csv."""
import csv, sys, statistics, pathlib
from openpyxl import load_workbook

rows = [r for r in csv.DictReader(open(pathlib.Path(__file__).parent / "data/api-runs.csv")) if r["trial"] == "09-model-ladder"]
truth = {}
for c in sorted({r["config"] for r in rows}):
    rs = [r for r in rows if r["config"] == c]
    truth[c] = {"runs": len(rs), "total": sum(float(r["cost_usd"]) for r in rs),
                "mean_cost": statistics.mean(float(r["cost_usd"]) for r in rs),
                "mean_score": statistics.mean(float(r["score"]) for r in rs),
                "mean_latency": statistics.mean(float(r["latency_s"]) for r in rs)}

for path in sys.argv[1:]:
    print("==", path)
    wf, wv = load_workbook(path), load_workbook(path, data_only=True)
    print("sheets:", wf.sheetnames)
    for ws in wf.worksheets:
        f = sum(1 for row in ws.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith("="))
        print(f"  {ws.title}: {ws.max_row} rows x {ws.max_column} cols, {f} formulas, {len(ws._charts)} charts, "
              f"{len(ws.tables)} tables, freeze {ws.freeze_panes}")
    bc = [n for n in wv.sheetnames if n.lower().startswith("by config")][0]
    ws = wv[bc]
    hdr, ok, bad, err = None, 0, [], 0
    for row in ws.iter_rows(values_only=True):
        if row and any(isinstance(v, str) and v.lower().startswith("config") for v in row if v):
            hdr = [str(v).lower() if v else "" for v in row]; continue
        if hdr and row and row[0] in truth:
            t = truth[row[0]]
            for key, want in (("runs", t["runs"]), ("total", t["total"]), ("mean cost", t["mean_cost"]),
                              ("mean score", t["mean_score"]), ("latency", t["mean_latency"])):
                col = next((i for i, h in enumerate(hdr) if key in h), None)
                v = row[col] if col is not None else None
                if v is None or isinstance(v, str):
                    err += 1; continue
                (ok := ok + 1) if abs(v - want) <= 1e-6 + 1e-6 * abs(want) else bad.append((row[0], key, v, round(want, 6)))
    print(f"  By config cached values: {ok} match, {len(bad)} differ, {err} missing/text", bad[:5])

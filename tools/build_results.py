"""
build_results.py  -  packs the SUMO Monte Carlo results for the website

    results/mc_results.json  (copied from output/mc/ after `python monte_carlo.py`)
        -> assets/mc_results.js   (window.MC_RESULTS = {...}, only the metrics the page shows)

Run after every new Monte Carlo batch:
    copy output\\mc\\mc_results.json, mc_summary.csv, mc_runs.csv  ->  results\\
    python tools/build_results.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, "results", "mc_results.json")
DST = os.path.join(ROOT, "assets", "mc_results.js")

# metrics shown on the page: key -> (label, unit, decimals)
METRICS = {
    "all_mean_total_delay_s": ("Μέση συνολική καθυστέρηση ανά όχημα", "s", 0),
    "all_total_delay_h": ("Συνολικές ώρες καθυστέρησης (όλα τα οχήματα)", "h", 1),
    "amb_response_time_s": ("Χρόνος απόκρισης ασθενοφόρου", "s", 0),
    "car_mean_total_delay_s": ("Καθυστέρηση ανά αυτοκίνητο", "s", 0),
    "bus_mean_total_delay_s": ("Καθυστέρηση ανά λεωφορείο", "s", 0),
    "truck_mean_total_delay_s": ("Καθυστέρηση ανά φορτηγό", "s", 0),
    "all_CO2_kg": ("Εκπομπές CO₂", "kg", 0),
    "all_fuel_kg": ("Κατανάλωση καυσίμου", "kg", 0),
    "all_mean_time_loss_s": ("Χαμένος χρόνος μέσα στο δίκτυο (timeLoss)", "s", 0),
    "all_mean_depart_delay_s": ("Αναμονή για είσοδο στο δίκτυο (departDelay)", "s", 1),
    "teleports": ("Teleports (κολλημένα οχήματα > 300 s)", "", 1),
    "all_vehicles": ("Οχήματα που μετρήθηκαν", "", 0),
}
EXTRA = ["crash_edge", "crash_start_s", "crash_duration_s", "amb_entry_edge"]


def main():
    with open(SRC, encoding="utf-8") as f:
        d = json.load(f)
    runs = []
    for r in d["runs"]:
        row = {"sc": r["scenario"], "run": r["run"]}
        for k in METRICS:
            v = r.get(k)
            row[k] = None if v in (None, "") else round(float(v), 3)
        for k in EXTRA:
            if r.get(k) not in (None, ""):
                row[k] = r[k]
        runs.append(row)
    summary = {}
    for s in d["summary"]:
        if s["metric"] in METRICS:
            summary.setdefault(s["scenario"], {})[s["metric"]] = {
                k: s[k] for k in ("runs", "mean", "std", "ci95_low", "ci95_high", "min", "max")}
    out = dict(generated=d.get("generated"), settings=d.get("settings"), scenarios=d.get("scenarios"),
               metrics={k: dict(label=v[0], unit=v[1], dec=v[2]) for k, v in METRICS.items()},
               summary=summary, runs=runs)
    with open(DST, "w", encoding="utf-8") as f:
        f.write("window.MC_RESULTS=" + json.dumps(out, ensure_ascii=False, separators=(",", ":")) + ";\n")
    print(f"wrote {DST}  ({len(runs)} runs, {os.path.getsize(DST) // 1024} KB)")


if __name__ == "__main__":
    main()

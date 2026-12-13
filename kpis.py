"""
kpis.py  -  socio-economic KPIs from the SUMO Monte Carlo output (no new SUMO run needed)
==========================================================================================

Reads output/mc/<SCENARIO>/tripinfo_<run>.xml (one line per vehicle, written by monte_carlo.py)
and computes, for every run and every scenario, the physical KPIs that a socio-economic
evaluation needs. Money is NOT computed here unless you give a cost file (see --costs):
the unit values are the partners' choice (Pavel's KPI proposal / EU Handbook of external costs).

Which vehicles are counted: those that WANTED to depart in the scenario hour (3600-7200 s),
i.e. scheduled departure = depart - departDelay, exactly as monte_carlo.py does.

KPI groups (per vehicle group car / bus / truck / ambulance / all, plus the main corridor)
    Mobility      vehicles, completed trips, vehicle-km (VKT), vehicle-hours (VHT), mean speed
    Delay         total delay = waiting to enter (departDelay) + time lost inside (timeLoss),
                  vehicle-hours of delay, mean delay per vehicle, stops per vehicle
    People        person-hours of delay = vehicle delay x occupancy (OCCUPANCY below, assumption)
    Reliability   main-corridor travel time: mean, median, 95th percentile, buffer index,
                  planning time index (p95 / free-flow travel time)
    Emissions     CO2, NOx, PMx, CO, HC and fuel (HBEFA via SUMO's emissions device)
    Emergency     ambulance response time (from mc_runs.csv)
    Comparison    every KPI minus the same run of its baseline (S0A for S0A_*, S0B for S0B_*);
                  because run i uses the same seed in both, the paired difference has a tight CI

Usage
    python kpis.py                       # all scenarios found in output/mc
    python kpis.py --costs costs.json    # also monetise (fill costs_template.json first)

Output (output/mc/)
    kpi_runs.csv       one row per run, every KPI
    kpi_summary.csv    per scenario and KPI: mean, std, 95 % CI, and paired difference vs baseline
"""
import argparse
import csv
import json
import math
import os
import statistics
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
MC = os.path.join(HERE, "output", "mc")
WARMUP_END, SCEN_END = 3600.0, 7200.0
SCENARIOS = ["S0A", "S0A_CRASH", "S0A_WORKS", "S0B", "S0B_CRASH", "S0B_WORKS"]
BASE = {s: s.split("_")[0] for s in SCENARIOS}

GROUP = {"normal_car": "car", "smart_car": "car", "bus_type": "bus",
         "freight_truck": "truck", "ambulance_type": "ambulance"}
GROUPS = ["car", "bus", "truck", "ambulance", "all"]
MAIN_PREFIX = ("main_stubborn", "main_smart", "trucks_main")      # vehicles on the main corridor

# persons per vehicle - ASSUMPTIONS, replace with the values agreed with the partners
OCCUPANCY = {"car": 1.3, "bus": 20.0, "truck": 1.0, "ambulance": 2.0}


def _pct(vals, p):
    if not vals:
        return None
    v = sorted(vals)
    k = (len(v) - 1) * p / 100.0
    f, c = math.floor(k), math.ceil(k)
    return v[f] if f == c else v[f] + (v[c] - v[f]) * (k - f)


def run_kpis(path):
    acc = {g: dict(n=0, done=0, vkt=0.0, vht=0.0, delay=0.0, tl=0.0, dd=0.0, stops=0, reroutes=0,
                   co2=0.0, nox=0.0, pmx=0.0, co=0.0, hc=0.0, fuel=0.0) for g in GROUPS}
    main_tt, main_ff = [], []
    for _, el in ET.iterparse(path, events=("end",)):
        if el.tag != "tripinfo":
            continue
        dd = float(el.get("departDelay", 0))
        sched = float(el.get("depart", 0)) - dd
        if not (WARMUP_END <= sched < SCEN_END):
            el.clear()
            continue
        dur, tl = float(el.get("duration", 0)), float(el.get("timeLoss", 0))
        g = GROUP.get(el.get("vType"), "car")
        em = el.find("emissions")
        for key in (g, "all"):
            a = acc[key]
            a["n"] += 1
            a["done"] += 1 if float(el.get("arrival", -1)) >= 0 else 0
            a["vkt"] += float(el.get("routeLength", 0)) / 1000.0
            a["vht"] += (dur + dd) / 3600.0
            a["delay"] += (tl + dd) / 3600.0
            a["tl"] += tl / 3600.0
            a["dd"] += dd / 3600.0
            a["stops"] += int(el.get("waitingCount", 0))
            a["reroutes"] += int(el.get("rerouteNo", 0))
            if em is not None:
                a["co2"] += float(em.get("CO2_abs", 0)) / 1e6      # mg -> kg
                a["nox"] += float(em.get("NOx_abs", 0)) / 1e6
                a["pmx"] += float(em.get("PMx_abs", 0)) / 1e3      # mg -> g
                a["co"] += float(em.get("CO_abs", 0)) / 1e6
                a["hc"] += float(em.get("HC_abs", 0)) / 1e3
                a["fuel"] += float(em.get("fuel_abs", 0)) / 1e6    # mg -> kg
        if el.get("id", "").startswith(MAIN_PREFIX) and float(el.get("arrival", -1)) >= 0:
            main_tt.append(dur + dd)
            main_ff.append(max(1.0, dur - tl))
        el.clear()

    k = {}
    for g in GROUPS:
        a = acc[g]
        n = a["n"] or 1
        occ = OCCUPANCY.get(g)
        k.update({
            f"{g}_vehicles": a["n"], f"{g}_completed": a["done"],
            f"{g}_vkt_km": a["vkt"], f"{g}_vht_h": a["vht"],
            f"{g}_mean_speed_kmh": a["vkt"] / a["vht"] if a["vht"] else None,
            f"{g}_delay_vh": a["delay"], f"{g}_mean_delay_s": a["delay"] * 3600 / n,
            f"{g}_timeloss_vh": a["tl"], f"{g}_entry_wait_vh": a["dd"],
            f"{g}_stops_per_veh": a["stops"] / n,
            f"{g}_CO2_kg": a["co2"], f"{g}_NOx_kg": a["nox"], f"{g}_PMx_g": a["pmx"],
            f"{g}_CO_kg": a["co"], f"{g}_HC_g": a["hc"], f"{g}_fuel_kg": a["fuel"],
        })
        if occ is not None:
            k[f"{g}_person_delay_h"] = a["delay"] * occ
    k["all_person_delay_h"] = sum(k.get(f"{g}_person_delay_h", 0) for g in ("car", "bus", "truck", "ambulance"))
    k["smart_reroutes"] = acc["car"]["reroutes"]
    if main_tt:
        mean = sum(main_tt) / len(main_tt)
        p95 = _pct(main_tt, 95)
        k.update({"main_trips": len(main_tt), "main_tt_mean_s": mean, "main_tt_p50_s": _pct(main_tt, 50),
                  "main_tt_p95_s": p95, "main_buffer_index": (p95 - mean) / mean,
                  "main_planning_time_index": p95 / statistics.median(main_ff)})
    return k


def read_runs_csv():
    """ambulance, teleports and crash info written by monte_carlo.py"""
    p = os.path.join(MC, "mc_runs.csv")
    out = {}
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                out[(r["scenario"], int(r["run"]))] = r
    return out


def ci(vals):
    vals = [v for v in vals if v is not None]
    n = len(vals)
    if not n:
        return None
    m = sum(vals) / n
    sd = statistics.stdev(vals) if n > 1 else 0.0
    h = 1.96 * sd / math.sqrt(n) if n > 1 else 0.0
    return dict(n=n, mean=m, std=sd, lo=m - h, hi=m + h)


def monetise(row, costs):
    """costs.json: unit values in EUR. Any key left null is skipped."""
    c = {k: v for k, v in costs.items() if isinstance(v, (int, float))}
    parts = {
        "cost_time_car": row.get("car_person_delay_h", 0) * c.get("vot_car_person_eur_h", 0),
        "cost_time_bus": row.get("bus_person_delay_h", 0) * c.get("vot_bus_person_eur_h", 0),
        "cost_time_freight": row.get("truck_delay_vh", 0) * c.get("vot_freight_eur_vh", 0),
        "cost_CO2": row.get("all_CO2_kg", 0) / 1000 * c.get("co2_eur_t", 0),
        "cost_NOx": row.get("all_NOx_kg", 0) * c.get("nox_eur_kg", 0),
        "cost_PM": row.get("all_PMx_g", 0) / 1000 * c.get("pm_eur_kg", 0),
        "cost_fuel": row.get("all_fuel_kg", 0) * c.get("fuel_eur_kg", 0),
    }
    parts["cost_total"] = sum(parts.values())
    return parts


def main():
    global MC
    ap = argparse.ArgumentParser(description="KPIs from the SUMO Monte Carlo tripinfo files")
    ap.add_argument("--mc", default=MC, help="folder with the Monte Carlo output (default output/mc)")
    ap.add_argument("--costs", help="JSON with unit costs (see costs_template.json)")
    args = ap.parse_args()
    MC = args.mc
    costs = json.load(open(args.costs, encoding="utf-8")) if args.costs else None
    extra = read_runs_csv()

    rows = []
    for sc in SCENARIOS:
        d = os.path.join(MC, sc)
        if not os.path.isdir(d):
            continue
        runs = sorted(int(f[9:-4]) for f in os.listdir(d) if f.startswith("tripinfo_") and f.endswith(".xml"))
        for r in runs:
            row = dict(scenario=sc, run=r)
            row.update(run_kpis(os.path.join(d, f"tripinfo_{r}.xml")))
            e = extra.get((sc, r), {})
            for src, dst in (("amb_response_time_s", "ambulance_response_s"), ("teleports", "teleports"),
                             ("crash_edge", "crash_edge"), ("crash_duration_s", "crash_duration_s")):
                row[dst] = e.get(src) if e.get(src) not in ("", None) else None
            if costs:
                row.update(monetise(row, costs))
            rows.append(row)
            print(f"{sc} run {r}: mean delay {row['all_mean_delay_s']:.0f} s, CO2 {row['all_CO2_kg']:.0f} kg")
    if not rows:
        print("no tripinfo files found in", MC)
        return

    cols = list(dict.fromkeys(k for r in rows for k in r))
    with open(os.path.join(MC, "kpi_runs.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)

    num = [c for c in cols if c not in ("scenario", "run", "crash_edge")]
    by = {(r["scenario"], r["run"]): r for r in rows}
    out = []
    for sc in SCENARIOS:
        rs = [r for r in rows if r["scenario"] == sc]
        if not rs:
            continue
        for k in num:
            vals = [float(r[k]) for r in rs if r.get(k) not in (None, "")]
            s = ci(vals)
            if not s:
                continue
            line = dict(scenario=sc, kpi=k, runs=s["n"], mean=s["mean"], std=s["std"], ci95_low=s["lo"], ci95_high=s["hi"])
            b = BASE[sc]
            if b != sc:
                diffs = []
                for r in rs:
                    br = by.get((b, r["run"]))
                    if br and r.get(k) not in (None, "") and br.get(k) not in (None, ""):
                        diffs.append(float(r[k]) - float(br[k]))
                dsum = ci(diffs)
                bm = ci([float(by[(b, r['run'])][k]) for r in rs if (b, r["run"]) in by and by[(b, r["run"])].get(k) not in (None, "")])
                if dsum:
                    line.update(diff_vs_base=dsum["mean"], diff_ci95_low=dsum["lo"], diff_ci95_high=dsum["hi"],
                                diff_pct=(dsum["mean"] / bm["mean"] * 100) if bm and bm["mean"] else None)
            out.append(line)
    fields = ["scenario", "kpi", "runs", "mean", "std", "ci95_low", "ci95_high", "diff_vs_base", "diff_ci95_low", "diff_ci95_high", "diff_pct"]
    with open(os.path.join(MC, "kpi_summary.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for line in out:
            w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in line.items()})
    print(f"\n{len(rows)} runs -> {os.path.join(MC, 'kpi_runs.csv')}\nsummary -> {os.path.join(MC, 'kpi_summary.csv')}")


if __name__ == "__main__":
    main()

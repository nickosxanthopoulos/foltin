"""
kpis.py  -  KPIs and the socio-economic KPI framework (KPI 1-8) from the SUMO Monte Carlo output
==================================================================================================

Reads output/mc/<SCENARIO>/tripinfo_<run>.xml and run_<run>.json (written by monte_carlo.py).
No new SUMO run is needed.

Which vehicles are counted: those that WANTED to depart in the scenario hour (3600-7200 s), i.e. scheduled
departure = depart - departDelay, exactly as monte_carlo.py does. Travel time of a trip: t_i = duration +
departDelay (it includes the wait to enter the network).

1) Physical KPIs per run (kpi_runs.csv, kpi_summary.csv)
   vehicles, vehicle-km, vehicle-hours, speed, delay (timeLoss + departDelay), stops, main-corridor travel-time
   reliability, CO2 / NOx / PMx / CO / HC / fuel, ambulance response, queue (KPI 3), per car / bus / truck / all.

2) The framework of the partners ("Socio-Economic KPI Framework", IFE BUT)
   (framework_runs.csv, framework_summary.csv, assessment_matrix.csv, assessment_matrix.md)
   Every comparison is a scenario against its reference with the SAME run number (same seed -> same vehicles,
   same scheduled departures), so the trips are matched one to one by vehicle id:
       S1 crash           S0A_CRASH vs S0A       S0B_CRASH vs S0B
       S2 roadworks       S0A_WORKS vs S0A       S0B_WORKS vs S0B
       S3 demand +30 %    S0B vs S0A   -> different vehicles, cannot be matched: delay-based, flagged "unmatched"
       S2 + M1, S2 + M2   S0B_WORKS_M1 / S0B_WORKS_M2 vs S0B, disruption cost C_D = S0B_WORKS vs S0B (same run)
   KPI 1  dD    = sum(t_i,s - t_i,0) / 3600 over the matched trips      [veh.h]   P = cars, F = trucks
   KPI 2  dT%   = (mean t_s - mean t_0) / mean t_0 * 100                 [%]
   KPI 3  queue on the main corridor incl. spill-back beyond the network edge: mean / P95 / max  [veh, m]
   KPI 4  C_P   = dD_P * O_P * VOT_P                                      [EUR]
   KPI 5  C_F   = dD_F * VOT_F                                            [EUR]
   KPI 6  C_CO2 = (E_s - E_0) / 1000 * p_CO2  (E in kg, may be negative)  [EUR]
          C_total = C_P + C_F + C_CO2  (selected impacts; bus passengers only as a separate line)
   KPI 7  R     = (C_D - C_M) / C_D * 100, only when C_D > 0              [%]
   KPI 8  C_residual = C_M ; avoided cost = C_D - C_M                     [EUR]
   Unit values: costs_greece.json - low / central / high cases, EUR 2016, every value with its source.
   Uncertainty: 95 % confidence interval over the Monte Carlo runs (Student t) AND the low / high unit values.
   Interactive Excel: ilioupoli_results.xlsx (excel_results.py) - costs are formulas of the unit values.
   Traceability: every row carries scenario, reference, run, seed, the param_hash of both runs, whether both were
   made with the same settings, and the cost file with its SHA-1.

Usage
    python kpis.py                              # everything found in output/mc, unit values costs_greece.json
    python kpis.py --mc D:/old_batch            # another Monte Carlo folder
    python kpis.py --costs my_costs.json        # other unit values (same structure as costs_greece.json)
"""
import argparse
import csv
import hashlib
import json
import math
import os
import random
import statistics
import time
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
MC = os.path.join(HERE, "output", "mc")
COSTS = os.path.join(HERE, "costs_greece.json")
WARMUP_END, SCEN_END = 3600.0, 7200.0
SCENARIOS = ["S0A", "S0A_CRASH", "S0A_WORKS", "S0B", "S0B_CRASH", "S0B_WORKS", "S0B_WORKS_M1", "S0B_WORKS_M2"]
BASE = {s: s.split("_")[0] for s in SCENARIOS}          # reference of the physical-KPI differences

GROUP = {"normal_car": "car", "smart_car": "car", "bus_type": "bus",
         "freight_truck": "truck", "ambulance_type": "ambulance"}
GROUPS = ["car", "bus", "truck", "ambulance", "all"]
MAIN_PREFIX = ("main_stubborn", "main_smart", "trucks_main")      # vehicles on the main corridor
OCCUPANCY = {"car": 1.2, "bus": 20.0, "truck": 1.0, "ambulance": 2.0}  # replaced by the central case of --costs

# ---------------------------------------------------------------- framework set-up
COMPARISONS = [
    dict(scenario="S0A_CRASH", ref="S0A", fw="S1", label="crash", demand="normal 70 %"),
    dict(scenario="S0A_WORKS", ref="S0A", fw="S2", label="roadworks", demand="normal 70 %"),
    dict(scenario="S0B", ref="S0A", fw="S3", label="demand +30 %", demand="70 % -> 91 %", matched=False),
    dict(scenario="S0B_CRASH", ref="S0B", fw="S1", label="crash", demand="peak 91 %"),
    dict(scenario="S0B_WORKS", ref="S0B", fw="S2", label="roadworks", demand="peak 91 %"),
    dict(scenario="S0B_WORKS_M1", ref="S0B", fw="S2+M1", label="roadworks + M1 signal retiming",
         demand="peak 91 %", disruption="S0B_WORKS"),
    dict(scenario="S0B_WORKS_M2", ref="S0B", fw="S2+M2", label="roadworks + M2 diversion",
         demand="peak 91 %", disruption="S0B_WORKS"),
]
MATRICES = [
    ("peak", "Peak demand (91 %) - reference S0 = S0B", "S0B",
     ["S0B", "S0B_CRASH", "S0B_WORKS", "S0B_WORKS_M1", "S0B_WORKS_M2"]),
    ("normal", "Normal demand (70 %) - reference S0 = S0A", "S0A", ["S0A", "S0A_CRASH", "S0A_WORKS", "S0B"]),
]
CLASSES = {"P": ("car",), "F": ("truck",), "bus": ("bus",), "all": ("car", "truck", "bus")}   # no ambulance
CASES = ("low", "central", "high")
DATA_SOURCE = "SUMO simulation (no field / real-time observations)"
POPULATION = ("all trips of cars, trucks and buses that wanted to depart in the scenario hour (3600-7200 s, scheduled "
              "departure = depart - departDelay); the ambulance is reported separately")
HORIZON = ("each of these trips from its scheduled departure until it arrives (the simulation runs until the network "
           "is empty, at most 10800 s), so delay that spills over after the scenario hour is counted")
T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228,
       11: 2.201, 12: 2.179, 13: 2.160, 14: 2.145, 15: 2.131, 16: 2.120, 17: 2.110, 18: 2.101, 19: 2.093,
       20: 2.086, 21: 2.080, 22: 2.074, 23: 2.069, 24: 2.064, 25: 2.060, 26: 2.056, 27: 2.052, 28: 2.048,
       29: 2.045, 30: 2.042}


def _t95(df):
    if df in T95:
        return T95[df]
    return 2.021 if df <= 40 else 2.000 if df <= 60 else 1.980 if df <= 120 else 1.960


def _pct(vals, p):
    if not vals:
        return None
    v = sorted(vals)
    k = (len(v) - 1) * p / 100.0
    f, c = math.floor(k), math.ceil(k)
    return v[f] if f == c else v[f] + (v[c] - v[f]) * (k - f)


def ci(vals):
    """mean and 95 % confidence interval (Student t) of the per-run values"""
    vals = [v for v in vals if isinstance(v, (int, float)) and not (isinstance(v, float) and math.isnan(v))]
    n = len(vals)
    if not n:
        return None
    m = sum(vals) / n
    sd = statistics.stdev(vals) if n > 1 else 0.0
    h = _t95(n - 1) * sd / math.sqrt(n) if n > 1 else 0.0
    return dict(n=n, mean=m, std=sd, lo=m - h, hi=m + h)


def _sha1(path):
    with open(path, "rb") as f:
        return hashlib.sha1(f.read()).hexdigest()[:12]


# ---------------------------------------------------------------- 1) one tripinfo file
def run_kpis(path):
    """physical KPIs of one run + the trips of the cohort {vehicle id: (group, t_s, delay_s, CO2_mg, finished)}"""
    acc = {g: dict(n=0, done=0, vkt=0.0, vht=0.0, delay=0.0, tl=0.0, dd=0.0, stops=0, reroutes=0,
                   co2=0.0, nox=0.0, pmx=0.0, co=0.0, hc=0.0, fuel=0.0) for g in GROUPS}
    main_tt, main_ff, trips, never = [], [], {}, 0
    for _, el in ET.iterparse(path, events=("end",)):
        if el.tag != "tripinfo":
            continue
        dd = float(el.get("departDelay", 0))
        dep = float(el.get("depart", -1))
        if dep < 0:                      # still waiting to enter at the end of the simulation
            never += 1
            el.clear()
            continue
        sched = dep - dd
        if not (WARMUP_END <= sched < SCEN_END):
            el.clear()
            continue
        dur, tl = float(el.get("duration", 0)), float(el.get("timeLoss", 0))
        g = GROUP.get(el.get("vType"), "car")
        em = el.find("emissions")
        finished = float(el.get("arrival", -1)) >= 0
        co2_mg = float(em.get("CO2_abs", 0)) if em is not None else 0.0
        trips[el.get("id")] = (g, dur + dd, tl + dd, co2_mg, finished)
        for key in (g, "all"):
            a = acc[key]
            a["n"] += 1
            a["done"] += 1 if finished else 0
            a["vkt"] += float(el.get("routeLength", 0)) / 1000.0
            a["vht"] += (dur + dd) / 3600.0
            a["delay"] += (tl + dd) / 3600.0
            a["tl"] += tl / 3600.0
            a["dd"] += dd / 3600.0
            a["stops"] += int(el.get("waitingCount", 0))
            a["reroutes"] += int(el.get("rerouteNo", 0))
            if em is not None:
                a["co2"] += co2_mg / 1e6                           # mg -> kg
                a["nox"] += float(em.get("NOx_abs", 0)) / 1e6
                a["pmx"] += float(em.get("PMx_abs", 0)) / 1e3      # mg -> g
                a["co"] += float(em.get("CO_abs", 0)) / 1e6
                a["hc"] += float(em.get("HC_abs", 0)) / 1e3
                a["fuel"] += float(em.get("fuel_abs", 0)) / 1e6    # mg -> kg
        if el.get("id", "").startswith(MAIN_PREFIX) and finished:
            main_tt.append(dur + dd)
            main_ff.append(max(1.0, dur - tl))
        el.clear()

    k = {}
    for g in GROUPS:
        a = acc[g]
        n = a["n"] or 1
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
        if g in OCCUPANCY:
            k[f"{g}_person_delay_h"] = a["delay"] * OCCUPANCY[g]
    k["all_person_delay_h"] = sum(k.get(f"{g}_person_delay_h", 0) for g in ("car", "bus", "truck", "ambulance"))
    k["smart_reroutes"] = acc["car"]["reroutes"]
    k["never_departed"] = never
    if main_tt:
        mean = sum(main_tt) / len(main_tt)
        p95 = _pct(main_tt, 95)
        k.update({"main_trips": len(main_tt), "main_tt_mean_s": mean, "main_tt_p50_s": _pct(main_tt, 50),
                  "main_tt_p95_s": p95, "main_buffer_index": (p95 - mean) / mean,
                  "main_planning_time_index": p95 / statistics.median(main_ff)})
    return k, trips


def read_run_json(sc, r):
    p = os.path.join(MC, sc, f"run_{r}.json")
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def read_runs_csv():
    """mc_runs.csv of monte_carlo.py: fallback for runs whose run_<run>.json is missing (older batches)"""
    p = os.path.join(MC, "mc_runs.csv")
    out = {}
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                out[(r["scenario"], int(r["run"]))] = r
    return out


def json_kpis(info, csvrow=None):
    """ambulance, teleports, crash, mitigation and queue (KPI 3) of one run, from run_<run>.json
    (or from mc_runs.csv when the JSON is missing)"""
    csvrow = csvrow or {}

    def pick(v, col, text=False):
        if v not in (None, ""):
            return v
        x = csvrow.get(col)
        if x in (None, ""):
            return None
        return x if text else float(x)

    a = info.get("ambulance") or {}
    c = info.get("crash") or {}
    q = info.get("queue") or {}
    st = info.get("statistics") or {}
    row = {"ambulance_response_s": pick(a.get("response_time"), "amb_response_time_s"),
           "teleports": pick(st.get("teleports"), "teleports"),
           "crash_edge": pick(c.get("edge"), "crash_edge", text=True),
           "crash_duration_s": pick(c.get("duration"), "crash_duration_s")}
    for key in ("corridor_veh", "corridor_m", "backlog_veh", "network_veh"):
        for s in ("mean", "p95", "max"):
            row[f"queue_{key}_{s}"] = pick((q.get(key) or {}).get(s), f"queue_{key}_{s}")
    if info.get("m2"):
        row["m2_diverted"] = info["m2"].get("diverted")
    if info.get("m1"):
        row["m1_applied"] = info["m1"].get("applied")
    return row


# ---------------------------------------------------------------- 2) framework
def compare(ts, tb, matched=True):
    """KPI 1, KPI 2 and the CO2 change of one pair of runs (ts = scenario trips, tb = reference trips)"""
    out = {}
    if matched:
        keys = sorted(k for k in ts.keys() & tb.keys() if tb[k][0] != "ambulance")
        out.update(trips_matched=len(keys),
                   trips_only_scenario=sum(1 for k, v in ts.items() if k not in tb and v[0] != "ambulance"),
                   trips_only_reference=sum(1 for k, v in tb.items() if k not in ts and v[0] != "ambulance"),
                   unfinished_scenario=sum(1 for k in keys if not ts[k][4]),
                   unfinished_reference=sum(1 for k in keys if not tb[k][4]))
        for c, gs in CLASSES.items():
            sel = [k for k in keys if tb[k][0] in gs]
            out[f"dD_{c}_vh"] = sum(ts[k][1] - tb[k][1] for k in sel) / 3600.0
            out[f"trips_{c}"] = len(sel)
        t_s = [ts[k][1] for k in keys]
        t_b = [tb[k][1] for k in keys]
        out["dCO2_kg"] = sum(ts[k][3] - tb[k][3] for k in keys) / 1e6
    else:
        S = [v for v in ts.values() if v[0] != "ambulance"]
        B = [v for v in tb.values() if v[0] != "ambulance"]
        out.update(trips_matched=0, trips_only_scenario=len(S), trips_only_reference=len(B),
                   unfinished_scenario=sum(1 for v in S if not v[4]),
                   unfinished_reference=sum(1 for v in B if not v[4]))
        for c, gs in CLASSES.items():          # delay = timeLoss + departDelay, summed over each run's own trips
            out[f"dD_{c}_vh"] = (sum(v[2] for v in S if v[0] in gs) - sum(v[2] for v in B if v[0] in gs)) / 3600.0
            out[f"trips_{c}"] = sum(1 for v in S if v[0] in gs)
        t_s, t_b = [v[1] for v in S], [v[1] for v in B]
        # extra CO2 per trip caused by congestion x trips of the scenario (the extra trips' own CO2 is not a cost)
        out["dCO2_kg"] = ((sum(v[3] for v in S) / len(S) - sum(v[3] for v in B) / len(B)) * len(S) / 1e6
                          if S and B else None)
    Ts = sum(t_s) / len(t_s) if t_s else None
    Tb = sum(t_b) / len(t_b) if t_b else None
    out.update(T_scenario_min=Ts / 60 if Ts else None, T_reference_min=Tb / 60 if Tb else None,
               dT_pct=(Ts - Tb) / Tb * 100 if Ts and Tb else None)
    return out


def money(cmp, cv, include_bus=False):
    """KPI 4-6 and the selected total for one unit-value case cv"""
    cp = cmp["dD_P_vh"] * cv["occupancy_car"] * cv["vot_car_eur_per_person_h"]
    cf = cmp["dD_F_vh"] * cv["vot_freight_eur_per_veh_h"]
    cc = (cmp["dCO2_kg"] or 0.0) / 1000.0 * cv["co2_eur_per_t"]
    cb = cmp["dD_bus_vh"] * cv["occupancy_bus"] * cv["vot_bus_eur_per_person_h"]
    return dict(C_P=cp, C_F=cf, C_CO2=cc, C_bus_supp=cb, C_total=cp + cf + cc + (cb if include_bus else 0.0))


def _same(a, b):
    ha, hb = a.get("common_hash"), b.get("common_hash")
    return "unknown" if not ha or not hb else ("yes" if ha == hb else "NO")


def framework(trips, infos, costs, costs_meta):
    rows = []
    for cp in COMPARISONS:
        s, b = cp["scenario"], cp["ref"]
        for r in sorted(run for (sc, run) in trips if sc == s):
            if (b, r) not in trips:
                continue
            inf_s, inf_b = infos.get((s, r), {}), infos.get((b, r), {})
            row = dict(framework_id=cp["fw"], comparison=f"{cp['fw']} {cp['label']} ({cp['demand']})",
                       scenario=s, reference=b, run=r, seed=1000 + r,
                       method="matched trips" if cp.get("matched", True) else "unmatched (different demand)",
                       disruption=cp.get("disruption", ""),
                       param_hash=inf_s.get("param_hash", ""), reference_param_hash=inf_b.get("param_hash", ""),
                       same_settings=_same(inf_s, inf_b), data_source=DATA_SOURCE, **costs_meta)
            cmp = compare(trips[(s, r)], trips[(b, r)], cp.get("matched", True))
            row.update(cmp)
            qs = (inf_s.get("queue") or {}).get("corridor_m") or {}
            qb = (inf_b.get("queue") or {}).get("corridor_m") or {}
            row.update(queue_p95_m=qs.get("p95"), queue_mean_m=qs.get("mean"), queue_max_m=qs.get("max"),
                       reference_queue_p95_m=qb.get("p95"),
                       dqueue_p95_m=(qs["p95"] - qb["p95"]) if qs.get("p95") is not None
                       and qb.get("p95") is not None else None)
            for case in CASES:
                for k, v in money(cmp, costs["cases"][case], costs.get("include_bus_in_total", False)).items():
                    row[f"{k}_{case}"] = v
            rows.append(row)
    # KPI 7 / 8: mitigation run i against the disruption run i (both against the same reference run i)
    by = {(row["scenario"], row["run"]): row for row in rows}
    for row in rows:
        d = row["disruption"] and by.get((row["disruption"], row["run"]))
        if not d:
            continue
        for case in CASES:
            cd, cm = d[f"C_total_{case}"], row[f"C_total_{case}"]
            row[f"C_D_{case}"] = cd
            row[f"C_residual_{case}"] = cm
            row[f"avoided_{case}"] = cd - cm
            row[f"R_impact_pct_{case}"] = (cd - cm) / cd * 100 if cd > 0 else None
    return rows


def _boot_ratio(num, den, n_boot=2000, seed=12345):
    """95 % bootstrap interval of sum(num)/sum(den) over runs (runs resampled in pairs)"""
    rng = random.Random(seed)
    n, vals = len(num), []
    for _ in range(n_boot):
        idx = [rng.randrange(n) for _ in range(n)]
        d = sum(den[i] for i in idx)
        if d > 0:
            vals.append(sum(num[i] for i in idx) / d * 100)
    return (_pct(vals, 2.5), _pct(vals, 97.5)) if len(vals) > n_boot * 0.9 else (None, None)


def summarise_framework(rows):
    out = []
    text = {"framework_id", "comparison", "scenario", "reference", "run", "seed", "method", "disruption",
            "param_hash", "reference_param_hash", "same_settings", "data_source", "costs_file", "costs_sha1",
            "price_year"}
    for cp in COMPARISONS:
        rs = [r for r in rows if r["scenario"] == cp["scenario"] and r["reference"] == cp["ref"]]
        if not rs:
            continue
        head = dict(framework_id=cp["fw"], comparison=rs[0]["comparison"], scenario=cp["scenario"],
                    reference=cp["ref"], method=rs[0]["method"],
                    same_settings="yes" if all(r["same_settings"] == "yes" for r in rs) else
                    ("NO" if any(r["same_settings"] == "NO" for r in rs) else "unknown"))
        keys = list(dict.fromkeys(k for r in rs for k in r if k not in text))
        for k in keys:
            s = ci([r.get(k) for r in rs])
            if s:
                out.append(dict(head, metric=k, runs=s["n"], mean=s["mean"], std=s["std"],
                                ci95_low=s["lo"], ci95_high=s["hi"]))
        if cp.get("disruption") and "C_D_central" in rs[0]:
            for case in CASES:
                pairs = [(r[f"avoided_{case}"], r[f"C_D_{case}"]) for r in rs if f"C_D_{case}" in r]
                num, den = [p[0] for p in pairs], [p[1] for p in pairs]
                if sum(den) > 0:
                    lo, hi = _boot_ratio(num, den)
                    out.append(dict(head, metric=f"R_impact_ratio_of_means_pct_{case}", runs=len(pairs),
                                    mean=sum(num) / sum(den) * 100, std=None, ci95_low=lo, ci95_high=hi))
                else:
                    out.append(dict(head, metric=f"R_impact_ratio_of_means_pct_{case}", runs=len(pairs), mean=None,
                                    std=None, ci95_low=None, ci95_high=None))
    return out


# ---------------------------------------------------------------- scenario assessment matrix
def _fmt(v, dec):
    if v is None:
        return "—"
    return f"{v:,.{dec}f}".replace("-", "−") if abs(v) < 1e15 else str(v)


def assessment_matrix(rows, fsum, absolute, costs_meta, n_runs, label=None):
    """the partners' template: S0 baseline | S1 disruption | ... | S + mitigation, one table per demand level"""
    S = {(x["scenario"], x["reference"], x["metric"]): x for x in fsum}
    long, md = [], []
    md.append("# Scenario assessment matrix (framework KPI 1-8)\n")
    try:
        where = label or os.path.relpath(MC, HERE)
    except ValueError:          # other drive on Windows
        where = MC
    md.append(f"Generated {time.strftime('%Y-%m-%d %H:%M')} by kpis.py from `{where}`. "
              f"Unit values: `{costs_meta['costs_file']}` (SHA-1 {costs_meta['costs_sha1']}), "
              f"EUR at {costs_meta['price_year']} prices.\n")
    md.append(f"**Data source:** {DATA_SOURCE}. **Valuation:** EUR, {costs_meta['price_year']} prices. "
              f"**Population:** {POPULATION}. **Horizon:** {HORIZON}.\n")
    md.append("Cells: mean over the Monte Carlo runs [95 % confidence interval]. Money: central unit values "
              "[95 % CI]; *range* = mean with the low and with the high unit values. Every comparison is run i of "
              "the scenario against run i of its reference (same seed, same vehicles).\n")

    def cell(sc, ref, metric, dec, money_row=False):
        if money_row:
            c, lo_, hi_ = (S.get((sc, ref, f"{metric}_{k}")) for k in ("central", "low", "high"))
            if not c:
                return None, "—"
            txt = (f"{_fmt(c['mean'], dec)} [{_fmt(c['ci95_low'], dec)}, {_fmt(c['ci95_high'], dec)}]"
                   f"<br>*range {_fmt(lo_['mean'] if lo_ else None, dec)} … {_fmt(hi_['mean'] if hi_ else None, dec)}*")
            return dict(mean=c["mean"], ci95_low=c["ci95_low"], ci95_high=c["ci95_high"],
                        case_low=lo_["mean"] if lo_ else None, case_high=hi_["mean"] if hi_ else None), txt
        x = S.get((sc, ref, metric))
        if not x or x["mean"] is None:
            return None, "—"
        rng = "" if x["ci95_low"] is None else f" [{_fmt(x['ci95_low'], dec)}, {_fmt(x['ci95_high'], dec)}]"
        return dict(mean=x["mean"], ci95_low=x["ci95_low"], ci95_high=x["ci95_high"]), _fmt(x["mean"], dec) + rng

    def abs_cell(sc, key, dec):
        x = absolute.get((sc, key))
        if not x:
            return None, "—"
        return (dict(mean=x["mean"], ci95_low=x["lo"], ci95_high=x["hi"]),
                f"{_fmt(x['mean'], dec)} [{_fmt(x['lo'], dec)}, {_fmt(x['hi'], dec)}]")

    ROWS = [  # key, label, unit, kind, metric, decimals
        ("D_total", "Vehicle delay D (total, vs free flow)", "veh·h", "abs", "delay_vh", 1),
        ("KPI1", "KPI 1 · Additional vehicle delay ΔD (all)", "veh·h", "cmp", "dD_all_vh", 1),
        ("KPI1_P", "↳ passenger cars ΔD_P", "veh·h", "cmp", "dD_P_vh", 1),
        ("KPI1_F", "↳ freight trucks ΔD_F", "veh·h", "cmp", "dD_F_vh", 2),
        ("T_mean", "Mean travel time", "min", "abs", "t_mean_min", 2),
        ("KPI2", "KPI 2 · Relative travel-time increase ΔT", "%", "cmp", "dT_pct", 1),
        ("KPI3", "KPI 3 · Queue length P95 (main corridor incl. spill-back)", "m", "abs", "queue_p95_m", 0),
        ("KPI3_mean", "↳ queue length, mean", "m", "abs", "queue_mean_m", 0),
        ("KPI4", "KPI 4 · Passenger delay cost C_P", "EUR", "money", "C_P", 0),
        ("KPI5", "KPI 5 · Freight delay cost C_F", "EUR", "money", "C_F", 0),
        ("KPI6", "KPI 6 · Additional CO₂ cost C_CO2", "EUR", "money", "C_CO2", 0),
        ("C_total", "Selected total cost C_P + C_F + C_CO2", "EUR", "money", "C_total", 0),
        ("KPI7", "KPI 7 · Socio-economic impact reduction R", "%", "R", "R_impact_ratio_of_means_pct", 1),
        ("KPI8", "KPI 8 · Residual socio-economic impact C_M", "EUR", "money", "C_residual", 0),
        ("avoided", "↳ avoided cost C_D − C_M", "EUR", "money", "avoided", 0),
        ("bus", "Bus passenger delay cost (supplementary, not in total)", "EUR", "money", "C_bus_supp", 0),
        ("amb", "Ambulance response time (supplementary)", "s", "abs", "ambulance_response_s", 0),
    ]
    for key, title, ref, cols in MATRICES:
        cols = [c for c in cols if any(k[0] == c for k in absolute)]
        if len(cols) < 2:
            continue
        names = []
        for c in cols:
            cp = next((x for x in COMPARISONS if x["scenario"] == c and x["ref"] == ref), None)
            names.append(f"S0 baseline<br>`{c}`" if c == ref else f"{cp['fw']} {cp['label']}<br>`{c}`")
        md.append(f"\n## {title}\n")
        md.append(f"Runs per scenario: {', '.join(f'{c} {n_runs.get(c, 0)}' for c in cols)}.\n")
        md.append("| Measure | " + " | ".join(names) + " |")
        md.append("|---|" + "---|" * len(cols))
        for rkey, label, unit, kind, metric, dec in ROWS:
            line = []
            for c in cols:
                is_ref = c == ref
                cp = next((x for x in COMPARISONS if x["scenario"] == c and x["ref"] == ref), {})
                val, txt = None, "—"
                if kind == "abs":
                    val, txt = abs_cell(c, metric, dec)
                elif is_ref:
                    txt = "n/a" if kind in ("R",) or rkey in ("KPI8", "avoided") else "reference"
                elif kind == "cmp":
                    val, txt = cell(c, ref, metric, dec)
                elif kind == "money":
                    if rkey in ("KPI8", "avoided") and not cp.get("disruption"):
                        txt = "n/a"
                    else:
                        val, txt = cell(c, ref, metric, dec, money_row=True)
                elif kind == "R":
                    if not cp.get("disruption"):
                        txt = "n/a"
                    else:
                        val, txt = cell(c, ref, f"{metric}_central", dec)
                        lo_ = S.get((c, ref, f"{metric}_low"))
                        hi_ = S.get((c, ref, f"{metric}_high"))
                        if val:
                            txt += (f"<br>*range {_fmt(lo_['mean'] if lo_ else None, dec)} … "
                                    f"{_fmt(hi_['mean'] if hi_ else None, dec)}*")
                        elif lo_ is not None:
                            txt = "n/a (C_D ≤ 0)"
                line.append(txt)
                long.append(dict(matrix=key, row=rkey, measure=label.strip(), unit=unit, scenario=c, reference=ref,
                                 framework_id="S0" if is_ref else cp.get("fw", ""), cell=txt.replace("<br>", " "),
                                 **(val or {})))
            md.append(f"| {label.strip()} [{unit}] | " + " | ".join(line) + " |")
    md.append("\n### Notes\n")
    md.append("- **Matched trips**: run *i* of a scenario and run *i* of its reference have the same vehicles "
              "(same seed, same scheduled departures), so ΔD = Σ(t_i,s − t_i,0) is computed vehicle by vehicle; "
              "t_i includes the wait to enter the network.")
    md.append("- **S3 (demand +30 %)** compares S0B with S0A: they have different vehicles, so it cannot be "
              "matched. ΔD there is the change in total delay (timeLoss + departDelay) and the CO₂ change is the "
              "change in CO₂ per trip × trips of S0B (the extra trips' own emissions are not a congestion cost).")
    md.append("- **KPI 3** is the 95th percentile over time (10 s samples, scenario hour) of the stopped vehicles "
              "on the main corridor plus the main-road vehicles that cannot enter the network yet, in metres "
              "(vehicle length + 2.5 m); empty when the runs were made before the queue measurement existed.")
    md.append("- **KPI 7** is the ratio of the means over the runs, (ΣC_D − ΣC_M)/ΣC_D, with a bootstrap 95 % "
              "interval; it is not reported when C_D ≤ 0.")
    md.append("- **Selected total** = passenger delay + freight delay + CO₂ only (no fuel, vehicle operating or "
              "other emissions costs, so nothing is counted twice). It is a selected socio-economic impact, not "
              "the total damage to society. Bus passengers are shown separately (occupancy not sourced).")
    md.append(f"- Unit values and their sources: `{costs_meta['costs_file']}`.")
    return long, md


# ---------------------------------------------------------------- main
def _write_csv(path, rows):
    cols = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})


def main():
    global MC
    ap = argparse.ArgumentParser(description="KPIs and framework KPI 1-8 from the SUMO Monte Carlo output")
    ap.add_argument("--mc", default=MC, help="folder with the Monte Carlo output (default output/mc)")
    ap.add_argument("--costs", default=COSTS, help="unit values (default costs_greece.json)")
    ap.add_argument("--label", help="name of the batch for the matrix header (default: the folder)")
    args = ap.parse_args()
    MC = os.path.abspath(args.mc)
    with open(args.costs, encoding="utf-8") as f:
        costs = json.load(f)
    costs_meta = dict(costs_file=os.path.basename(args.costs), costs_sha1=_sha1(args.costs),
                      price_year=costs.get("price_year"))
    cen = costs["cases"]["central"]
    OCCUPANCY.update(car=cen.get("occupancy_car", OCCUPANCY["car"]), bus=cen.get("occupancy_bus", OCCUPANCY["bus"]))

    rows, trips, infos = [], {}, {}
    extra = read_runs_csv()
    for sc in SCENARIOS:
        d = os.path.join(MC, sc)
        if not os.path.isdir(d):
            continue
        runs = sorted(int(f[9:-4]) for f in os.listdir(d) if f.startswith("tripinfo_") and f.endswith(".xml"))
        for r in runs:
            k, tr = run_kpis(os.path.join(d, f"tripinfo_{r}.xml"))
            info = read_run_json(sc, r)
            infos[(sc, r)], trips[(sc, r)] = info, tr
            row = dict(scenario=sc, run=r, param_hash=info.get("param_hash", ""))
            row.update(k)
            row.update(json_kpis(info, extra.get((sc, r))))
            rows.append(row)
            print(f"{sc} run {r}: mean delay {row['all_mean_delay_s']:.0f} s, CO2 {row['all_CO2_kg']:.0f} kg")
    if not rows:
        print("no tripinfo files found in", MC)
        return

    # ---- 1) physical KPIs
    _write_csv(os.path.join(MC, "kpi_runs.csv"), rows)
    cols = list(dict.fromkeys(k for r in rows for k in r))
    num = [c for c in cols if c not in ("scenario", "run", "crash_edge", "param_hash", "m1_applied")]
    by = {(r["scenario"], r["run"]): r for r in rows}
    out = []
    for sc in SCENARIOS:
        rs = [r for r in rows if r["scenario"] == sc]
        for k in num:
            s = ci([r.get(k) for r in rs])
            if not s:
                continue
            line = dict(scenario=sc, kpi=k, runs=s["n"], mean=s["mean"], std=s["std"], ci95_low=s["lo"],
                        ci95_high=s["hi"])
            b = BASE[sc]
            if b != sc:
                pairs = [(r.get(k), by[(b, r["run"])].get(k)) for r in rs if (b, r["run"]) in by]
                dsum = ci([x - y for x, y in pairs if isinstance(x, (int, float)) and isinstance(y, (int, float))])
                bm = ci([y for _, y in pairs])
                if dsum:
                    line.update(diff_vs_base=dsum["mean"], diff_ci95_low=dsum["lo"], diff_ci95_high=dsum["hi"],
                                diff_pct=(dsum["mean"] / bm["mean"] * 100) if bm and bm["mean"] else None)
            out.append(line)
    _write_csv(os.path.join(MC, "kpi_summary.csv"), out)

    # ---- 2) framework KPI 1-8
    frows = framework(trips, infos, costs, costs_meta)
    if not frows:
        print("\nno scenario / reference pairs found -> no framework results")
        return
    _write_csv(os.path.join(MC, "framework_runs.csv"), frows)
    fsum = summarise_framework(frows)
    _write_csv(os.path.join(MC, "framework_summary.csv"), fsum)
    absolute, n_runs = {}, {}
    for sc in SCENARIOS:                                   # absolute values per scenario for the matrix
        rs = [r for r in rows if r["scenario"] == sc]
        if not rs:
            continue
        n_runs[sc] = len(rs)
        per = {"delay_vh": [], "t_mean_min": [], "queue_p95_m": [], "queue_mean_m": [], "ambulance_response_s": []}
        for r in rs:
            tr = [v for v in trips[(sc, r["run"])].values() if v[0] != "ambulance"]
            per["delay_vh"].append(sum(v[2] for v in tr) / 3600.0)
            per["t_mean_min"].append(sum(v[1] for v in tr) / len(tr) / 60.0 if tr else None)
            per["queue_p95_m"].append(r.get("queue_corridor_m_p95"))
            per["queue_mean_m"].append(r.get("queue_corridor_m_mean"))
            v = r.get("ambulance_response_s")
            per["ambulance_response_s"].append(float(v) if v not in (None, "") else None)
        for k, vals in per.items():
            s = ci(vals)
            if s:
                absolute[(sc, k)] = s
    long, md = assessment_matrix(frows, fsum, absolute, costs_meta, n_runs, args.label)
    _write_csv(os.path.join(MC, "assessment_matrix.csv"), long)
    with open(os.path.join(MC, "assessment_matrix.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")

    try:                                   # interactive Excel next to the CSV files (needs openpyxl)
        import excel_results
        xl = excel_results.build(MC, args.costs, label=args.label)
        print(f"interactive Excel -> {xl}")
    except ImportError:
        print("(pip install openpyxl  to also get the interactive Excel file ilioupoli_results.xlsx)")
    except Exception as e:                 # noqa: BLE001  the CSV results are already written
        print("Excel file not written:", e)

    bad = sorted({(r["scenario"], r["reference"]) for r in frows if r["same_settings"] == "NO"})
    unk = sorted({(r["scenario"], r["reference"]) for r in frows if r["same_settings"] == "unknown"})
    print(f"\n{len(rows)} runs -> kpi_runs.csv, kpi_summary.csv")
    print(f"framework KPI 1-8 -> framework_runs.csv ({len(frows)} pairs), framework_summary.csv, "
          f"assessment_matrix.csv / .md   (folder {MC})")
    if bad:
        print("WARNING: scenario and reference made with DIFFERENT settings, re-run monte_carlo.py:", bad)
    if unk:
        print("note: runs without a parameter record (made before Dec 2026) - settings cannot be checked:", unk)
    print(f"\n{'comparison':<44}{'dD [veh.h]':>18}{'dT [%]':>9}{'C_total central [EUR]':>30}{'R [%]':>9}")
    for cp in COMPARISONS:
        g = {x["metric"]: x for x in fsum if x["scenario"] == cp["scenario"] and x["reference"] == cp["ref"]}
        if not g:
            continue
        d, t, c = g.get("dD_all_vh"), g.get("dT_pct"), g.get("C_total_central")
        rr = g.get("R_impact_ratio_of_means_pct_central")
        if not (d and t and c):
            continue
        print(f"{cp['fw'] + ' ' + cp['scenario'] + ' vs ' + cp['ref']:<44}"
              f"{d['mean']:>9.1f} ±{d['mean'] - d['ci95_low']:<7.1f}{t['mean']:>9.1f}"
              f"{c['mean']:>18,.0f} ±{c['mean'] - c['ci95_low']:<9,.0f}"
              f"{(format(rr['mean'], '.1f') if rr and rr['mean'] is not None else '-'):>9}")


if __name__ == "__main__":
    main()

"""
monte_carlo.py  -  Monte Carlo runner for the Ilioupoli SUMO model
===================================================================

Runs every scenario N times (default 30) with a different random seed, headless
(no GUI), and writes one results table per scenario.

Timeline of EVERY run
    0    - 3600 s  warm-up   : S0A traffic (70 %) so the network is already full of cars
    3600 - 7200 s  scenario  : S0A (70 %) or S0B (+30 % -> 91 %) + optional disruption
    7200 - 9000 s  clearance : no new cars, vehicles already inside may finish
    Only vehicles that DEPART inside the scenario hour (3600-7200) are measured.

Scenarios (framework name in brackets, see kpis.py)
    S0A           normal traffic (off-peak)                      [S0, reference]
    S0A_CRASH     normal traffic + crash on the main road        [S1 crash]
    S0A_WORKS     normal traffic + roadworks (right lane closed) [S2 roadworks]
    S0B           +30 % traffic (peak)                           [S3 demand +30 %, and reference of the peak family]
    S0B_CRASH     peak traffic + crash on the main road          [S1 crash]
    S0B_WORKS     peak traffic + roadworks                       [S2 roadworks]
    S0B_WORKS_M1  S0B_WORKS + mitigation M1: signal retiming     [S2 + M1]
    S0B_WORKS_M2  S0B_WORKS + mitigation M2: signed diversion    [S2 + M2]

Mitigations (only while the roadworks are active, i.e. from 3600 s)
    M1  the first traffic light after the roadworks gets M1_GREEN_SHIFT s more green for the main road,
        taken from the side street (same 90 s cycle). The light is found automatically on the main route.
    M2  diversion signs: M2_SHARE of the "stubborn" main-road drivers (main_stubborn) take the shortest
        route that avoids the roadworks edge. Trucks and buses stay on the main road; the GPS ("smart")
        drivers already reroute by themselves.

What changes randomly in each run (Monte Carlo)
    - SUMO seed (driver imperfection, departure lanes ...)
    - Arrival times of all cars: Poisson process (period="exp(..)") instead of fixed spacing
    - CRASH: which edge of the main road, start time, and how long the road is blocked
    - M2: which drivers follow the signs (fixed per run and vehicle, so it is reproducible)
    Run i uses the SAME seed in every scenario and the SAME crash in S0A_CRASH and S0B_CRASH, so the
    scenarios are compared fairly (common random numbers): within one traffic level the vehicles have the
    same IDs and the same scheduled departures, so trips can be matched one to one.

Measured in every run (besides tripinfo)
    KPI 3 queue: every QUEUE_DT s of the scenario hour, the stopped vehicles (speed < 0.1 m/s) on the main
    corridor + the vehicles of the main-road flows that cannot even enter the network (queue spilling back
    beyond the modelled area), in vehicles and in metres (vehicle length + 2.5 m gap); and the stopped
    vehicles in the whole network every QUEUE_DT * QUEUE_NET_EVERY s. Mean / P95 / max -> run_<run>.json.
    Traceability: every run_<run>.json stores the full parameter set, its hash (param_hash), a hash of the
    parameters shared by all scenarios (common_hash), the SHA-1 of this file and of the network / route files,
    and the SUMO version. A finished run is only skipped if its param_hash matches the current settings.

Usage (from the project folder, SUMO_HOME must be set)
    python monte_carlo.py                         # all 8 scenarios x 30 runs
    python monte_carlo.py --runs 5 --jobs 4       # quick test, 4 SUMO instances in parallel
    python monte_carlo.py --scenarios S0B S0B_WORKS S0B_WORKS_M1 S0B_WORKS_M2
    python monte_carlo.py --gui --single S0B_WORKS_M1 1   # watch ONE run in sumo-gui

Output (folder output/mc/)
    <SCENARIO>/tripinfo_<run>.xml   raw SUMO output, one line per vehicle
    <SCENARIO>/run_<run>.json       parameters, crash, mitigation, queue, ambulance and statistics of that run
    mc_runs.csv                     one row per run (all scenarios)
    mc_summary.csv                  mean / std / 95 % CI per scenario  -> the comparison table
    mc_results.json                 same data for the website
Then: python kpis.py  -> framework KPI 1-8, costs in EUR and the scenario assessment matrix.
"""
import argparse
import copy
import csv
import hashlib
import json
import math
import os
import random
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
else:
    sys.exit("Please declare environment variable 'SUMO_HOME'")

import traci      # noqa: E402
import sumolib    # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(HERE, "ilioupoli.sumocfg.cfg")
BASE_ROUTES = os.path.join(HERE, "osm.rou.xml")
OUT = os.path.join(HERE, "output", "mc")

# --------------------------------------------------------------------------- settings
WARMUP_END = 3600          # end of warm-up (s)
SCEN_END = 7200            # end of the measured scenario hour (s)
SIM_END = 10800            # extra hour so queued vehicles can still enter and finish
WARMUP_SCALE = 0.7         # S0A traffic level used for the warm-up
TELEPORT = 300             # --time-to-teleport, the SAME for every scenario (fair comparison)

MAIN_FROM, MAIN_TO = "66113514#0", "842961266#4"   # main commuting road
AMB_ID = "AMBULANCE_01"
AMB_DEPART = WARMUP_END + 900      # ambulance enters 15 min into the scenario hour
AMB_ENTRY_RETRY = 15               # s: if it cannot enter, try the next edge of the route


WORKS_LANE = "436872467#0_0"       # roadworks: right lane closed from the start of the scenario hour
WORKS_EDGE = WORKS_LANE.rsplit("_", 1)[0]

# crash Monte Carlo ranges
CRASH_START = (WARMUP_END + 300, WARMUP_END + 1200)   # crash happens 5-20 min into the scenario
CRASH_DURATION = (900, 2400)                          # road blocked for 15-40 min
CRASH_MIN_EDGE_LEN = 50.0                             # only edges long enough for a queue

# MITIGATIONS (framework M1 / M2) - active while the roadworks are, i.e. from WARMUP_END.
# These are design ASSUMPTIONS: change them here, the runs are then redone (param_hash changes).
M1_GREEN_SHIFT = 12.0      # s of green moved from the side street to the main road (cycle length unchanged)
M1_MIN_SIDE_GREEN = 15.0   # s, the side street never gets less green than this
M2_SHARE = 0.30            # share of the main_stubborn drivers that follow the diversion signs
M2_FLOWS = ("main_stubborn",)   # flows that can be diverted (no trucks / buses; smart cars reroute anyway)
M2_PENALTY = 1e5           # s, travel time a diverted driver assumes for the roadworks edge -> avoids it

# KPI 3 - QUEUE sampling during the scenario hour
QUEUE_DT = 10              # s between two samples of the main corridor
QUEUE_NET_EVERY = 3        # the whole network is sampled every 3rd time (every 30 s)
QUEUE_GAP = 2.5            # m added to each vehicle length when a queue is converted to metres (SUMO minGap)

SCENARIOS = {
    "S0A":       dict(scale=0.70, crash=False, works=False, label="Normal traffic (70 %)"),
    "S0A_CRASH": dict(scale=0.70, crash=True,  works=False, label="Normal traffic + crash"),
    "S0A_WORKS": dict(scale=0.70, crash=False, works=True,  label="Normal traffic + roadworks"),
    "S0B":       dict(scale=0.91, crash=False, works=False, label="Peak traffic (+30 %)"),
    "S0B_CRASH": dict(scale=0.91, crash=True,  works=False, label="Peak traffic + crash"),
    "S0B_WORKS": dict(scale=0.91, crash=False, works=True,  label="Peak traffic + roadworks"),
    "S0B_WORKS_M1": dict(scale=0.91, crash=False, works=True, mitigation="M1",
                         label="Peak + roadworks + M1 signal retiming"),
    "S0B_WORKS_M2": dict(scale=0.91, crash=False, works=True, mitigation="M2",
                         label="Peak + roadworks + M2 diversion"),
}

# vehicle type -> group used in the results
GROUP = {"normal_car": "car", "smart_car": "car", "bus_type": "bus",
         "freight_truck": "truck", "ambulance_type": "ambulance"}
GROUPS = ["car", "bus", "truck", "ambulance", "all"]

# DEMAND at 100 % (veh / hour) - overrides the numbers in osm.rou.xml (from/to and vTypes are still read there).
# Calibrated on the measured capacity of the main road: ~870 veh/h normally, ~650 veh/h with the roadworks
# (quick test, Nov 2026). Main road total at 100 % = 1000 veh/h ->
#   S0A (x0.70) =  700 veh/h  ~ 80 % of capacity  -> traffic flows
#   S0B (x0.91) =  910 veh/h  > capacity           -> peak-hour queues
#   WORKS: capacity drops to ~650 veh/h            -> clearly worse than without roadworks
DEMAND_VPH = {
    "main_stubborn": 600,     # main road, drivers that keep their route  (65 % of the main cars)
    "main_smart":    320,     # main road, drivers with GPS rerouting     (35 %)
    "trucks_main":    80,     # freight trucks on the main road (was 720/h + 80/h TraCI before)
    "bg_traffic_1":  460,     # neighbourhood traffic (unchanged)
    "bg_traffic_2":  460,
    "bg_traffic_3":  480,
    "city_bus":       10,
}

# EMISSION CLASSES (HBEFA 4 in SUMO). osm.rou.xml sets none, and freight_truck has vClass="passenger", so until
# Dec 2026 SUMO computed the trucks' emissions as if they were petrol cars. Travel times are not affected.
# These are ASSUMPTIONS for an urban Greek fleet - change them if the partners prefer other classes.
EMISSION_CLASS = {
    "normal_car": "HBEFA4/PC_petrol_Euro-5",
    "smart_car": "HBEFA4/PC_petrol_Euro-5",
    "ambulance_type": "HBEFA4/PC_petrol_Euro-5",
    "bus_type": "HBEFA4/UBus_Std_gt15-18t_Euro-V_SCR",
    "freight_truck": "HBEFA4/RT_gt12-14t_Euro-V_SCR",
}

# flows / trips of osm.rou.xml that are NOT copied (old tests, ambulance is added by TraCI)
SKIP_IDS = {"trucks_main_TEST", "THE_GHOST_TRUCK", "AMBULANCE_01"}


def seed_of(run):
    return 1000 + run


# --------------------------------------------------------------------------- traceability
def _sha1(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha1(f.read()).hexdigest()[:12]
    except OSError:
        return None


def _net_file():
    try:
        v = ET.parse(CONFIG).getroot().find("input/net-file").get("value")
        return os.path.join(HERE, v)
    except (OSError, ET.ParseError, AttributeError):
        return os.path.join(HERE, "osm.net.xml")


CODE_SHA1 = _sha1(os.path.abspath(__file__))
MODEL_VERSION = "2026-12-14"     # change this when the simulation logic changes -> every run is redone
_INPUTS = {}


def _hash(obj):
    return hashlib.sha1(json.dumps(obj, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:10]


def common_params():
    """Everything that must be identical in a scenario and in its baseline for a fair (paired) comparison."""
    if not _INPUTS:      # SHA-1 of the input files, computed once
        _INPUTS.update(config=_sha1(CONFIG), net=_sha1(_net_file()), routes=_sha1(BASE_ROUTES))
    return dict(model_version=MODEL_VERSION, demand_vph=DEMAND_VPH, warmup_scale=WARMUP_SCALE,
                emission_class=EMISSION_CLASS,
                timeline=dict(warmup_end=WARMUP_END, scenario_end=SCEN_END, sim_end=SIM_END), teleport=TELEPORT,
                main_road=[MAIN_FROM, MAIN_TO], ambulance=dict(depart=AMB_DEPART, entry_retry=AMB_ENTRY_RETRY),
                queue=dict(dt=QUEUE_DT, net_every=QUEUE_NET_EVERY, gap_m=QUEUE_GAP),
                inputs=dict(_INPUTS), seeds="1000 + run")


def run_params(scenario):
    """The full parameter set of one scenario (stored in every run_<run>.json)."""
    cfg = SCENARIOS[scenario]
    p = dict(scenario=scenario, scale=cfg["scale"], crash=cfg["crash"], works=cfg["works"],
             mitigation=cfg.get("mitigation"), common=common_params())
    if cfg["crash"]:
        p["crash_model"] = dict(start=CRASH_START, duration=CRASH_DURATION, min_edge_len=CRASH_MIN_EDGE_LEN)
    if cfg["works"]:
        p["works_lane"] = WORKS_LANE
    if cfg.get("mitigation") == "M1":
        p["m1"] = dict(green_shift_s=M1_GREEN_SHIFT, min_side_green_s=M1_MIN_SIDE_GREEN)
    if cfg.get("mitigation") == "M2":
        p["m2"] = dict(share=M2_SHARE, flows=list(M2_FLOWS), penalty_s=M2_PENALTY)
    return p


def param_hash(scenario):
    return _hash(run_params(scenario))


def _flow_info():
    """flow id -> (first edge, vehicle length + gap in m), read from osm.rou.xml (used for the entry backlog)."""
    root = ET.parse(BASE_ROUTES).getroot()
    vlen = {}
    for vt in root.iter("vType"):
        default = 12.0 if vt.get("vClass") in ("bus", "truck", "trailer", "coach") else 5.0
        vlen[vt.get("id")] = float(vt.get("length", default)) + float(vt.get("minGap", QUEUE_GAP))
    return {fl.get("id"): (fl.get("from"), vlen.get(fl.get("type"), 5.0 + QUEUE_GAP))
            for fl in root.iter("flow") if fl.get("id") not in SKIP_IDS}


def _flow_of(vid):
    """'main_stubborn_sc.12' -> 'main_stubborn' (flows are copied as <id>_wu / <id>_sc by write_demand)."""
    return vid.rsplit(".", 1)[0].rsplit("_", 1)[0]


def _stats(vals):
    if not vals:
        return dict(mean=None, p95=None, max=None)
    v = sorted(vals)
    k = (len(v) - 1) * 0.95
    f, c = math.floor(k), math.ceil(k)
    p95 = v[f] if f == c else v[f] + (v[c] - v[f]) * (k - f)
    return dict(mean=round(sum(v) / len(v), 2), p95=round(p95, 2), max=round(v[-1], 2))


# --------------------------------------------------------------------------- demand file
def write_demand(scenario, path):
    """Copy the vTypes of osm.rou.xml and rebuild the flows in two periods
    (warm-up at 70 %, scenario hour at the scenario level) with Poisson arrivals."""
    sc = SCENARIOS[scenario]["scale"]
    root = ET.parse(BASE_ROUTES).getroot()
    out = ET.Element("routes")
    for vt in root.iter("vType"):
        if vt.get("id") in EMISSION_CLASS and not vt.get("emissionClass"):
            vt.set("emissionClass", EMISSION_CLASS[vt.get("id")])
        out.append(vt)
    flows = []
    for fl in root.iter("flow"):
        if fl.get("id") in SKIP_IDS:
            continue
        b0, b1 = float(fl.get("begin", 0)), float(fl.get("end", 3600))
        # (period start, period end, scale): warm-up + scenario hour
        for tag, p0, p1, scale in (("wu", 0, WARMUP_END, WARMUP_SCALE), ("sc", WARMUP_END, SCEN_END, sc)):
            begin = max(p0, b0) if tag == "wu" else p0     # e.g. bus flow starts at 1200 in the warm-up
            if tag == "wu" and begin >= p1:
                continue
            f = ET.Element("flow", dict(fl.attrib))
            f.set("id", f"{fl.get('id')}_{tag}")
            f.set("begin", f"{begin:g}")
            f.set("end", f"{p1:g}")
            if fl.get("id") in DEMAND_VPH:                       # calibrated demand (see DEMAND_VPH)
                for k in ("vehsPerHour", "probability", "number", "period"):
                    f.attrib.pop(k, None)
                f.set("vehsPerHour", str(DEMAND_VPH[fl.get("id")]))
            if "vehsPerHour" in f.attrib:
                rate = float(f.attrib.pop("vehsPerHour")) * scale / 3600.0      # veh / s
                f.set("period", f"exp({rate:.6f})")                              # Poisson arrivals
            elif "probability" in f.attrib:
                f.set("probability", f"{float(f.get('probability')) * scale:.4f}")
            elif "number" in f.attrib:
                f.set("number", str(max(1, round(int(f.get("number")) * scale))))
            flows.append((begin, f))
    for _, f in sorted(flows, key=lambda x: x[0]):          # SUMO wants sorted departures
        out.append(f)
    ET.indent(out) if hasattr(ET, "indent") else None
    ET.ElementTree(out).write(path, encoding="utf-8", xml_declaration=True)


# --------------------------------------------------------------------------- one SUMO run
def run_single(scenario, run, gui=False):
    cfg = SCENARIOS[scenario]
    mit = cfg.get("mitigation")
    seed = seed_of(run)
    rng = random.Random(seed)            # crash randomness: same in S0A_CRASH and S0B_CRASH
    odir = os.path.join(OUT, scenario)
    os.makedirs(odir, exist_ok=True)
    demand = os.path.join(odir, f"demand_{run}.rou.xml")
    write_demand(scenario, demand)
    tripinfo = os.path.join(odir, f"tripinfo_{run}.xml")
    stats = os.path.join(odir, f"statistics_{run}.xml")

    cmd = [sumolib.checkBinary("sumo-gui" if gui else "sumo"), "-c", CONFIG,
           "--route-files", demand,
           "--seed", str(seed),
           "--begin", "0", "--end", str(SIM_END),
           "--time-to-teleport", str(TELEPORT),
           "--tripinfo-output", tripinfo,
           "--tripinfo-output.write-unfinished", "true",
           "--device.emissions.probability", "1",
           "--statistic-output", stats,
           "--no-step-log", "true", "--no-warnings", "true"]
    if gui:
        cmd += ["--start", "true"]
    label = f"{scenario}_{run}"
    t_wall = time.time()
    traci.start(cmd, label=label)
    con = traci.getConnection(label)

    params = run_params(scenario)
    info = dict(scenario=scenario, run=run, seed=seed, mitigation=mit, param_hash=_hash(params),
                common_hash=_hash(params["common"]), model_version=MODEL_VERSION, code_sha1=CODE_SHA1,
                sumo_version=_sumo_version(con), started=time.strftime("%Y-%m-%d %H:%M:%S"), params=params)
    main_edges = None
    crash = None
    if cfg["crash"]:
        crash = dict(edge=None, start=rng.uniform(*CRASH_START), duration=rng.uniform(*CRASH_DURATION),
                     done=False, vehicle=None, actual_start=None, tries=0)
    amb = dict(phase="wait", id=None, k=0, try_t=None, entered=None, arrived=None, entry_edge=None, ids=[])
    active_tls = ""
    restore_prog = {}      # traffic light -> program to go back to after the green wave ("0", or "M1" under M1)
    works_done = False
    m1 = None
    m2 = dict(share=M2_SHARE, candidates=0, diverted=0, no_alternative=0, errors=0, ids=[]) if mit == "M2" else None
    flows = _flow_info()
    entry_flows = {f for f, (frm, _) in flows.items() if frm == MAIN_FROM}   # flows that enter on the main road
    queue = dict(corr_veh=[], corr_m=[], backlog_veh=[], net_veh=[], net_m=[])
    corr_edges = net_edges = []

    step = 0
    while step < SIM_END:
        con.simulationStep()
        t = con.simulation.getTime()

        if main_edges is None:
            r = con.simulation.findRoute(MAIN_FROM, MAIN_TO, "ambulance_type")
            main_edges = list(r.edges)
            corr_edges = [e for e in main_edges if not e.startswith(":")]          # KPI 3: main corridor
            net_edges = [e for e in con.edge.getIDList() if not e.startswith(":")]  # KPI 3: whole network
            if crash is not None:
                # candidate crash edges: on the main road, >= 2 lanes, long enough, not first/last edge
                cands = [e for e in main_edges[1:-1]
                         if not e.startswith(":") and con.edge.getLaneNumber(e) >= 2
                         and con.lane.getLength(e + "_0") >= CRASH_MIN_EDGE_LEN]
                crash["candidates"] = cands
                crash["edge"] = rng.choice(cands) if cands else None

        # ---------------- ambulance: added by TraCI so it can never be removed by scaling
        if amb["phase"] == "wait" and t >= AMB_DEPART:
            _amb_add(con, amb, main_edges, t)
        elif amb["phase"] == "pending":
            if amb["id"] in con.simulation.getDepartedIDList():
                amb["phase"], amb["entered"] = "in", t
                amb["entry_edge"] = main_edges[amb["k"]]
            elif t - amb["try_t"] >= AMB_ENTRY_RETRY and amb["k"] < min(12, len(main_edges) - 2):
                # entry edge blocked by the insertion queue -> remove and enter one edge further
                try:
                    con.vehicle.remove(amb["id"])
                except traci.exceptions.TraCIException:
                    pass
                amb["k"] += 1
                _amb_add(con, amb, main_edges, t)
        elif amb["phase"] == "in":
            if amb["id"] in con.simulation.getArrivedIDList():
                amb["phase"], amb["arrived"] = "done", t
            else:
                active_tls = _green_wave(con, amb["id"], active_tls, restore_prog)
        if amb["phase"] == "done" and active_tls:
            active_tls = _reset_tls(con, active_tls, restore_prog)

        # ---------------- roadworks: right lane closed during the scenario hour
        if cfg["works"] and not works_done and t >= WARMUP_END:
            try:
                con.lane.setDisallowed(WORKS_LANE, ["all"])
            except traci.exceptions.TraCIException as e:
                info["works_error"] = str(e)
            works_done = True

        # ---------------- M1: signal retiming at the first light after the roadworks (once, when they start)
        if mit == "M1" and m1 is None and t >= WARMUP_END:
            m1 = _apply_m1(con, main_edges, restore_prog)

        # ---------------- M2: diversion signs for the drivers that enter while the roadworks are active
        if m2 is not None and t >= WARMUP_END:
            _apply_m2(con, con.simulation.getDepartedIDList(), seed, m2)

        # ---------------- crash: a vehicle stops on the chosen edge for 'duration' seconds
        if crash is not None and not crash["done"] and crash["edge"] and t >= crash["start"]:
            if _try_crash(con, crash, t):
                crash["done"] = True
            elif t - crash["start"] > 300 and crash["tries"] < 5 and len(crash["candidates"]) > 1:
                # no suitable car on that edge for 5 min -> pick another edge of the main road
                crash["tries"] += 1
                crash["edge"] = rng.choice([e for e in crash["candidates"] if e != crash["edge"]])
                crash["start"] = t

        # ---------------- KPI 3: queue samples during the scenario hour
        ti = int(round(t))
        if WARMUP_END <= ti < SCEN_END and (ti - WARMUP_END) % QUEUE_DT == 0:
            whole = ((ti - WARMUP_END) // QUEUE_DT) % QUEUE_NET_EVERY == 0
            _sample_queue(con, queue, corr_edges, entry_flows, flows, net_edges if whole else None)

        # stop early when the network is empty after the demand period
        if t > SCEN_END and con.simulation.getMinExpectedNumber() == 0:
            break
        step += 1

    con.close()

    info["queue"] = dict(
        definition=("stopped vehicles (speed < 0.1 m/s). corridor = edges of the main route " + MAIN_FROM + " -> "
                    + MAIN_TO + " + vehicles of the main-road flows still waiting to enter the network (spill-back "
                    "beyond the modelled area); metres = vehicle length + " + str(QUEUE_GAP) + " m gap, summed over "
                    "lanes. Sampled every " + str(QUEUE_DT) + " s (network every "
                    + str(QUEUE_DT * QUEUE_NET_EVERY) + " s) in " + str(WARMUP_END) + "-" + str(SCEN_END) + " s."),
        samples=len(queue["corr_veh"]), corridor_edges=len(corr_edges), network_edges=len(net_edges),
        corridor_veh=_stats(queue["corr_veh"]), corridor_m=_stats(queue["corr_m"]),
        backlog_veh=_stats(queue["backlog_veh"]), network_veh=_stats(queue["net_veh"]),
        network_m=_stats(queue["net_m"]))
    if mit == "M1":
        info["m1"] = m1 or dict(applied=False, error="roadworks never started")
    if mit == "M2":
        info["m2"] = m2

    info["ambulance"] = dict(
        entered=amb["entered"], arrived=amb["arrived"], entry_edge=amb["entry_edge"],
        entry_wait=(amb["entered"] - AMB_DEPART) if amb["entered"] is not None else None,
        travel_time=(amb["arrived"] - amb["entered"]) if amb["arrived"] is not None else None,
        response_time=(amb["arrived"] - AMB_DEPART) if amb["arrived"] is not None else None)
    if crash is not None:
        info["crash"] = dict(edge=crash["edge"], vehicle=crash["vehicle"], start=crash["actual_start"],
                             duration=round(crash["duration"]), happened=crash["done"])
    info["statistics"] = _read_statistics(stats)
    info["metrics"] = analyse_tripinfo(tripinfo, amb["ids"])
    info["wall_time_s"] = round(time.time() - t_wall, 1)
    with open(os.path.join(odir, f"run_{run}.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, indent=1)
    try:
        os.remove(demand)
    except OSError:
        pass
    return info


def _amb_add(con, amb, main_edges, t):
    k = amb["k"]
    rid = f"amb_route_{k}"
    vid = AMB_ID if k == 0 else f"{AMB_ID}_e{k}"
    try:
        if rid not in con.route.getIDList():
            con.route.add(rid, main_edges[k:])
        con.vehicle.add(vid, rid, typeID="ambulance_type", departLane="free",
                        departPos="free", departSpeed="0")
        con.vehicle.setColor(vid, (255, 0, 0, 255))
        amb.update(phase="pending", id=vid, try_t=t)
        amb["ids"].append(vid)
    except traci.exceptions.TraCIException:
        amb.update(phase="pending", id=vid, try_t=t)


def _try_crash(con, crash, t):
    edge = crash["edge"]
    for vid in con.edge.getLastStepVehicleIDs(edge):
        if vid.startswith(AMB_ID) or vid.startswith("city_bus"):
            continue
        try:
            lane = con.vehicle.getLaneIndex(vid)
            pos = con.vehicle.getLanePosition(vid)
            v = con.vehicle.getSpeed(vid)
            length = con.lane.getLength(f"{edge}_{lane}")
            stop_pos = pos + v * v / (2 * 4.0) + 3.0          # a position the car can still brake for
            if stop_pos > length - 3.0:
                continue
            con.vehicle.setStop(vid, edge, pos=stop_pos, laneIndex=lane, duration=crash["duration"])
            con.vehicle.setColor(vid, (255, 0, 0, 255))
            con.vehicle.setSignals(vid, 3)
            crash["vehicle"], crash["actual_start"] = vid, t
            return True
        except traci.exceptions.TraCIException:
            continue
    return False


def _sumo_version(con):
    try:
        return con.getVersion()[1]
    except Exception:       # noqa: BLE001  (only informative)
        return None


def _reset_tls(con, tls, restore_prog):
    """After the green wave: back to the program the light had before (normally "0", "M1" under mitigation M1)."""
    try:
        con.trafficlight.setProgram(tls, restore_prog.get(tls, "0"))
    except traci.exceptions.TraCIException:
        pass
    return ""


# --------------------------------------------------------------------------- mitigations
def _apply_m1(con, main_edges, restore_prog):
    """M1 signal retiming. The first traffic light on the main road at or after the roadworks edge gives the main
    road M1_GREEN_SHIFT s more green, taken from the longest side-street green phase (never below
    M1_MIN_SIDE_GREEN); the cycle length stays the same. It is added as a new program "M1" (the original program
    stays loaded in SUMO). Returns what was changed (-> run_<run>.json)."""
    out = dict(applied=False, green_shift_s=M1_GREEN_SHIFT)
    try:
        pos = {e: i for i, e in enumerate(main_edges)}
        w = pos.get(WORKS_EDGE)
        if w is None:
            out["error"] = f"roadworks edge {WORKS_EDGE} is not on the main route"
            return out
        cand = []      # (position on the main road, light, link index) of signal links that continue on the main road
        for tls in con.trafficlight.getIDList():
            for k, lk in enumerate(con.trafficlight.getControlledLinks(tls)):
                if not lk:
                    continue
                i = pos.get(lk[0][0].rsplit("_", 1)[0])
                j = pos.get(lk[0][1].rsplit("_", 1)[0])
                if i is not None and j == i + 1 and i >= w:
                    cand.append((i, tls, k))
        if not cand:
            out["error"] = "no traffic light on the main road after the roadworks"
            return out
        i0, tls, _ = min(cand)
        main_links = sorted(k for i, t, k in cand if t == tls and i == i0)
        cur = con.trafficlight.getProgram(tls)
        logics = list(con.trafficlight.getAllProgramLogics(tls))
        base = (next((lg for lg in logics if lg.programID == cur), None)
                or next((lg for lg in logics if lg.programID == restore_prog.get(tls, "0")), None) or logics[0])
        new = copy.deepcopy(base)
        phases = list(new.phases)          # the Phase objects of the copy, changed in place below

        def green(state, links):
            return any(k < len(state) and state[k] in "Gg" for k in links)

        def yellow(state):
            return any(c in "yY" for c in state)

        main_ph = [n for n, p in enumerate(phases) if green(p.state, main_links) and not yellow(p.state)]
        side_ph = [n for n, p in enumerate(phases) if not green(p.state, main_links) and not yellow(p.state)
                   and any(c in "Gg" for c in p.state)]
        if not main_ph or not side_ph:
            out["error"] = f"{tls}: no separate main-road and side-street green phase"
            return out
        pm = max(main_ph, key=lambda n: phases[n].duration)
        ps = max(side_ph, key=lambda n: phases[n].duration)
        shift = min(M1_GREEN_SHIFT, float(phases[ps].duration) - M1_MIN_SIDE_GREEN)
        if shift <= 0:
            out["error"] = f"{tls}: side-street green is already at its minimum"
            return out
        before = [float(p.duration) for p in phases]
        static = str(new.type) in ("0", "static")
        for n, d in ((pm, shift), (ps, -shift)):
            p = phases[n]
            p.duration = float(p.duration) + d
            if static:                      # a fixed-time light only uses 'duration'
                p.minDur = p.maxDur = p.duration
            else:                           # actuated light: move its bounds with the phase
                if p.minDur is not None and p.minDur >= 0:
                    p.minDur = max(1.0, float(p.minDur) + d)
                if p.maxDur is not None and p.maxDur >= 0:
                    p.maxDur = max(float(p.minDur or 1.0), float(p.maxDur) + d)
        new.programID = "M1"
        new.currentPhaseIndex = min(max(0, int(new.currentPhaseIndex)), len(phases) - 1)
        con.trafficlight.setProgramLogic(tls, new)
        con.trafficlight.setProgram(tls, "M1")
        restore_prog[tls] = "M1"           # the green wave must come back to M1, not to the original program
        out.update(applied=True, tls=tls, base_program=base.programID, main_links=main_links, main_phase=pm,
                   side_phase=ps, shift_s=shift, durations_before=before,
                   durations_after=[float(p.duration) for p in phases], cycle_s=sum(before),
                   main_green_share_before=round(before[pm] / sum(before), 3),
                   main_green_share_after=round((before[pm] + shift) / sum(before), 3))
    except traci.exceptions.TraCIException as e:
        out["error"] = str(e)
    return out


def _apply_m2(con, departed, seed, m2):
    """M2 diversion signs. Each main_stubborn driver that has just entered and whose route goes through the
    roadworks edge follows the signs with probability M2_SHARE (decided by seed + vehicle id, so the same driver
    decides the same way every time the run is repeated). A driver who follows them gets a huge travel time for
    the roadworks edge in his own routing table and reroutes -> fastest route that avoids it."""
    for vid in departed:
        if _flow_of(vid) not in M2_FLOWS:
            continue
        try:
            if WORKS_EDGE not in con.vehicle.getRoute(vid):
                continue
            m2["candidates"] += 1
            if random.Random(f"{seed}-{vid}").random() >= M2_SHARE:
                continue
            con.vehicle.setAdaptedTraveltime(vid, WORKS_EDGE, M2_PENALTY)
            con.vehicle.rerouteTraveltime(vid, False)       # False: use this vehicle's own travel times
            if WORKS_EDGE in con.vehicle.getRoute(vid):
                m2["no_alternative"] += 1
            else:
                m2["diverted"] += 1
                m2["ids"].append(vid)
                con.vehicle.setColor(vid, (255, 0, 255, 255))   # magenta in sumo-gui
        except traci.exceptions.TraCIException:
            m2["errors"] += 1


# --------------------------------------------------------------------------- KPI 3 queue
def _halting(con, edges):
    veh, metres = 0, 0.0
    for e in edges:
        h = con.edge.getLastStepHaltingNumber(e)
        if h:
            veh += h
            metres += h * (con.edge.getLastStepLength(e) + QUEUE_GAP)
    return veh, metres


def _sample_queue(con, q, corr_edges, entry_flows, flows, net_edges=None):
    """One queue sample: stopped vehicles on the main corridor + main-road vehicles that cannot enter the network
    (their queue continues upstream, outside the modelled area); optionally the whole network."""
    veh, metres = _halting(con, corr_edges)
    backlog = [v for v in con.simulation.getPendingVehicles() if _flow_of(v) in entry_flows]
    q["corr_veh"].append(veh + len(backlog))
    q["corr_m"].append(metres + sum(flows[_flow_of(v)][1] for v in backlog))
    q["backlog_veh"].append(len(backlog))
    if net_edges is not None:
        nveh, nmetres = _halting(con, net_edges)
        q["net_veh"].append(nveh)
        q["net_m"].append(nmetres)


_APPROACH = {}


def _approach_links(con, tls_id, idx):
    """All link indices of tls_id that start on the same edge as link idx (the ambulance's approach).
    Turning only link idx green is not enough: the cars queued in front of the ambulance may be in another
    lane with another link index, which would stay red and keep the ambulance stuck."""
    key = (tls_id, idx)
    if key not in _APPROACH:
        links = con.trafficlight.getControlledLinks(tls_id)
        edge = links[idx][0][0].rsplit("_", 1)[0] if idx < len(links) and links[idx] else None
        _APPROACH[key] = sorted({idx} | {k for k, l in enumerate(links) if l and l[0][0].rsplit("_", 1)[0] == edge})
    return _APPROACH[key]


def _green_wave(con, vid, active_tls, restore_prog):
    """Green wave: < 400 m before the next traffic light, every lane of the ambulance's approach turns green."""
    try:
        nxt = con.vehicle.getNextTLS(vid)
    except traci.exceptions.TraCIException:
        return active_tls
    if not nxt:
        return _reset_tls(con, active_tls, restore_prog) if active_tls else ""
    tls_id, idx, dist, _ = nxt[0]
    if dist >= 400.0:
        return active_tls
    try:
        if active_tls and active_tls != tls_id:
            _reset_tls(con, active_tls, restore_prog)
        if tls_id not in restore_prog:       # remember the program to come back to ("online" = already forced)
            prog = con.trafficlight.getProgram(tls_id)
            restore_prog[tls_id] = prog if prog != "online" else "0"
        state = list(con.trafficlight.getRedYellowGreenState(tls_id))
        changed = False
        for k in _approach_links(con, tls_id, idx):     # green for EVERY lane of the ambulance's approach,
            if state[k] not in ("G", "g"):               # so the queue in front of it can clear in any lane
                state[k] = "G"
                changed = True
        if changed:
            con.trafficlight.setRedYellowGreenState(tls_id, "".join(state))
        return tls_id
    except traci.exceptions.TraCIException:
        return active_tls


def _read_statistics(path):
    out = {}
    try:
        root = ET.parse(path).getroot()
        v = root.find("vehicles")
        if v is not None:
            out.update({k: float(v.get(k, 0)) for k in ("loaded", "inserted", "running", "waiting")})
        tp = root.find("teleports")
        if tp is not None:
            out["teleports"] = float(tp.get("total", 0))
    except (OSError, ET.ParseError):
        pass
    return out


# --------------------------------------------------------------------------- tripinfo analysis
def analyse_tripinfo(path, amb_ids=()):
    """Per vehicle group: count, mean travel time, mean / total time loss, depart delay, CO2, fuel.
    Only vehicles that departed during the scenario hour are counted."""
    acc = {g: dict(n=0, unfinished=0, duration=0.0, timeLoss=0.0, waiting=0.0, departDelay=0.0,
                   routeLength=0.0, CO2_mg=0.0, fuel_mg=0.0) for g in GROUPS}
    for _, el in ET.iterparse(path, events=("end",)):
        if el.tag != "tripinfo":
            continue
        # count vehicles by the time they WANTED to leave (scheduled departure), not the time they managed
        # to enter: otherwise cars blocked at the entrance by a disruption would disappear from the results
        dep = float(el.get("depart", -1)) - float(el.get("departDelay", 0))
        if WARMUP_END <= dep < SCEN_END or el.get("id") in amb_ids:
            g = GROUP.get(el.get("vType"), "car")
            em = el.find("emissions")
            for key in (g, "all"):
                a = acc[key]
                a["n"] += 1
                a["unfinished"] += 1 if float(el.get("arrival", 0)) < 0 else 0
                a["duration"] += float(el.get("duration", 0))
                a["timeLoss"] += float(el.get("timeLoss", 0))
                a["waiting"] += float(el.get("waitingTime", 0))
                a["departDelay"] += float(el.get("departDelay", 0))
                a["routeLength"] += float(el.get("routeLength", 0))
                if em is not None:
                    a["CO2_mg"] += float(em.get("CO2_abs", 0))
                    a["fuel_mg"] += float(em.get("fuel_abs", 0))
        el.clear()
    res = {}
    for g, a in acc.items():
        n = a["n"]
        res[g] = dict(
            vehicles=n,
            unfinished=a["unfinished"],
            mean_travel_time_s=a["duration"] / n if n else None,
            mean_time_loss_s=a["timeLoss"] / n if n else None,
            total_time_loss_h=a["timeLoss"] / 3600.0,
            # TOTAL DELAY = waiting to enter the network + time lost inside it  -> use this for costs
            mean_total_delay_s=(a["timeLoss"] + a["departDelay"]) / n if n else None,
            total_delay_h=(a["timeLoss"] + a["departDelay"]) / 3600.0,
            mean_waiting_s=a["waiting"] / n if n else None,
            mean_depart_delay_s=a["departDelay"] / n if n else None,
            total_depart_delay_h=a["departDelay"] / 3600.0,
            total_km=a["routeLength"] / 1000.0,
            CO2_kg=a["CO2_mg"] / 1e6,
            fuel_kg=a["fuel_mg"] / 1e6)
    return res


# --------------------------------------------------------------------------- tables
RUN_FIELDS = ["vehicles", "unfinished", "mean_total_delay_s", "total_delay_h",
              "mean_travel_time_s", "mean_time_loss_s", "total_time_loss_h",
              "mean_depart_delay_s", "total_depart_delay_h", "total_km", "CO2_kg", "fuel_kg"]


TEXT_COLS = {"scenario", "run", "seed", "crash_edge", "amb_entry_edge", "mitigation", "param_hash", "common_hash",
             "model_version", "code_sha1", "sumo_version", "m1_tls"}


def flatten(info):
    row = dict(scenario=info["scenario"], run=info["run"], seed=info["seed"], mitigation=info.get("mitigation") or "",
               param_hash=info.get("param_hash", ""), common_hash=info.get("common_hash", ""),
               model_version=info.get("model_version", ""), code_sha1=info.get("code_sha1", ""),
               sumo_version=info.get("sumo_version") or "")
    qd = info.get("queue") or {}
    for key in ("corridor_veh", "corridor_m", "backlog_veh", "network_veh", "network_m"):
        for st in ("mean", "p95", "max"):
            row[f"queue_{key}_{st}"] = (qd.get(key) or {}).get(st)
    m1, m2 = info.get("m1") or {}, info.get("m2") or {}
    row.update(m1_tls=m1.get("tls", ""), m1_shift_s=m1.get("shift_s"),
               m2_candidates=m2.get("candidates"), m2_diverted=m2.get("diverted"))
    a = info.get("ambulance", {})
    row.update(amb_entry_wait_s=a.get("entry_wait"), amb_travel_time_s=a.get("travel_time"),
               amb_response_time_s=a.get("response_time"), amb_entry_edge=a.get("entry_edge"))
    c = info.get("crash")
    row.update(crash_edge=c["edge"] if c else "", crash_start_s=c["start"] if c else "",
               crash_duration_s=c["duration"] if c else "")
    st = info.get("statistics", {})
    row.update(teleports=st.get("teleports"), never_inserted=st.get("waiting"))
    for g in GROUPS:
        for k in RUN_FIELDS:
            row[f"{g}_{k}"] = info["metrics"].get(g, {}).get(k)
    return row


def summarise(rows):
    """mean, std and 95 % confidence interval of every numeric column per scenario."""
    out = []
    for sc in SCENARIOS:
        rs = [r for r in rows if r["scenario"] == sc]
        if not rs:
            continue
        for col in rs[0]:
            if col in TEXT_COLS:
                continue
            try:
                vals = [float(r[col]) for r in rs if r.get(col) not in (None, "")]
            except (TypeError, ValueError):
                continue
            if not vals:
                continue
            n = len(vals)
            m = sum(vals) / n
            sd = math.sqrt(sum((x - m) ** 2 for x in vals) / (n - 1)) if n > 1 else 0.0
            ci = 1.96 * sd / math.sqrt(n) if n > 1 else 0.0
            out.append(dict(scenario=sc, metric=col, runs=n, mean=round(m, 3), std=round(sd, 3),
                            ci95_low=round(m - ci, 3), ci95_high=round(m + ci, 3),
                            min=round(min(vals), 3), max=round(max(vals), 3)))
    return out


def write_tables():
    rows = []
    for sc in SCENARIOS:
        d = os.path.join(OUT, sc)
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if fn.startswith("run_") and fn.endswith(".json"):
                with open(os.path.join(d, fn), encoding="utf-8") as f:
                    rows.append(flatten(json.load(f)))
    if not rows:
        print("No finished runs found in", OUT)
        return
    rows.sort(key=lambda r: (list(SCENARIOS).index(r["scenario"]), r["run"]))
    with open(os.path.join(OUT, "mc_runs.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    summ = summarise(rows)
    with open(os.path.join(OUT, "mc_summary.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(summ[0]))
        w.writeheader()
        w.writerows(summ)
    with open(os.path.join(OUT, "mc_results.json"), "w", encoding="utf-8") as f:
        json.dump(dict(generated=time.strftime("%Y-%m-%d %H:%M"),
                       settings=dict(warmup_end=WARMUP_END, scenario_end=SCEN_END, warmup_scale=WARMUP_SCALE,
                                     teleport=TELEPORT, ambulance_depart=AMB_DEPART,
                                     crash_start=CRASH_START, crash_duration=CRASH_DURATION,
                                     m1_green_shift_s=M1_GREEN_SHIFT, m1_min_side_green_s=M1_MIN_SIDE_GREEN,
                                     m2_share=M2_SHARE, queue_dt_s=QUEUE_DT, model_version=MODEL_VERSION),
                       scenarios={k: v["label"] for k, v in SCENARIOS.items()},
                       runs=rows, summary=summ), f, indent=1)
    print(f"\nWrote {len(rows)} runs -> {os.path.join(OUT, 'mc_runs.csv')}")
    print(f"Comparison table      -> {os.path.join(OUT, 'mc_summary.csv')}")
    hashes = {r["common_hash"] for r in rows}
    if len(hashes) > 1 or "" in hashes:
        print("WARNING: the runs were made with different settings (older batch?). Paired comparisons need the same "
              "settings: run  python monte_carlo.py  again (outdated runs are redone automatically).")
    # short console table
    key = ["all_mean_total_delay_s", "all_total_delay_h", "amb_response_time_s", "all_CO2_kg", "never_inserted"]
    print(f"\n{'scenario':<14}" + "".join(f"{k:>24}" for k in key))
    for sc in SCENARIOS:
        if not any(r["scenario"] == sc for r in rows):
            continue
        line = f"{sc:<14}"
        for k in key:
            s = next((x for x in summ if x["scenario"] == sc and x["metric"] == k), None)
            line += f"{(str(s['mean']) + ' ±' + str(round(s['ci95_high'] - s['mean'], 1))) if s else '-':>24}"
        print(line)


# --------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="Monte Carlo runner for the Ilioupoli SUMO model")
    ap.add_argument("--runs", type=int, default=30, help="repetitions per scenario (default 30)")
    ap.add_argument("--scenarios", nargs="+", default=list(SCENARIOS), choices=list(SCENARIOS))
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) // 2),
                    help="SUMO instances in parallel")
    ap.add_argument("--single", nargs=2, metavar=("SCENARIO", "RUN"), help="run only one simulation")
    ap.add_argument("--gui", action="store_true", help="with --single: open sumo-gui")
    ap.add_argument("--tables", action="store_true", help="only rebuild the CSV / JSON tables")
    ap.add_argument("--force", action="store_true", help="re-run runs that are already finished")
    args = ap.parse_args()

    if args.tables:
        write_tables()
        return
    if args.single:
        if args.single[0] not in SCENARIOS:
            sys.exit(f"unknown scenario {args.single[0]}; choose one of {', '.join(SCENARIOS)}")
        info = run_single(args.single[0], int(args.single[1]), gui=args.gui)
        a = info["ambulance"]
        extra = ""
        if "m1" in info:
            m1 = info["m1"]
            extra = (f", M1 {m1.get('tls', '')[:24]} green {m1.get('durations_before')} -> {m1.get('durations_after')}"
                     if m1.get("applied") else f", M1 NOT applied: {m1.get('error')}")
        if "m2" in info:
            extra = f", M2 diverted {info['m2']['diverted']} of {info['m2']['candidates']}"
        q = info["queue"]["corridor_m"]
        print(f"{args.single[0]} run {args.single[1]}: ambulance response {a['response_time']} s, "
              f"crash {info.get('crash')}, mean time loss {info['metrics']['all']['mean_time_loss_s']}, "
              f"queue P95 {q['p95']} m{extra}")
        return

    current = {sc: param_hash(sc) for sc in args.scenarios}

    def finished(sc, r):
        """a run is only reused if it was made with exactly the current parameters (param_hash)"""
        p = os.path.join(OUT, sc, f"run_{r}.json")
        try:
            with open(p, encoding="utf-8") as f:
                return json.load(f).get("param_hash") == current[sc]
        except (OSError, ValueError):
            return False

    jobs = [(sc, r) for sc in args.scenarios for r in range(1, args.runs + 1) if args.force or not finished(sc, r)]
    stale = sum(1 for sc, r in jobs if os.path.exists(os.path.join(OUT, sc, f"run_{r}.json")))
    print(f"{len(jobs)} simulations to run, {args.jobs} in parallel  (finished runs with the same parameters are "
          f"skipped{f'; {stale} older runs with other parameters are redone' if stale else ''})")
    t0 = time.time()

    def launch(job):
        sc, r = job
        p = subprocess.run([sys.executable, os.path.abspath(__file__), "--single", sc, str(r)],
                           capture_output=True, text=True)
        return job, p.returncode, (p.stdout.strip().splitlines() or [""])[-1], p.stderr[-800:]

    done = 0
    with ThreadPoolExecutor(max_workers=args.jobs) as ex:
        for fut in as_completed([ex.submit(launch, j) for j in jobs]):
            (sc, r), code, last, err = fut.result()
            done += 1
            el = time.time() - t0
            eta = el / done * (len(jobs) - done)
            status = last if code == 0 else "FAILED: " + err.strip().splitlines()[-1] if err.strip() else "FAILED"
            print(f"[{done}/{len(jobs)}] {sc} run {r}  ({el/60:.1f} min, ~{eta/60:.0f} min left)  {status}")
    write_tables()


if __name__ == "__main__":
    main()

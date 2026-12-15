"""
excel_results.py  -  interactive Excel workbook of the framework results (KPI 1-8)
==================================================================================

Builds ilioupoli_results.xlsx from the files that kpis.py writes:
    framework_runs.csv   one row per Monte Carlo pair (scenario run i vs reference run i)
    kpi_summary.csv      physical KPIs per scenario
    costs_greece.json    unit values (low / central / high) and their sources

Every cost in the workbook is an Excel FORMULA of the simulated delays / CO2 and of the unit values on the
"Values" sheet. Choose low / central / high / custom there (or type your own numbers in the yellow cells) and
the matrix, the sensitivity table and the charts update by themselves - nothing has to be simulated again.

kpis.py calls this automatically at the end (it needs openpyxl:  pip install openpyxl).
    python excel_results.py                                   # output/mc -> output/mc/ilioupoli_results.xlsx
    python excel_results.py --mc results --out results/ilioupoli_results.xlsx
"""
import argparse
import csv
import json
import os
import time

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.worksheet.datavalidation import DataValidation

import kpis   # scenario / comparison definitions (one source of truth)

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = "Arial"
BLUE, GREEN, GREY_TXT, WHITE = "0000FF", "008000", "7F7F7F", "FFFFFF"
YELLOW = PatternFill("solid", fgColor="FFFF00")
HEAD = PatternFill("solid", fgColor="1F3864")
SUB = PatternFill("solid", fgColor="D9E1F2")
LIGHT = PatternFill("solid", fgColor="F2F2F2")
THIN = Side(style="thin", color="BFBFBF")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
EUR = '#,##0;(#,##0);-'
CASES = ["low", "central", "high", "custom"]

# unit value key in costs_greece.json, label, unit, number format, Excel name of the ACTIVE value
PARAMS = [
    ("vot_car_eur_per_person_h", "Value of time, car occupant", "EUR per person-hour", "0.00", "VOT_CAR"),
    ("occupancy_car", "Occupancy, passenger car", "persons per car", "0.00", "OCC_CAR"),
    ("vot_freight_eur_per_veh_h", "Value of time, freight truck", "EUR per truck-hour", "0.00", "VOT_FREIGHT"),
    ("co2_eur_per_t", "CO2 shadow price", "EUR per tonne CO2", "#,##0", "CO2_PRICE"),
    ("vot_bus_eur_per_person_h", "Value of time, bus passenger (supplementary)", "EUR per person-hour", "0.00",
     "VOT_BUS"),
    ("occupancy_bus", "Occupancy, bus (supplementary)", "persons per bus", "0", "OCC_BUS"),
]
SOURCE_OF = {"vot_bus_eur_per_person_h": "vot_bus_eur_per_person_h / occupancy_bus",
             "occupancy_bus": "vot_bus_eur_per_person_h / occupancy_bus"}

# Runs sheet: column letter, header, source field in framework_runs.csv (None = formula), number format, width
RUN_COLS = [
    ("A", "Comparison", "comparison", None, 34), ("B", "Framework ID", "framework_id", None, 10),
    ("C", "Scenario", "scenario", None, 15), ("D", "Reference", "reference", None, 11),
    ("E", "Disruption (for KPI 7-8)", "disruption", None, 13), ("F", "Run", "run", "0", 6),
    ("G", "Seed", "seed", "0", 7), ("H", "Method", "method", None, 14), ("I", "Same settings", "same_settings", None, 9),
    ("J", "dD cars [veh.h]", "dD_P_vh", "0.00", 10), ("K", "dD trucks [veh.h]", "dD_F_vh", "0.00", 10),
    ("L", "dD bus [veh.h]", "dD_bus_vh", "0.00", 10), ("M", "dD all [veh.h]", "dD_all_vh", "0.00", 10),
    ("N", "dCO2 [kg]", "dCO2_kg", "#,##0.0", 10), ("O", "dT [%]", "dT_pct", "0.0%", 9),
    ("P", "Mean travel time scenario [min]", "T_scenario_min", "0.00", 11),
    ("Q", "Mean travel time reference [min]", "T_reference_min", "0.00", 11),
    ("R", "Queue P95 scenario [m]", "queue_p95_m", "#,##0", 10),
    ("S", "Queue P95 reference [m]", "reference_queue_p95_m", "#,##0", 10),
    ("T", "C_P passenger delay [EUR]", None, EUR, 12), ("U", "C_F freight delay [EUR]", None, EUR, 12),
    ("V", "C_CO2 [EUR]", None, EUR, 11), ("W", "C_bus supplementary [EUR]", None, EUR, 12),
    ("X", "C_total selected [EUR]", None, EUR, 12), ("Y", "C_D disruption cost [EUR]", None, EUR, 12),
    ("Z", "Avoided cost C_D - C_M [EUR]", None, EUR, 12), ("AA", "R impact, this run [%]", None, "0.0%", 10),
]


def _font(bold=False, color="000000", size=10, italic=False):
    return Font(name=FONT, bold=bold, color=color, size=size, italic=italic)


def _num(v):
    try:
        return float(v) if v not in (None, "") else None
    except ValueError:
        return None


def _read_csv(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _title(ws, cell, text, size=14):
    ws[cell] = text
    ws[cell].font = _font(True, size=size)


def _header(ws, row, col, text, width=None):
    c = ws.cell(row=row, column=col, value=text)
    c.font = _font(True, WHITE)
    c.fill = HEAD
    c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
    c.border = BOX
    if width:
        ws.column_dimensions[get_column_letter(col)].width = width
    return c


def build(mc, costs_path, out=None, label=None):
    """write the workbook; returns its path"""
    runs_csv = os.path.join(mc, "framework_runs.csv")
    rows = _read_csv(runs_csv)
    summ = _read_csv(os.path.join(mc, "kpi_summary.csv")) if os.path.exists(os.path.join(mc, "kpi_summary.csv")) \
        else []
    with open(costs_path, encoding="utf-8") as f:
        costs = json.load(f)
    out = out or os.path.join(mc, "ilioupoli_results.xlsx")
    order = {(c["scenario"], c["ref"]): i for i, c in enumerate(kpis.COMPARISONS)}
    rows.sort(key=lambda r: (order.get((r["scenario"], r["reference"]), 99), int(r["run"])))
    present = [c for c in kpis.COMPARISONS if any(r["scenario"] == c["scenario"] and r["reference"] == c["ref"]
                                                    for r in rows)]
    last = len(rows) + 1                     # last data row on the Runs sheet

    wb = Workbook()
    ws_start = wb.active
    ws_start.title = "Start"
    ws_val = wb.create_sheet("Values")
    ws_mat = wb.create_sheet("Matrix")
    ws_ch = wb.create_sheet("Charts")
    ws_run = wb.create_sheet("Runs")
    ws_sc = wb.create_sheet("Scenarios")

    # ------------------------------------------------------------------ Values
    ws = ws_val
    _title(ws, "A1", "Unit values (EUR, %s prices) - choose a case or type your own numbers in the yellow cells"
           % costs.get("price_year", 2016))
    ws["A2"] = "Active case"
    ws["A2"].font = _font(True)
    ws["B2"] = "central"
    ws["B2"].font = _font(True, BLUE)
    ws["B2"].fill = YELLOW
    ws["B2"].border = BOX
    ws["C2"] = "<- choose low, central, high or custom (custom = the yellow column E)"
    ws["C2"].font = _font(italic=True, color=GREY_TXT)
    dv = DataValidation(type="list", formula1='"low,central,high,custom"', allow_blank=False)
    ws.add_data_validation(dv)
    dv.add("B2")
    for j, h in enumerate(["Parameter"] + CASES[:3] + ["custom (edit)", "active", "Unit", "Source"], start=1):
        _header(ws, 4, j, h)
    for j, name in enumerate(CASES, start=2):         # plain case names in row 4 for MATCH (hidden under header)
        ws.cell(row=4, column=j, value=name)
        ws.cell(row=4, column=j).font = _font(True, WHITE)
        ws.cell(row=4, column=j).fill = HEAD
    ws.cell(row=4, column=5).value = "custom"
    src = costs.get("sources", {})
    for i, (key, lab, unit, fmt, name) in enumerate(PARAMS):
        r = 5 + i
        ws.cell(row=r, column=1, value=lab).font = _font()
        for j, case in enumerate(["low", "central", "high"], start=2):
            c = ws.cell(row=r, column=j, value=costs["cases"][case][key])
            c.font = _font(color=BLUE)
            c.number_format = fmt
        c = ws.cell(row=r, column=5, value=costs["cases"]["central"][key])
        c.font = _font(color=BLUE)
        c.fill = YELLOW
        c.number_format = fmt
        c = ws.cell(row=r, column=6, value=f"=INDEX($B{r}:$E{r},MATCH($B$2,$B$4:$E$4,0))")
        c.font = _font(True)
        c.number_format = fmt
        ws.cell(row=r, column=7, value=unit).font = _font()
        s = src.get(SOURCE_OF.get(key, key), {})
        text = (s.get("source", "") + (" " + s.get("url", "") if s.get("url") else "")).strip()
        cs = ws.cell(row=r, column=8, value=text)
        cs.font = _font(size=8)
        cs.alignment = Alignment(wrap_text=True, vertical="top")
        if s.get("note"):
            cs.comment = Comment(s["note"], "kpis.py")
        for j in range(1, 9):
            ws.cell(row=r, column=j).border = BOX
            if j < 8:
                ws.cell(row=r, column=j).alignment = Alignment(vertical="center", wrap_text=(j == 1))
        ws.row_dimensions[r].height = 58
        wb.defined_names[name] = DefinedName(name, attr_text=f"Values!$F${r}")
    rb = 5 + len(PARAMS) + 1
    ws.cell(row=rb, column=1, value="Include bus passengers in the selected total (1 = yes, 0 = no)").font = _font(True)
    c = ws.cell(row=rb, column=2, value=1 if costs.get("include_bus_in_total") else 0)
    c.font = _font(True, BLUE)
    c.fill = YELLOW
    c.border = BOX
    dv2 = DataValidation(type="list", formula1='"0,1"', allow_blank=False)
    ws.add_data_validation(dv2)
    dv2.add(c.coordinate)
    ws.cell(row=rb, column=3, value="The partners' framework defines KPI 4 for passenger cars; bus occupancy has no "
            "Greek source, so buses are a separate line by default.").font = _font(italic=True, color=GREY_TXT)
    wb.defined_names["BUS_IN_TOTAL"] = DefinedName("BUS_IN_TOTAL", attr_text=f"Values!$B${rb}")
    ws.cell(row=rb + 2, column=1, value="Colours: blue = values from the sources · yellow = cells you may edit · "
            "black = formulas. Sources and notes for each value: column H (hover for notes) and costs_greece.json."
            ).font = _font(italic=True, color=GREY_TXT)
    for col, w in zip("ABCDEFGH", (44, 9, 9, 9, 13, 10, 20, 90)):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "B5"

    # ------------------------------------------------------------------ Runs
    ws = ws_run
    for j, (col, head, _, fmt, width) in enumerate(RUN_COLS, start=1):
        _header(ws, 1, j, head, width)
    ws.row_dimensions[1].height = 42
    rng = lambda col: f"${col}$2:${col}${last}"          # noqa: E731
    for i, r in enumerate(rows, start=2):
        for col, head, field, fmt, _ in RUN_COLS:
            if field is None:
                continue
            v = r.get(field, "")
            if field in ("run", "seed"):
                v = int(float(v))
            elif fmt is not None:
                v = _num(v)
                if v is not None and field == "dT_pct":
                    v = v / 100.0                       # percentages are stored as fractions
            c = ws[f"{col}{i}"]
            c.value = v if v != "" else None
            c.font = _font(color=BLUE if field not in ("comparison", "framework_id", "scenario", "reference",
                                                         "disruption", "method", "same_settings") else "000000")
            if fmt:
                c.number_format = fmt
        f = {
            "T": f"=J{i}*OCC_CAR*VOT_CAR",
            "U": f"=K{i}*VOT_FREIGHT",
            "V": f"=N{i}/1000*CO2_PRICE",
            "W": f"=L{i}*OCC_BUS*VOT_BUS",
            "X": f"=T{i}+U{i}+V{i}+IF(BUS_IN_TOTAL=1,W{i},0)",
            "Y": f'=IF($E{i}="","",SUMIFS({rng("X")},{rng("C")},$E{i},{rng("F")},$F{i},{rng("D")},$D{i}))',
            "Z": f'=IF($E{i}="","",Y{i}-X{i})',
            "AA": f'=IF($E{i}="","",IF(Y{i}>0,Z{i}/Y{i},"n/a"))',
        }
        for col, formula in f.items():
            c = ws[f"{col}{i}"]
            c.value = formula
            c.font = _font()
            c.number_format = next(x[3] for x in RUN_COLS if x[0] == col)
    ws.freeze_panes = "F2"
    ws.auto_filter.ref = f"A1:AA{last}"

    # ------------------------------------------------------------------ Matrix (partners' template)
    ws = ws_mat
    _title(ws, "A1", "Scenario assessment matrix - framework KPI 1-8 (mean over the Monte Carlo runs)")
    ws["A2"] = ("Costs follow the active unit values on the Values sheet. dD and costs are per hour of disruption "
                "(trips that wanted to depart in the scenario hour). '—' = no runs yet (e.g. M1/M2 before the new "
                "batch). 'reference' = the S0 baseline itself.")
    ws["A2"].font = _font(italic=True, color=GREY_TXT)
    ws.column_dimensions["A"].width = 52
    ws.column_dimensions["B"].width = 14
    for k in range(3, 8):
        ws.column_dimensions[get_column_letter(k)].width = 19

    MEAS = [  # label, unit, kind, Runs column, format
        ("Monte Carlo runs", "n", "n", None, "0"),
        ("KPI 1 · Additional vehicle delay dD (all vehicles)", "veh·h", "mean", "M", "0.0"),
        ("   95 % confidence interval ±", "veh·h", "ci", "M", "0.0"),
        ("   passenger cars dD_P", "veh·h", "mean", "J", "0.0"),
        ("   freight trucks dD_F", "veh·h", "mean", "K", "0.00"),
        ("Mean travel time", "min", "abs", ("P", "Q"), "0.00"),
        ("KPI 2 · Relative travel-time increase dT", "%", "mean", "O", "0.0%"),
        ("KPI 3 · Queue length P95 (main corridor incl. spill-back)", "m", "abs", ("R", "S"), "#,##0"),
        ("KPI 4 · Passenger delay cost C_P", "EUR", "mean", "T", EUR),
        ("KPI 5 · Freight delay cost C_F", "EUR", "mean", "U", EUR),
        ("KPI 6 · Additional CO2 cost C_CO2", "EUR", "mean", "V", EUR),
        ("Selected total cost C_P + C_F + C_CO2", "EUR", "mean", "X", EUR),
        ("   95 % confidence interval ±", "EUR", "ci", "X", EUR),
        ("KPI 7 · Impact reduction R = (C_D − C_M) / C_D", "%", "R", None, "0.0%"),
        ("KPI 8 · Residual impact C_M", "EUR", "mit", "X", EUR),
        ("   avoided cost C_D − C_M", "EUR", "mit", "Z", EUR),
        ("Bus passenger delay cost (supplementary, not in total)", "EUR", "mean", "W", EUR),
    ]
    r0 = 4
    for key, title, ref, cols in kpis.MATRICES:
        cols = [c for c in cols if c == ref or any(p["scenario"] == c and p["ref"] == ref for p in kpis.COMPARISONS)]
        ws.cell(row=r0, column=1, value=title).font = _font(True, size=12)
        _header(ws, r0 + 1, 1, "Measure")
        _header(ws, r0 + 1, 2, "Unit")
        idrow, refrow = r0 + 2, r0 + 3
        ws.cell(row=idrow, column=1, value="scenario").font = _font(italic=True, color=GREY_TXT, size=8)
        ws.cell(row=refrow, column=1, value="reference").font = _font(italic=True, color=GREY_TXT, size=8)
        for j, sc in enumerate(cols, start=3):
            cp = next((p for p in kpis.COMPARISONS if p["scenario"] == sc and p["ref"] == ref), None)
            _header(ws, r0 + 1, j, "S0 baseline" if sc == ref else f"{cp['fw']} {cp['label']}")
            ws.cell(row=idrow, column=j, value=sc).font = _font(color=GREY_TXT, size=8)
            ws.cell(row=refrow, column=j, value=ref).font = _font(color=GREY_TXT, size=8)
        ws.row_dimensions[r0 + 1].height = 30
        nrow = refrow + 1                                     # the "Monte Carlo runs" row
        for m, (lab, unit, kind, col, fmt) in enumerate(MEAS):
            rr = refrow + 1 + m
            ws.cell(row=rr, column=1, value=lab).font = _font(bold=lab.startswith("Selected"))
            ws.cell(row=rr, column=2, value=unit).font = _font(color=GREY_TXT)
            for j, sc in enumerate(cols, start=3):
                L = get_column_letter(j)
                cp = next((p for p in kpis.COMPARISONS if p["scenario"] == sc and p["ref"] == ref), {})
                cond = f"Runs!$C$2:$C${last},{L}${idrow},Runs!$D$2:$D${last},{L}${refrow}"
                n = f"{L}${nrow}"
                is_ref = sc == ref
                if kind == "n":
                    v = "reference" if is_ref else f"=COUNTIFS({cond})"
                elif kind == "abs":
                    sc_col, ref_col = col
                    v = (f'=IFERROR(AVERAGEIFS(Runs!${ref_col}$2:${ref_col}${last},Runs!$D$2:$D${last},'
                         f'{L}${refrow}),"—")' if is_ref else
                         f'=IFERROR(AVERAGEIFS(Runs!${sc_col}$2:${sc_col}${last},{cond}),"—")')
                elif is_ref:
                    v = "n/a" if kind in ("R", "mit") else ("" if kind == "ci" else "reference")
                elif kind == "mean":
                    v = f'=IFERROR(AVERAGEIFS(Runs!${col}$2:${col}${last},{cond}),"—")'
                elif kind == "ci":
                    mean_cell = f"{L}{rr - 1}"
                    v = (f'=IFERROR(TINV(0.05,{n}-1)*SQRT(SUMPRODUCT((Runs!$C$2:$C${last}={L}${idrow})'
                         f'*(Runs!$D$2:$D${last}={L}${refrow})*(Runs!${col}$2:${col}${last}-{mean_cell})^2)'
                         f'/({n}-1))/SQRT({n}),"—")')
                elif kind == "R":
                    if not cp.get("disruption"):
                        v = "n/a"
                    else:
                        sy = f"SUMIFS(Runs!$Y$2:$Y${last},{cond})"
                        sz = f"SUMIFS(Runs!$Z$2:$Z${last},{cond})"
                        v = f'=IF({n}=0,"—",IF({sy}>0,{sz}/{sy},"n/a (C_D ≤ 0)"))'
                elif kind == "mit":
                    v = (f'=IF({n}=0,"—",AVERAGEIFS(Runs!${col}$2:${col}${last},{cond}))'
                         if cp.get("disruption") else "n/a")
                c = ws.cell(row=rr, column=j, value=v)
                c.number_format = fmt
                c.alignment = Alignment(horizontal="right")
                c.font = _font(bold=lab.startswith("Selected"), italic=isinstance(v, str) and not v.startswith("="),
                               color=GREY_TXT if isinstance(v, str) and not v.startswith("=") else "000000")
                c.border = BOX
                if lab.startswith("Selected"):
                    c.fill = SUB
            if lab.startswith("Selected"):
                ws.cell(row=rr, column=1).fill = SUB
                ws.cell(row=rr, column=2).fill = SUB
        if key == "normal":
            ws.cell(row=refrow + len(MEAS) + 1, column=1,
                    value="S3 compares S0B with S0A: different vehicles, so it is not matched trip by trip (dD = "
                          "change in total delay; CO2 = change per trip x trips).").font = \
                _font(italic=True, color=GREY_TXT, size=8)
        r0 = refrow + len(MEAS) + 3

    # sensitivity: selected total cost under each unit-value case (costs are linear in the unit values)
    ws.cell(row=r0, column=1, value="Selected total cost by unit-value case (EUR per hour of disruption)").font = \
        _font(True, size=12)
    for j, h in enumerate(["Comparison", "Scenario", "Reference", "low", "central", "high", "custom", "active"],
                          start=1):
        _header(ws, r0 + 1, j, h)
    ws.column_dimensions["H"].width = 12
    for i, cp in enumerate(present):
        rr = r0 + 2 + i
        ws.cell(row=rr, column=1, value=f"{cp['fw']} {cp['label']} ({cp['demand']})").font = _font()
        ws.cell(row=rr, column=2, value=cp["scenario"]).font = _font(color=GREY_TXT, size=8)
        ws.cell(row=rr, column=3, value=cp["ref"]).font = _font(color=GREY_TXT, size=8)
        cond = f"Runs!$C$2:$C${last},$B{rr},Runs!$D$2:$D${last},$C{rr}"
        avg = lambda col: f"AVERAGEIFS(Runs!${col}$2:${col}${last},{cond})"     # noqa: E731
        for j, vc in enumerate("BCDEF", start=4):       # Values columns: low, central, high, custom, active
            fm = (f'=IFERROR({avg("J")}*Values!${vc}$6*Values!${vc}$5+{avg("K")}*Values!${vc}$7'
                  f'+{avg("N")}/1000*Values!${vc}$8+IF(BUS_IN_TOTAL=1,{avg("L")}*Values!${vc}$10*Values!${vc}$9,0),'
                  f'"—")')
            c = ws.cell(row=rr, column=j, value=fm)
            c.number_format = EUR
            c.font = _font(bold=(vc == "F"))
            c.border = BOX
    ws.freeze_panes = "C4"

    # ------------------------------------------------------------------ Charts
    ws = ws_ch
    _title(ws, "A1", "Charts - update with the active unit values (sheet Values)")
    heads = ["Comparison", "dD all [veh·h]", "C_P passengers [EUR]", "C_F freight [EUR]", "C_CO2 [EUR]",
             "C_total [EUR]"]
    for j, h in enumerate(heads, start=1):
        _header(ws, 3, j, h, 26 if j == 1 else 14)
    for i, cp in enumerate(present):
        rr = 4 + i
        short = {"S1": "crash", "S2": "roadworks", "S3": "+30 % demand", "S2+M1": "M1 retiming",
                 "S2+M2": "M2 diversion"}.get(cp["fw"], cp["label"])
        dem = "" if cp["fw"] == "S3" else (" 70 %" if cp["ref"] == "S0A" else " 91 %")
        ws.cell(row=rr, column=1, value=f"{cp['fw']} {short}{dem}").font = _font()
        cond = f'Runs!$C$2:$C${last},"{cp["scenario"]}",Runs!$D$2:$D${last},"{cp["ref"]}"'
        for j, col in enumerate("MTUVX", start=2):
            c = ws.cell(row=rr, column=j, value=f"=IFERROR(AVERAGEIFS(Runs!${col}$2:${col}${last},{cond}),0)")
            c.number_format = "0.0" if col == "M" else EUR
            c.font = _font()
            c.border = BOX
    n_cp = len(present)
    if n_cp:
        cats = Reference(ws, min_col=1, min_row=4, max_row=3 + n_cp)
        ch = BarChart()
        ch.type = "col"
        ch.grouping = "stacked"
        ch.overlap = 100
        ch.title = "Selected socio-economic cost per hour of disruption (EUR)"
        ch.y_axis.title = "EUR"
        ch.add_data(Reference(ws, min_col=3, max_col=5, min_row=3, max_row=3 + n_cp), titles_from_data=True)
        ch.set_categories(cats)
        ch.height, ch.width = 9, 22
        ch2 = BarChart()
        ch2.type = "col"
        ch2.title = "Additional vehicle delay dD (veh·h per hour of disruption)"
        ch2.y_axis.title = "veh·h"
        ch2.add_data(Reference(ws, min_col=2, max_col=2, min_row=3, max_row=3 + n_cp), titles_from_data=True)
        ch2.set_categories(cats)
        ch2.height, ch2.width = 9, 22
        ch2.legend = None
        for c in (ch, ch2):
            c.roundedCorners = False
            c.x_axis.delete = False
            c.y_axis.delete = False
            if c.legend is not None:
                c.legend.overlay = False
                c.legend.position = "b"
        ws.add_chart(ch, f"A{6 + n_cp}")
        ws.add_chart(ch2, f"A{26 + n_cp}")

    # ------------------------------------------------------------------ Scenarios (physical KPIs, static)
    ws = ws_sc
    _title(ws, "A1", "Physical KPIs per scenario (mean over the runs; data from kpis.py, no formulas)")
    KP = [("all_vehicles", "Vehicles in the scenario hour", "veh", "#,##0"),
          ("all_mean_delay_s", "Mean delay per vehicle (timeLoss + departDelay)", "s", "0.0"),
          ("all_delay_vh", "Total delay", "veh·h", "0.0"),
          ("all_vkt_km", "Vehicle-kilometres", "km", "#,##0"),
          ("all_CO2_kg", "CO2", "kg", "#,##0"), ("all_NOx_kg", "NOx", "kg", "0.00"),
          ("all_fuel_kg", "Fuel", "kg", "#,##0"),
          ("main_tt_mean_s", "Main corridor travel time, mean", "s", "0"),
          ("main_tt_p95_s", "Main corridor travel time, P95", "s", "0"),
          ("main_buffer_index", "Main corridor buffer index", "-", "0.00"),
          ("ambulance_response_s", "Ambulance response time", "s", "0"),
          ("queue_corridor_m_p95", "Queue P95, corridor incl. spill-back", "m", "#,##0"),
          ("teleports", "Teleports", "n", "0.0"), ("m2_diverted", "M2: drivers diverted", "veh", "0")]
    scen = [s for s in kpis.SCENARIOS if any(x["scenario"] == s for x in summ)]
    by = {(x["scenario"], x["kpi"]): x for x in summ}
    for block, (what, title) in enumerate((("mean", "Mean"), ("ci", "95 % confidence interval ±"))):
        top = 3 + block * (len(KP) + 4)
        ws.cell(row=top, column=1, value=title).font = _font(True, size=12)
        _header(ws, top + 1, 1, "KPI", 46)
        _header(ws, top + 1, 2, "Unit", 7)
        for j, s in enumerate(scen, start=3):
            _header(ws, top + 1, j, s, 14)
        for i, (k, lab, unit, fmt) in enumerate(KP):
            rr = top + 2 + i
            ws.cell(row=rr, column=1, value=lab).font = _font()
            ws.cell(row=rr, column=2, value=unit).font = _font(color=GREY_TXT)
            for j, s in enumerate(scen, start=3):
                x = by.get((s, k))
                v = None
                if x:
                    v = _num(x["mean"]) if what == "mean" else (
                        (_num(x["ci95_high"]) - _num(x["ci95_low"])) / 2 if _num(x["ci95_high"]) is not None else None)
                c = ws.cell(row=rr, column=j, value=v if v is not None else "—")
                c.number_format = fmt
                c.font = _font(color=BLUE if v is not None else GREY_TXT)
                c.border = BOX
    ws.freeze_panes = "C3"

    # ------------------------------------------------------------------ Start
    ws = ws_start
    _title(ws, "A1", "Ilioupoli simulation - socio-economic results (framework KPI 1-8)", 16)
    lines = [
        ("Batch", label or os.path.basename(os.path.normpath(mc))),
        ("Generated", time.strftime("%Y-%m-%d %H:%M") + " by excel_results.py from framework_runs.csv "
                                                        "(kpis.py) and " + os.path.basename(costs_path)),
        ("Data source", kpis.DATA_SOURCE),
        ("Population", kpis.POPULATION),
        ("Horizon", kpis.HORIZON),
        ("Valuation", f"EUR, {costs.get('price_year', 2016)} prices; unit values and sources on the Values sheet"),
        ("", ""),
        ("How to use", "1. Values: choose low / central / high / custom in the yellow cell B2, or type your own "
                       "numbers in the yellow column E and choose 'custom'."),
        ("", "2. Matrix: the partners' scenario assessment matrix (KPI 1-8) and a sensitivity table; it updates "
             "by itself."),
        ("", "3. Charts: costs and delay per comparison, updated with the active unit values."),
        ("", "4. Runs: every Monte Carlo pair (scenario run i vs reference run i) - filter and sort as you like; "
             "the costs here are formulas too."),
        ("", "5. Scenarios: physical KPIs per scenario (delay, CO2, fuel, corridor reliability, ambulance, queue)."),
        ("", ""),
        ("Colours", "blue = numbers from the simulation or from the sources · yellow = cells you may edit · "
                    "black = formulas"),
        ("Note", "'—' means no runs yet (for example the M1 / M2 columns before the new Monte Carlo batch). "
                 "Regenerate this file with:  python kpis.py"),
        ("Code", "https://github.com/nickosxanthopoulos/foltin"),
    ]
    for i, (a, b) in enumerate(lines, start=3):
        ws.cell(row=i, column=1, value=a).font = _font(True)
        c = ws.cell(row=i, column=2, value=b)
        c.font = _font()
        c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.column_dimensions["A"].width = 14
    ws.column_dimensions["B"].width = 120
    for i in range(3, 3 + len(lines)):
        ws.row_dimensions[i].height = 28

    wb.save(out)
    return out


def main():
    ap = argparse.ArgumentParser(description="interactive Excel workbook of the framework results")
    ap.add_argument("--mc", default=os.path.join(HERE, "output", "mc"), help="folder with framework_runs.csv")
    ap.add_argument("--costs", default=os.path.join(HERE, "costs_greece.json"))
    ap.add_argument("--out", help="output file (default <mc>/ilioupoli_results.xlsx)")
    ap.add_argument("--label", help="name of the batch shown on the Start sheet")
    a = ap.parse_args()
    print("wrote", build(os.path.abspath(a.mc), a.costs, a.out, a.label))


if __name__ == "__main__":
    main()

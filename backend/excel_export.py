import os
import tempfile
from datetime import datetime

from openpyxl import Workbook
from openpyxl.chart import BarChart, PieChart, Reference
from openpyxl.formatting.rule import CellIsRule, ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from agents import aggregate

COLUMNS = ["Priority", "Consumer", "Provider", "errorDescription", "errorReason", "Source", "Error Status",
           "Error status reason", "pnr", "Count", "DepStationCode", "Route To", "Recommended Action", "Last Seen"]
HEAD = PatternFill("solid", fgColor="111111")
HFONT = Font(bold=True, color="FFFFFF", name="Arial", size=10)
BODY = Font(name="Arial", size=10)
THIN = Border(bottom=Side(style="thin", color="DDDDDD"))
PFILL = {"P1": "FF4D4F", "P2": "FFA940", "P3": "FADB14", "P4": "73D13D"}


def _header(ws, cols, row=1):
    for i, c in enumerate(cols, 1):
        cell = ws.cell(row=row, column=i, value=c)
        cell.fill, cell.font = HEAD, HFONT
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    ws.row_dimensions[row].height = 22


def _widths(ws, widths):
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w


def _prio_rules(ws, rng):
    for p, color in PFILL.items():
        ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=[f'"{p}"'],
                                                      fill=PatternFill("solid", fgColor=color), font=Font(bold=True)))


def build_workbook(incidents, summary, path):
    incs = list(incidents)
    wb = Workbook()

    ws = wb.active
    ws.title = "Priority View"
    rows = aggregate(incs)
    _header(ws, COLUMNS)
    for r in rows:
        ws.append([r.get(c, "") for c in COLUMNS])
    n = len(rows) + 1
    for row in ws.iter_rows(min_row=2, max_row=n):
        for c in row:
            c.font, c.border = BODY, THIN
    _prio_rules(ws, f"A2:A{max(n, 2)}")
    ws.conditional_formatting.add(f"J2:J{max(n, 2)}", ColorScaleRule(start_type="min", start_color="FFFFFF",
                                                                     end_type="max", end_color="F8696B"))
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(COLUMNS))}{n}"
    _widths(ws, [9, 10, 10, 24, 30, 10, 16, 60, 10, 8, 14, 20, 55, 24])

    lv = wb.create_sheet("Live View")
    lv["A1"] = "SkyTeam LogOps – Live Error Snapshot"
    lv["A1"].font = Font(bold=True, size=16, name="Arial")
    lv["A2"] = f"Snapshot at {datetime.now():%Y-%m-%d %H:%M:%S} · auto-refreshed by backend · live stream in web UI"
    lv["A2"].font = Font(italic=True, color="666666", name="Arial")
    lv["A4"], lv["B4"] = "Metric", "Value"
    _header(lv, ["Metric", "Value"], 4)
    last = n
    metrics = [
        ("Total errors", f"=SUM('Priority View'!J2:J{last})"),
        ("P1 errors", f"=SUMIFS('Priority View'!J2:J{last},'Priority View'!A2:A{last},\"P1\")"),
        ("P2 errors", f"=SUMIFS('Priority View'!J2:J{last},'Priority View'!A2:A{last},\"P2\")"),
        ("Unique PNRs impacted", summary["kpis"]["pnrs"]),
        ("Airports impacted", summary["kpis"]["airports"]),
        ("Providers impacted", summary["kpis"]["providers"]),
        ("Actionable %", summary["kpis"]["actionable"] / 100),
    ]
    for i, (m, v) in enumerate(metrics, 5):
        lv.cell(row=i, column=1, value=m).font = BODY
        c = lv.cell(row=i, column=2, value=v)
        c.font = Font(bold=True, name="Arial", color="0000FF" if not str(v).startswith("=") else "000000")
        if m == "Actionable %":
            c.number_format = "0%"
    srow = 5 + len(metrics) + 1
    _header(lv, ["Error Status", "Count"], srow)
    statuses = ["Business Error", "Validate Error", "Internal Error", "Technical Error"]
    for j, s in enumerate(statuses, srow + 1):
        lv.cell(row=j, column=1, value=s).font = BODY
        lv.cell(row=j, column=2, value=f"=SUMIFS('Priority View'!J2:J{last},'Priority View'!G2:G{last},A{j})").font = BODY
    pie = PieChart()
    pie.title = "Errors by status"
    pie.add_data(Reference(lv, min_col=2, min_row=srow, max_row=srow + 4), titles_from_data=True)
    pie.set_categories(Reference(lv, min_col=1, min_row=srow + 1, max_row=srow + 4))
    pie.height, pie.width = 7.5, 11
    lv.add_chart(pie, "D4")
    prow = srow + 7
    _header(lv, ["Priority", "Count"], prow)
    for j, p in enumerate(["P1", "P2", "P3", "P4"], prow + 1):
        lv.cell(row=j, column=1, value=p).font = BODY
        lv.cell(row=j, column=2, value=f"=SUMIFS('Priority View'!J2:J{last},'Priority View'!A2:A{last},A{j})").font = BODY
    _prio_rules(lv, f"A{prow + 1}:A{prow + 4}")
    arow = prow + 7
    lv.cell(row=arow - 1, column=1, value="Anomaly alerts (Anomaly Watch Agent)").font = Font(bold=True, name="Arial")
    _header(lv, ["Provider", "Status", "Last 2 min", "Baseline", "Message"], arow)
    for j, a in enumerate(summary.get("alerts", []) or [{"message": "No active spikes"}], arow + 1):
        for k, key in enumerate(["provider", "status", "last2min", "baseline2min", "message"], 1):
            lv.cell(row=j, column=k, value=a.get(key, "")).font = BODY
    _widths(lv, [30, 14, 12, 12, 70])

    wa = wb.create_sheet("By Airline")
    cols = ["Provider", "Airline", "SkyTeam", "Total", "P1", "Business Error", "Validate Error", "Internal Error", "Technical Error"]
    _header(wa, cols)
    for p in summary["byProvider"]:
        wa.append([p["code"], p["name"], "Yes" if p["skyteam"] else "No", p["count"], p["p1"]] +
                  [p.get(s, 0) for s in cols[5:]])
    na = len(summary["byProvider"]) + 1
    _widths(wa, [10, 26, 9, 8, 6, 15, 15, 15, 15])
    if na > 1:
        ch = BarChart()
        ch.type, ch.grouping, ch.overlap = "col", "stacked", 100
        ch.title = "Errors by provider airline"
        ch.add_data(Reference(wa, min_col=6, max_col=9, min_row=1, max_row=min(na, 16)), titles_from_data=True)
        ch.set_categories(Reference(wa, min_col=1, min_row=2, max_row=min(na, 16)))
        ch.height, ch.width = 9, 20
        wa.add_chart(ch, "K2")
    mrow = na + 3
    wa.cell(row=mrow, column=1, value="Consumer × Provider matrix").font = Font(bold=True, name="Arial")
    cons = sorted({p["consumer"] for p in summary["pairs"]})
    provs = [p["code"] for p in summary["byProvider"]]
    pm = {(p["consumer"], p["provider"]): p["count"] for p in summary["pairs"]}
    _header(wa, ["Consumer \\ Provider"] + provs, mrow + 1)
    for i, c in enumerate(cons, mrow + 2):
        wa.cell(row=i, column=1, value=c).font = Font(bold=True, name="Arial")
        for j, p in enumerate(provs, 2):
            wa.cell(row=i, column=j, value=pm.get((c, p), 0)).font = BODY
    if cons and provs:
        wa.conditional_formatting.add(
            f"B{mrow + 2}:{get_column_letter(len(provs) + 1)}{mrow + 1 + len(cons)}",
            ColorScaleRule(start_type="min", start_color="FFFFFF", end_type="max", end_color="7C3AED"))

    wp = wb.create_sheet("By Airport")
    _header(wp, ["Airport", "City", "Latitude", "Longitude", "Errors", "P1", "Top Error Status"])
    for a in summary["byAirport"]:
        wp.append([a["code"], a["city"], a["lat"], a["lon"], a["count"], a["p1"], a["top"]])
    np_ = len(summary["byAirport"]) + 1
    _widths(wp, [9, 22, 10, 10, 8, 6, 18])
    if np_ > 1:
        ch = BarChart()
        ch.type = "bar"
        ch.title = "Top airports by errors"
        ch.add_data(Reference(wp, min_col=5, min_row=1, max_row=min(np_, 16)), titles_from_data=True)
        ch.set_categories(Reference(wp, min_col=1, min_row=2, max_row=min(np_, 16)))
        ch.height, ch.width = 10, 16
        wp.add_chart(ch, "I2")

    wi = wb.create_sheet("All Incidents")
    icol = ["Timestamp", "Priority", "Consumer", "Provider", "Operation", "errorDescription", "errorReason", "Source",
            "Error Status", "Error status reason", "pnr", "DepStationCode", "Route To", "Confidence", "Agent",
            "backendResponseTime", "hubResponseTime", "Trace", "Session"]
    _header(wi, icol)
    for i in incs[-20000:]:
        wi.append([i.get(c) for c in icol])
    _prio_rules(wi, f"B2:B{len(incs) + 1}")
    wi.freeze_panes = "A2"
    wi.auto_filter.ref = f"A1:{get_column_letter(len(icol))}{min(len(incs), 20000) + 1}"
    _widths(wi, [24, 8, 9, 9, 16, 22, 28, 9, 15, 55, 9, 13, 20, 10, 26, 12, 12, 16, 14])

    wl = wb.create_sheet("Legend")
    wl.append(["Priority", "Meaning"])
    _header(wl, ["Priority", "Meaning"])
    for p, m in [("P1", "Outage / hub crash / latency > 10000 – fix now"),
                 ("P2", "Integration defect (mapping, non-specific provider error) – fix this sprint"),
                 ("P3", "Consumer data quality gap – backlog"),
                 ("P4", "Expected business rule (departed, closed) – UX messaging only"),
                 ("↑", "Signatures with ≥20 hits are auto-escalated one level in the UI")]:
        wl.append([p, m])
    _prio_rules(wl, "A2:A5")
    _widths(wl, [10, 80])

    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(suffix=".xlsx", dir=d)
    os.close(fd)
    wb.save(tmp)
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)
    return path

import itertools
import json
import time
from collections import Counter, defaultdict, deque
from datetime import datetime

import llm
from reference import AIRLINES, AIRPORTS, PRIORITY_RANK, airline_name

VALID_GENDERS = {"male", "female", "m", "f", "x", "unspecified", "undisclosed"}
_id = itertools.count(1)


class Agent:
    def __init__(self, key, name, role):
        self.key, self.name, self.role = key, name, role
        self.processed = 0
        self.last_action = "Waiting for logs"
        self.status = "idle"
        self.updated = time.time()

    def log(self, msg):
        self.processed += 1
        self.last_action = msg
        self.status = "active"
        self.updated = time.time()

    def view(self):
        st = self.status if time.time() - self.updated < 10 else "idle"
        return {"key": self.key, "name": self.name, "role": self.role, "processed": self.processed,
                "lastAction": self.last_action, "status": st}


class ClassifierAgent(Agent):
    def __init__(self):
        super().__init__("classifier", "Classifier Agent", "Segregates each error into Business / Validate / Internal / Technical")

    def run(self, err, tx):
        d = (err.get("errorDescription") or "").lower()
        r = (err.get("errorReason") or "").lower()
        src = (err.get("Source") or "")
        if "time out" in d or "timeout" in d or tx["timings"]:
            status, conf = "Technical Error", 0.97
        elif src.lower() == "internal":
            status, conf = "Internal Error", 0.95
        elif "mandatory" in d or "invalid" in d or "missing" in r or "invalid" in r:
            status, conf = "Validate Error", 0.94
        elif src == tx["provider"] or "business" in d or "unspecified" in d or "unidentified" in d:
            status, conf = "Business Error", 0.9
        else:
            status, conf = "Business Error", 0.55
        self.log(f"{tx['consumer']}→{tx['provider']} {err.get('errorReason')} ⇒ {status}")
        return status, conf


class PayloadValidatorAgent(Agent):
    def __init__(self):
        super().__init__("validator", "Payload Validator Agent", "Inspects request payloads to confirm or refute validation errors")

    def run(self, err, tx):
        reason = (err.get("errorReason") or "").lower()
        req = tx["requests"].get(err["op"]) or {}
        docs = []
        if isinstance(req, dict):
            for k in ("passport", "idCard", "visa"):
                if isinstance(req.get(k), list):
                    docs += req[k]
        if "birthdate" in reason:
            if any(x.get("birthDate") for x in docs):
                self.log(f"{tx['pnr']}: birthDate present in request but rejected → mapping defect")
                return ("False validation – birthDate IS present in request; provider/hub field mapping defect",
                        "P2", "Provider Integration", "Fix birthDate field mapping in provider adapter; replay failed PNRs", 0.93)
            self.log(f"{tx['pnr']}: birthDate absent in request → consumer data gap")
            return ("Consumer sent passport without birthDate – client-side form validation gap",
                    "P3", "Consumer App", "Make birthDate mandatory in consumer UI/API before updateInfo", 0.95)
        if "gender" in reason:
            g = next((x.get("gender") for x in docs if "gender" in x), None)
            if g is not None and str(g).lower() not in VALID_GENDERS:
                self.log(f"{tx['pnr']}: gender '{g}' malformed")
                return (f"Malformed gender value '{g}' – masking/encoding issue at consumer",
                        "P3", "Consumer App", "Check PII masking & gender enum mapping (M/F/X) in consumer channel", 0.92)
            return ("Gender rejected though value looks valid – enum mismatch with provider",
                    "P2", "Provider Integration", "Align gender enum between consumer and provider", 0.75)
        if "expired" in reason:
            exp = next((x.get("expirationDate") for x in docs if x.get("expirationDate")), "")
            if exp and exp < datetime.now().strftime("%Y-%m-%d"):
                self.log(f"{tx['pnr']}: passport expired {exp}")
                return (f"Passport genuinely expired ({exp}) – passenger action required",
                        "P4", "Passenger / Agent", "Prompt passenger to update travel document", 0.96)
            return ("Expiry rejected but date is valid – date format/timezone defect",
                    "P2", "Provider Integration", "Check date parsing in provider adapter", 0.8)
        self.log(f"{tx['pnr']}: generic validation {reason}")
        return (f"Validation failed: {err.get('errorReason')}", "P3", "Consumer App",
                "Review request payload against provider schema", 0.6)


class BusinessRuleAgent(Agent):
    def __init__(self):
        super().__init__("business", "Business Rule Agent", "Explains airline business-rule rejections and spots non-specific provider errors")

    def run(self, err, tx):
        r = (err.get("errorReason") or "").lower()
        d = (err.get("errorDescription") or "").lower()
        trip = err.get("tripInfo") or {}
        if "departed" in r:
            etd = trip.get("estimatedDepartureTime", "")
            self.log(f"{tx['pnr']}: segment departed {etd}")
            return ("Flight already departed before check-in attempt – expected business rule",
                    "P4", "No action / UX", "Show clear 'flight departed' message; offer rebooking", 0.95)
        if "closed" in r:
            self.log(f"{tx['pnr']}: check-in window closed")
            return ("Check-in window closed – expected business rule", "P4", "No action / UX",
                    "Show check-in cut-off time earlier in journey", 0.93)
        if "pnr not found" in r or "ticket not issued" in r:
            self.log(f"{tx['pnr']}: booking/ticket data issue")
            return (f"Booking data issue: {err.get('errorReason')}", "P3", "Provider PSS",
                    "Verify PNR sync / ticketing between consumer and provider", 0.85)
        if "already checked" in r:
            self.log(f"{tx['pnr']}: duplicate check-in")
            return ("Duplicate check-in attempt", "P4", "No action / UX", "Return existing boarding pass", 0.9)
        if "not eligible" in r:
            self.log(f"{tx['pnr']}: segment not eligible")
            return ("Segment not eligible for online check-in", "P4", "No action / UX", "Redirect to airport check-in", 0.88)
        if "unspecified" in d or "unidentified" in d or "unknown" in r or "unspecified" in r:
            self.log(f"{tx['provider']}: non-specific provider error on {err['op']}")
            return (f"Non-specific error from provider {tx['provider']} on {err['op']} – error code mapping missing",
                    "P2", "Provider PSS", "Ask provider to return specific error codes; add mapping in hub", 0.86)
        self.log(f"{tx['pnr']}: unclassified business error")
        return (f"Business rejection: {err.get('errorReason')}", "P3", "Provider PSS", "Review with provider", 0.6)


class PerformanceAgent(Agent):
    def __init__(self):
        super().__init__("performance", "Performance Agent", "Finds the slow leg (provider backend vs SkyTeam hub) on timeouts")

    def run(self, err, tx):
        b = tx["timings"].get("backendResponseTime")
        h = tx["timings"].get("hubResponseTime")
        if b is None and h is None:
            self.log(f"{tx['consumer']}→{tx['provider']}: timeout without timings")
            return ("API time out – no latency breakdown logged", "P2", "Hub Platform", "Add latency instrumentation", 0.6)
        b, h = b or 0, h or 0
        if b >= h:
            pr = "P1" if b >= 10000 else "P2"
            self.log(f"{tx['provider']} backend slow {b:.0f}s vs hub {h:.0f}s")
            return (f"Provider backend slow – {tx['provider']} PSS latency dominates (backend > hub)",
                    pr, "Provider PSS", f"Raise latency incident with {airline_name(tx['provider'])}; add circuit breaker", 0.94)
        pr = "P1" if h >= 10000 else "P2"
        self.log(f"Hub slow {h:.0f}s vs backend {b:.0f}s")
        return (f"Hub layer slow ({h:.0f}s vs backend {b:.0f}s) – SkyTeam hub bottleneck",
                pr, "Hub Platform", "Check hub thread pools / gateway; scale hub", 0.94)


class InternalErrorAgent(Agent):
    def __init__(self):
        super().__init__("internal", "Internal Error Agent", "Diagnoses hub-internal failures from request context")

    def run(self, err, tx):
        req = tx["requests"].get(err["op"]) or {}
        missing = []
        if isinstance(req, dict):
            for k, v in req.items():
                if isinstance(v, list):
                    for doc in v:
                        for f in ("documentNumber", "birthDate", "gender"):
                            if isinstance(doc, dict) and f not in doc:
                                missing.append(f"{k}.{f}")
        if missing:
            self.log(f"{err['op']}: unhandled incomplete payload ({', '.join(sorted(set(missing)))})")
            return (f"Hub crashed on incomplete {err['op']} payload (missing {', '.join(sorted(set(missing)))}) – unhandled null",
                    "P1", "Hub Platform", "Add null-safe handling + return Validate Error instead of internal error", 0.88)
        self.log(f"{err['op']}: internal exception")
        return (f"Unhandled internal exception in {err['op']}", "P1", "Hub Platform", "Check hub exception logs by trace id", 0.7)


class PriorityRoutingAgent(Agent):
    def __init__(self):
        super().__init__("priority", "Priority & Routing Agent", "Assigns P1–P4, owner team and escalates repeating signatures")

    def escalate(self, rows, threshold=20):
        for r in rows:
            r["escalated"] = False
            if r["Count"] >= threshold and PRIORITY_RANK[r["Priority"]] > 1 and r["Priority"] != "P4":
                r["Priority"] = f"P{PRIORITY_RANK[r['Priority']] - 1}"
                r["escalated"] = True
        n = sum(r["escalated"] for r in rows)
        if n:
            self.log(f"Escalated {n} repeating signatures (≥{threshold} hits)")
        return rows


class AnomalyAgent(Agent):
    def __init__(self):
        super().__init__("anomaly", "Anomaly Watch Agent", "Detects error spikes per provider / airport in the live stream")

    def run(self, incidents):
        if not incidents:
            return []
        def sec(t):
            try:
                return datetime.fromisoformat(t[:19]).timestamp()
            except Exception:
                return 0
        now = max(sec(i["Timestamp"]) for i in incidents[-500:])
        recent, base = Counter(), Counter()
        for i in incidents:
            age = now - sec(i["Timestamp"])
            if age < 0 or age > 720:
                continue
            k = (i["Provider"], i["Error Status"])
            if age <= 120:
                recent[k] += 1
            elif age <= 720:
                base[k] += 1
        alerts = []
        for k, n in recent.items():
            avg = base[k] / 5.0
            if n >= 5 and n > 2.5 * max(avg, 1):
                alerts.append({"provider": k[0], "providerName": airline_name(k[0]), "status": k[1],
                               "last2min": n, "baseline2min": round(avg, 1),
                               "message": f"{airline_name(k[0])} ({k[0]}) {k[1]} spike: {n} in 2 min vs baseline {avg:.1f}"})
        if alerts:
            self.log(alerts[0]["message"])
        return sorted(alerts, key=lambda a: -a["last2min"])


class InsightAgent(Agent):
    def __init__(self):
        super().__init__("insight", "Insight Agent (Azure OpenAI)", "Writes ops insights and recommendations for SkyTeam partners")

    def run(self, summary):
        compact = {k: summary[k] for k in ("kpis", "byStatus", "topSignatures", "byProvider", "byAirport", "byOwner", "alerts")}
        system = ("You are an airline check-in operations analyst for SkyTeam alliance partner integrations. "
                  "Consumer = airline channel calling, Provider = operating airline PSS. Given aggregated error stats, "
                  "return JSON: {\"headline\": str, \"insights\": [{\"title\": str, \"detail\": str, \"severity\": \"high|medium|low\", "
                  "\"owner\": str, \"action\": str}], \"airlineWatch\": [str], \"airportWatch\": [str]}. Max 6 insights. Be specific with codes and numbers.")
        out = llm.chat(system, json.dumps(compact), as_json=True)
        if out and not out.startswith("__error__"):
            try:
                data = json.loads(out)
                data["engine"] = "azure-openai"
                self.log(f"Generated {len(data.get('insights', []))} AI insights")
                return data
            except Exception:
                pass
        data = self.rules(summary)
        data["engine"] = "rules" + (f" ({out[10:80]})" if out else " (Azure OpenAI not configured)")
        self.log(f"Generated {len(data['insights'])} rule-based insights")
        return data

    def rules(self, s):
        ins = []
        k = s["kpis"]
        for sig in s["topSignatures"][:3]:
            ins.append({"title": f"{sig['Error Status']}: {sig['errorReason']} ({sig['Count']}x)",
                        "detail": sig["Error status reason"], "severity": "high" if sig["Priority"] in ("P1", "P2") else "medium",
                        "owner": sig["Route To"], "action": sig["Recommended Action"]})
        fv = s.get("falseValidations", 0)
        if fv:
            ins.append({"title": f"{fv} false 'Birthdate Missing' validations",
                        "detail": "birthDate was present in the request but still rejected – this is a mapping defect, not passenger data.",
                        "severity": "high", "owner": "Provider Integration", "action": "Fix adapter mapping and replay PNRs"})
        if s["byProvider"]:
            p = s["byProvider"][0]
            ins.append({"title": f"Most impacted provider: {p['name']} ({p['code']})", "detail": f"{p['count']} errors, {p['p1']} P1.",
                        "severity": "medium", "owner": "Alliance Ops", "action": "Open partner review with provider"})
        if s["byAirport"]:
            a = s["byAirport"][0]
            ins.append({"title": f"Hotspot airport: {a['code']} – {a['city']}", "detail": f"{a['count']} failed check-ins departing {a['code']}.",
                        "severity": "medium", "owner": "Station Ops", "action": "Alert station to expect desk check-ins"})
        return {"headline": f"{k['total']} errors · {k['p1']} P1 · {k['pnrs']} PNRs impacted · {k['actionable']}% actionable",
                "insights": ins[:6],
                "airlineWatch": [f"{p['code']} {p['name']}: {p['count']}" for p in s["byProvider"][:5]],
                "airportWatch": [f"{a['code']} {a['city']}: {a['count']}" for a in s["byAirport"][:5]]}


class AskAgent(Agent):
    def __init__(self):
        super().__init__("copilot", "LogOps Copilot", "Answers natural-language questions over the live error data")

    def run(self, question, summary, sample):
        self.log(f"Q: {question[:60]}")
        system = ("You are LogOps Copilot for SkyTeam check-in integration errors. Answer concisely using only the data given. "
                  "Use airline/airport codes, counts and priorities. If data is insufficient, say so.")
        out = llm.chat(system, json.dumps({"question": question, "summary": summary, "recentIncidents": sample})[:60000])
        if out and not out.startswith("__error__"):
            return {"answer": out, "engine": "azure-openai"}
        q = question.lower()
        k = summary["kpis"]
        if "airport" in q:
            body = ", ".join(f"{a['code']} ({a['count']})" for a in summary["byAirport"][:5])
            ans = f"Top airports by errors: {body}."
        elif "airline" in q or "provider" in q:
            body = ", ".join(f"{p['code']} {p['name']} ({p['count']})" for p in summary["byProvider"][:5])
            ans = f"Top providers by errors: {body}."
        elif "p1" in q or "critical" in q or "priority" in q:
            body = "; ".join(f"{s['Consumer']}→{s['Provider']} {s['errorReason']} ({s['Count']})" for s in summary["topSignatures"] if s["Priority"] == "P1")
            ans = f"{k['p1']} P1 errors. {body or 'No P1 signatures right now.'}"
        else:
            ans = f"{k['total']} errors so far: " + ", ".join(f"{x['status']} {x['count']}" for x in summary["byStatus"]) + "."
        return {"answer": ans + "\n\n(Rule-based answer – add Azure OpenAI keys in backend/.env for full AI answers.)",
                "engine": "rules"}


class AgentHub:
    def __init__(self):
        self.ingest = Agent("ingest", "Ingest & Correlate Agent", "Parses raw logs and stitches Request/Response by trace + session")
        self.classifier = ClassifierAgent()
        self.validator = PayloadValidatorAgent()
        self.business = BusinessRuleAgent()
        self.performance = PerformanceAgent()
        self.internal = InternalErrorAgent()
        self.priority = PriorityRoutingAgent()
        self.anomaly = AnomalyAgent()
        self.insight = InsightAgent()
        self.ask = AskAgent()
        self.feed = deque(maxlen=60)

    def all(self):
        return [self.ingest, self.classifier, self.validator, self.business, self.performance, self.internal,
                self.priority, self.anomaly, self.insight, self.ask]

    def process(self, tx):
        self.ingest.log(f"Correlated {len(tx['raw'])} lines for {tx['consumer']}→{tx['provider']} PNR {tx['pnr']}")
        rows = []
        for err in tx["errors"]:
            status, conf = self.classifier.run(err, tx)
            if status == "Validate Error":
                agent = self.validator
            elif status == "Technical Error":
                agent = self.performance
            elif status == "Internal Error":
                agent = self.internal
            else:
                agent = self.business
            reason, prio, owner, action, conf2 = agent.run(err, tx)
            row = {
                "id": next(_id), "Timestamp": err["ts"], "Consumer": tx["consumer"], "Provider": tx["provider"],
                "ConsumerName": airline_name(tx["consumer"]), "ProviderName": airline_name(tx["provider"]),
                "SkyTeamPair": AIRLINES.get(tx["consumer"], {}).get("skyteam", False) and AIRLINES.get(tx["provider"], {}).get("skyteam", False),
                "Operation": err["op"], "errorDescription": err.get("errorDescription", ""),
                "errorReason": err.get("errorReason", ""), "Source": err.get("Source", ""),
                "Error Status": status, "Error status reason": reason, "pnr": tx["pnr"], "DepStationCode": tx["dep"],
                "Priority": prio, "Route To": owner, "Recommended Action": action,
                "Confidence": round(min(conf, conf2), 2), "Agent": agent.name, "Trace": tx["trace"], "Session": tx["session"],
                "backendResponseTime": tx["timings"].get("backendResponseTime"),
                "hubResponseTime": tx["timings"].get("hubResponseTime"),
                "raw": "\n".join(tx["raw"]), "_ingested": time.time(),
            }
            rows.append(row)
            self.feed.appendleft({"t": datetime.now().strftime("%H:%M:%S"), "agent": agent.name,
                                  "msg": f"{row['Priority']} · {row['Consumer']}→{row['Provider']} · {reason}"})
        return rows


SIG_KEYS = ["Consumer", "Provider", "errorDescription", "errorReason", "Source", "Error Status",
            "Error status reason", "pnr", "DepStationCode"]


def aggregate(incidents, by=SIG_KEYS):
    groups = {}
    for i in incidents:
        k = tuple(i[x] for x in by)
        g = groups.get(k)
        if not g:
            g = groups[k] = {x: i[x] for x in by}
            g.update({"Count": 0, "Priority": i["Priority"], "Route To": i["Route To"],
                      "Recommended Action": i["Recommended Action"], "Last Seen": i["Timestamp"],
                      "ConsumerName": i["ConsumerName"], "ProviderName": i["ProviderName"]})
        g["Count"] += 1
        g["Last Seen"] = max(g["Last Seen"], i["Timestamp"])
        if PRIORITY_RANK[i["Priority"]] < PRIORITY_RANK[g["Priority"]]:
            g["Priority"] = i["Priority"]
    return sorted(groups.values(), key=lambda r: (PRIORITY_RANK[r["Priority"]], -r["Count"]))


def summarize(incidents, hub):
    incs = list(incidents)
    total = len(incs)
    status = Counter(i["Error Status"] for i in incs)
    prio = Counter(i["Priority"] for i in incs)
    owner = Counter(i["Route To"] for i in incs)

    prov = defaultdict(lambda: {"count": 0, "p1": 0, "status": Counter()})
    for i in incs:
        p = prov[i["Provider"]]
        p["count"] += 1
        p["p1"] += i["Priority"] == "P1"
        p["status"][i["Error Status"]] += 1
    by_provider = sorted([{"code": c, "name": airline_name(c), "skyteam": AIRLINES.get(c, {}).get("skyteam", False),
                           "count": v["count"], "p1": v["p1"], **{s: v["status"][s] for s in status}}
                          for c, v in prov.items()], key=lambda x: -x["count"])
    cons = Counter(i["Consumer"] for i in incs)
    by_consumer = [{"code": c, "name": airline_name(c), "count": n} for c, n in cons.most_common()]

    matrix = Counter((i["Consumer"], i["Provider"]) for i in incs)
    pairs = [{"consumer": c, "provider": p, "count": n} for (c, p), n in matrix.most_common()]

    ap = defaultdict(lambda: {"count": 0, "p1": 0, "status": Counter()})
    for i in incs:
        a = ap[i["DepStationCode"]]
        a["count"] += 1
        a["p1"] += i["Priority"] == "P1"
        a["status"][i["Error Status"]] += 1
    by_airport = []
    for c, v in ap.items():
        city, lat, lon = AIRPORTS.get(c, (c, None, None))
        by_airport.append({"code": c, "city": city, "lat": lat, "lon": lon, "count": v["count"], "p1": v["p1"],
                           "top": v["status"].most_common(1)[0][0] if v["status"] else ""})
    by_airport.sort(key=lambda x: -x["count"])

    timeline = defaultdict(Counter)
    for i in incs:
        timeline[i["Timestamp"][11:16]][i["Error Status"]] += 1
    tl = [{"minute": m, **dict(c)} for m, c in sorted(timeline.items())][-60:]

    rows = hub.priority.escalate(aggregate(incs, ["Consumer", "Provider", "errorDescription", "errorReason", "Source",
                                                  "Error Status", "Error status reason"]))
    for r in rows:
        r.setdefault("pnr", "")
        r.setdefault("DepStationCode", "")
    actionable = sum(1 for i in incs if i["Route To"] not in ("No action / UX", "Passenger / Agent"))
    return {
        "kpis": {"total": total, "p1": prio.get("P1", 0), "p2": prio.get("P2", 0),
                 "pnrs": len({i["pnr"] for i in incs}), "airports": len(by_airport), "providers": len(by_provider),
                 "actionable": round(100 * actionable / total) if total else 0,
                 "avgConfidence": round(sum(i["Confidence"] for i in incs) / total, 2) if total else 0},
        "byStatus": [{"status": s, "count": n} for s, n in status.most_common()],
        "byPriority": [{"priority": p, "count": prio.get(p, 0)} for p in ("P1", "P2", "P3", "P4")],
        "byOwner": [{"owner": o, "count": n} for o, n in owner.most_common()],
        "byProvider": by_provider, "byConsumer": by_consumer, "pairs": pairs[:80],
        "byAirport": by_airport, "timeline": tl,
        "topSignatures": [{k: v for k, v in r.items() if not k.startswith("_")} for r in rows[:15]],
        "falseValidations": sum(1 for i in incs if i["Error status reason"].startswith("False validation")),
        "alerts": hub.anomaly.run(incs),
    }

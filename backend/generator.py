import json
import random
import string
from datetime import datetime, timedelta

from reference import AIRLINES, AIRPORTS

SKY = [c for c, a in AIRLINES.items() if a["skyteam"]]
CONSUMERS = SKY + ["LA", "UU"]
PROVIDERS = SKY + ["AX", "UU"]
TRAFFIC = {"DL": 10, "AF": 8, "KL": 8, "AM": 6, "KE": 6, "VS": 4, "MU": 4, "UX": 3, "SK": 3, "ME": 3, "SV": 3, "VN": 2,
           "CI": 2, "GA": 2, "AR": 2, "KQ": 2, "MF": 1, "RO": 1, "LA": 2, "UU": 1, "AX": 3}
PROVIDER_BIAS = {
    "AX": {"business_unspecified": 4, "business_multi": 3},
    "ME": {"technical_backend": 4, "validate_gender": 2},
    "KE": {"validate_birthdate_present": 4},
    "AM": {"business_unspecified": 3, "technical_backend": 2},
    "UX": {"internal_selectpax": 3, "technical_hub": 2},
    "AF": {"business_simple": 2},
}

SCENARIOS = [
    ("business_unspecified", 14),
    ("business_multi", 10),
    ("business_simple", 12),
    ("validate_birthdate_present", 9),
    ("validate_birthdate_missing", 9),
    ("validate_gender", 8),
    ("validate_expired", 6),
    ("internal_selectpax", 7),
    ("technical_backend", 8),
    ("technical_hub", 6),
]

BUSINESS_REASONS = [
    ("Business error", "local Segment Departed"),
    ("Business error", "Flight Closed for Check-in"),
    ("Business error", "PNR Not Found"),
    ("Business error", "Ticket Not Issued"),
    ("Business error", "Segment Not Eligible for Online Check-in"),
    ("Business error", "Passenger Already Checked-in"),
]


def ts(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{dt.microsecond // 1000:03d}"


def rnd_digits(n):
    return "".join(random.choices(string.digits, k=n))


def rnd_pnr():
    return "".join(random.choices(string.ascii_uppercase, k=6))


def rnd_trace():
    return f"{rnd_digits(4)}-{rnd_digits(random.choice([3, 4]))}-{rnd_digits(random.choice([3, 4]))}"


def line(dt, c, p, trace, internal, session, op, kind, body):
    return f"[{ts(dt)}][{c}][{p}][{trace}][{internal}][{session}][{op}]>>>>{kind}:{body}"


def pretty(obj):
    return json.dumps(obj, indent=1)


def compact(obj):
    return json.dumps(obj, separators=(",", ":"))


def passport(birth=True, gender="male", expired=False):
    doc = {}
    if birth:
        doc["birthDate"] = f"{random.randint(1955, 2005)}-{random.randint(1, 12):02d}-{random.randint(1, 28):02d}"
    doc["gender"] = gender
    doc["expirationDate"] = "2024-03-10" if expired else f"{random.randint(2027, 2034)}-06-15"
    doc["issuingCountry"] = random.choice(["MAA", "IND", "USA", "MEX", "FRA", "KOR", "NLD", "LBN"])
    doc["issuingDate"] = f"{random.randint(2016, 2026)}-06-15"
    return doc


def pick_dep(provider):
    hubs = AIRLINES.get(provider, {}).get("hubs", [])
    pool = hubs * 12 + list(AIRPORTS.keys())
    return random.choice(pool)


def generate_block(now=None, scenario=None, consumer=None, provider=None, dep=None):
    now = now or datetime.now()
    c = consumer or random.choices(CONSUMERS, weights=[TRAFFIC.get(x, 1) for x in CONSUMERS])[0]
    if not provider:
        pool = [x for x in PROVIDERS if x != c]
        provider = random.choices(pool, weights=[TRAFFIC.get(x, 1) for x in pool])[0]
    p = provider
    if not scenario:
        bias = PROVIDER_BIAS.get(p, {})
        scenario = random.choices([s for s, _ in SCENARIOS], weights=[w * bias.get(s, 1) for s, w in SCENARIOS])[0]
    trace = rnd_trace()
    session = f"Session{rnd_digits(random.choice([4, 5]))}"
    internal = f"Internal{rnd_digits(random.choice([4, 5, 6]))}"
    internal_ip = f"Internal{rnd_digits(5)}"
    pnr = rnd_pnr()
    dep = dep or pick_dep(p)
    ident = line(now, c, p, trace, internal_ip, session, "IdentifyPassenger", "Request",
                 compact({"pnr": pnr, "DepStationCode": dep}))
    out = []

    if scenario == "business_unspecified":
        desc = random.choice(["Unspecified error", "Unidentified Error"])
        out.append(line(now, c, p, trace, internal, session, "BPtrigger", "Response",
                        json.dumps({"errorDescription": desc, "errorReason": desc, "Source": p})))
    elif scenario == "business_simple":
        d, r = random.choice(BUSINESS_REASONS)
        out.append(line(now, c, p, trace, internal, session, random.choice(["BPtrigger", "checkIn"]), "Response",
                        json.dumps({"errorDescription": d, "errorReason": r, "Source": p})))
    elif scenario == "business_multi":
        etd = now - timedelta(minutes=random.randint(5, 240))
        d, r = random.choice(BUSINESS_REASONS[:2])
        body = {"errors": [{"errorDescription": "Unidentified Error", "errorReason": "Unknown error", "Source": p},
                           {"errorDescription": d, "errorReason": r, "Source": p}],
                "tripInfo": {"id": 0, "estimatedDepartureTime": ts(etd)}}
        out.append(line(now, c, p, trace, internal, session, "BPtrigger", "Response", pretty(body)))
    elif scenario.startswith("validate"):
        if scenario == "validate_gender":
            res = {"errorDescription": "invalid data", "errorReason": "Invalid Gender", "Source": c}
            doc = passport(birth=random.random() < 0.5, gender=random.choice(["#####", "", "U1", "null"]))
        elif scenario == "validate_expired":
            res = {"errorDescription": "invalid data", "errorReason": "Passport Expired", "Source": c}
            doc = passport(expired=True)
        else:
            res = {"errorDescription": "Missing mandatory details", "errorReason": "Passport Birthdate Missing", "Source": c}
            doc = passport(birth=(scenario == "validate_birthdate_present"))
        out.append(line(now, c, p, trace, internal, session, "updateInfo", "Response", json.dumps(res)))
        out.append(line(now, c, p, trace, internal, session, "updateInfo", "Request", pretty({"passport": [doc]})))
    elif scenario == "internal_selectpax":
        out.append(line(now, c, p, trace, internal, session, "selectpax", "Response",
                        json.dumps({"errorDescription": "internal error", "errorReason": "internal error", "Source": "Internal"})))
        idc = {"expirationDate": f"{random.randint(2027, 2032)}-06-15", "issuingCountry": "MAA", "issuingDate": "2026-06-15"}
        out.append(line(now, c, p, trace, internal, session, "selectpax", "Request", pretty({"idCard": [idc]})))
    elif scenario.startswith("technical"):
        slow, fast = random.randint(9000, 20000), random.randint(30, 400)
        backend, hub = (slow, fast) if scenario == "technical_backend" else (fast, slow)
        out.append(line(now, c, p, trace, internal, session, "IdentifyPassenger", "Response",
                        json.dumps({"errorDescription": "API time out", "errorReason": "API time out", "Source": "Internal"})))
        out.append(line(now, c, p, trace, internal, session, "IdentifyPassenger", "backendResponseTime", f"{backend}s"))
        out.append(line(now, c, p, trace, internal, session, "IdentifyPassenger", "hubResponseTime", f"{hub}s"))
    out.append(ident)
    return "\n".join(out) + "\n"


def generate(n=100, start=None, spread_minutes=60):
    start = start or datetime.now() - timedelta(minutes=spread_minutes)
    blocks = []
    for i in range(n):
        dt = start + timedelta(seconds=(spread_minutes * 60) * i / max(n, 1) + random.random())
        blocks.append(generate_block(dt))
    return "".join(blocks)


if __name__ == "__main__":
    print(generate(5))

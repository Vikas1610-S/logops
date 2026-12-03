import json
import re
import time

START = re.compile(r"^\[\d{4}-\d{2}-\d{2}T")
ENTRY = re.compile(
    r"^\[(?P<ts>[^\]]+)\]\[(?P<consumer>[^\]]+)\]\[(?P<provider>[^\]]+)\]\[(?P<trace>[^\]]+)\]"
    r"\[(?P<internal>[^\]]+)\]\[(?P<session>[^\]]+)\]\[(?P<op>[^\]]+)\]>>>>(?P<kind>[A-Za-z]+):(?P<body>.*)$",
    re.S,
)


def _json(body):
    try:
        return json.loads(body)
    except Exception:
        return None


def _num(body):
    m = re.search(r"[\d.]+", body or "")
    return float(m.group()) if m else None


class LogParser:
    """Streaming parser: feed raw lines, get correlated error transactions."""

    def __init__(self, flush_after=20):
        self.buf = []
        self.groups = {}
        self.flush_after = flush_after

    def feed(self, text):
        done = []
        for raw in text.splitlines():
            if START.match(raw):
                if self.buf:
                    done += self._entry("\n".join(self.buf))
                self.buf = [raw]
            elif self.buf:
                self.buf.append(raw)
        if self.buf and self._complete("\n".join(self.buf)):
            done += self._entry("\n".join(self.buf))
            self.buf = []
        return done

    def _complete(self, text):
        m = ENTRY.match(text)
        if not m:
            return False
        if m.group("kind").endswith("ResponseTime"):
            return True
        return _json(m.group("body").strip()) is not None

    def flush(self, force=False):
        done = []
        if self.buf and force:
            done += self._entry("\n".join(self.buf))
            self.buf = []
        now = time.time()
        for k in list(self.groups):
            g = self.groups[k]
            if g["errors"] and (force or now - g["seen"] > self.flush_after):
                done.append(self._close(k))
            elif force:
                self.groups.pop(k)
        return done

    def _entry(self, text):
        m = ENTRY.match(text)
        if not m:
            return []
        e = m.groupdict()
        key = (e["consumer"], e["provider"], e["trace"], e["session"])
        g = self.groups.setdefault(key, {"errors": [], "requests": {}, "timings": {}, "raw": [],
                                         "meta": e, "seen": time.time(), "ident": None})
        g["raw"].append(text)
        g["seen"] = time.time()
        body = e["body"].strip()
        kind = e["kind"]
        if kind == "Response":
            data = _json(body) or {}
            errs = data.get("errors") if isinstance(data.get("errors"), list) else ([data] if "errorDescription" in data else [])
            for er in errs:
                g["errors"].append({"op": e["op"], "ts": e["ts"], "internal": e["internal"], **er,
                                    "tripInfo": data.get("tripInfo")})
        elif kind == "Request":
            data = _json(body)
            if e["op"] == "IdentifyPassenger" and isinstance(data, dict) and "pnr" in data:
                g["ident"] = data
                if g["errors"]:
                    return [self._close(key)]
                self.groups.pop(key, None)
            else:
                g["requests"][e["op"]] = data
        elif kind.endswith("ResponseTime"):
            g["timings"][kind] = _num(body)
        return []

    def _close(self, key):
        g = self.groups.pop(key)
        m = g["meta"]
        ident = g["ident"] or {}
        return {
            "consumer": m["consumer"], "provider": m["provider"], "trace": m["trace"], "session": m["session"],
            "pnr": ident.get("pnr", ""), "dep": ident.get("DepStationCode", ""),
            "errors": g["errors"], "requests": g["requests"], "timings": g["timings"], "raw": g["raw"],
        }

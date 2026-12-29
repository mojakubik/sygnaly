"""Wybor reguly na starszych danych (IS), ocena na nowszych (OOS)."""
import json, os, sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from engine import *
CACHE = sys.argv[1]; os.makedirs(CACHE, exist_ok=True)
STRATS = ["wybicie", "srednie", "macd", "cofniecie"]
EXITS = [(1.5, 1.5), (1.5, 3.0), (2.0, 2.0), (2.0, 3.0), (2.0, 4.0)]
HOLD = {"D1": 10, "H4": 30}
SPLIT = {"D1": datetime(2023,1,1,tzinfo=timezone.utc).timestamp(), "H4": datetime(2026,1,1,tzinfo=timezone.utc).timestamp()}
def load(a):
    sym, i, r = a; f = os.path.join(CACHE, urllib.parse.quote(sym, "") + i + ".json")
    if not os.path.exists(f): json.dump(fetch(sym, i, r), open(f, "w"))
    return json.load(open(f))
def stats(x):
    if not x: return {"n": 0}
    R = [t["R"] for t in x]; m = sum(R)/len(R); by = {}
    for t in x:
        k = datetime.fromtimestamp(t["t"], timezone.utc).strftime("%Y-%m"); by[k] = by.get(k, 0) + t["R"] - m
    se = sum(v*v for v in by.values())**.5/len(R)     # blad skupiony po miesiacach
    loss = -sum(r for r in R if r < 0)
    return {"n": len(R), "avg": round(m,3), "se": round(se,3), "win": round(100*sum(r>0 for r in R)/len(R)),
            "pf": round(sum(r for r in R if r>0)/loss,2) if loss else None, "gross": round(sum(t["gross"] for t in x)/len(x),3)}
def main():
    jobs = [(k[3], "1h", "730d") for k in INSTRUMENTS] + [(k[3], "1d", "10y") for k in INSTRUMENTS]
    with ThreadPoolExecutor(4) as p: data = dict(zip([(j[0], j[1]) for j in jobs], p.map(load, jobs)))
    now, res = time.time(), {}
    for tf in ("D1", "H4"):
        rows = []
        bars = {}
        for k in INSTRUMENTS:
            raw = data[(k[3], "1h" if tf == "H4" or k[0] == "WIG20" else "1d")]
            bars[k[0]] = closed(aggregate(raw, tf), now)
        for s in STRATS:
            sig = {k[0]: signals(bars[k[0]], s) for k in INSTRUMENTS}
            for sl, tp in EXITS:
                tr = [dict(t, id=k[0], g=k[2]) for k in INSTRUMENTS for t in simulate(bars[k[0]], sig[k[0]], sl, tp, HOLD[tf], k[5], k[6])]
                rows.append((s, sl, tp, [t for t in tr if t["t"] < SPLIT[tf]], [t for t in tr if t["t"] >= SPLIT[tf]]))
        rows.sort(key=lambda r: -stats(r[3])["avg"])
        print("==", tf, {k: len(v) for k, v in bars.items()})
        for r in rows: print(r[0], r[1], r[2], "IS", stats(r[3]), "OOS", stats(r[4]))
        b = rows[0]; print("WYBRANA", b[:3])
        for key in ("g", "id"):
            for v in dict.fromkeys(t[key] for t in b[3]+b[4]):
                print("  ", v, "IS", stats([t for t in b[3] if t[key]==v]), "OOS", stats([t for t in b[4] if t[key]==v]))
        res[tf] = {"strategy": b[0], "sl": b[1], "tp": b[2], "hold": HOLD[tf], "is": stats(b[3]), "oos": stats(b[4]),
                   "groups": {g: stats([t for t in b[4] if t["g"]==g]) for g in dict.fromkeys(k[2] for k in INSTRUMENTS)}}
    json.dump(res, open("backtest.json", "w"), ensure_ascii=False, indent=1)
if __name__ == "__main__": main()

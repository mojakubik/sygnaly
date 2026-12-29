"""Sprawdza zgodnosc logiki na zywo z testem historycznym oraz poprawnosc TP/SL."""
import sys
from collections import Counter
from backtest import *
from update import advance
cfg = json.load(open("backtest.json")); now = time.time(); tot = bad = 0
for k in INSTRUMENTS:
    for tf in ("D1", "H4"):
        raw = load((k[3], "1h" if tf == "H4" or k[0] == "WIG20" else "1d", ""))
        b = closed(aggregate(raw, tf), now)[-420:]; c = cfg[tf]
        ref = simulate(b, signals(b, c["strategy"]), c["sl"], c["tp"], c["hold"], k[5], k[6])
        tr = []
        for i in range(WARMUP, len(b)):
            advance(tr, k[0], tf, c, b[:i+1], b[:i+1], k[5], k[6], b[i][5])
        got = [(t["opened"], t["d"], t["why"], t["R"]) for t in tr if t["status"] == "zamkniety"]
        exp = [(t["t"], t["d"], t["why"], round(t["R"], 3)) for t in ref]
        tot += len(exp); m = got[:len(exp)] != exp or len(got) != len(exp)
        for t in tr: assert (t["tp"] - t["entry"]) * t["d"] > 0 > (t["sl"] - t["entry"]) * t["d"]
        if m: bad += 1; print("ROZNICA", k[0], tf, len(got), len(exp), next(((g, e) for g, e in zip(got, exp) if g != e), None))
print("porownano transakcji:", tot, "| serie z roznica:", bad)

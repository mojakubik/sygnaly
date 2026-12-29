"""Czy ocena techniczna pomaga? Sama (wejscie w momencie zmiany oceny) i jako filtr regul z backtest.json."""
import sys, json
from concurrent.futures import ProcessPoolExecutor
from backtest import *
from rating import ratings
cfg = json.load(open("backtest.json")); now = time.time()
def one(a):
    k, tf = a
    b = closed(aggregate(load((k[3], "1h" if tf == "H4" or k[0] == "WIG20" else "1d", "")), tf), now)
    r = [x[0] if x else 0 for x in ratings(b)]; c = cfg[tf]; base = signals(b, c["strategy"])
    def cross(t): return [0] + [1 if r[i] > t >= r[i-1] else -1 if r[i] < -t <= r[i-1] else 0 for i in range(1, len(r))]
    S = {"regula": base, "regula+ocena zgodna": [s if s * v > .1 else 0 for s, v in zip(base, r)],
         "regula+ocena mocna": [s if s * v > .5 else 0 for s, v in zip(base, r)],
         "ocena kupno/sprzedaz": cross(.1), "ocena mocna": cross(.5)}
    out = []
    for n, s in S.items():
        for sl, tp in (EXITS if n.startswith("ocena") else [(c["sl"], c["tp"])]):
            out += [(tf, n, sl, tp, t) for t in simulate(b, s, sl, tp, HOLD[tf], k[5], k[6])]
    return out
if __name__ == "__main__":
    with ProcessPoolExecutor(4) as p: R = [x for y in p.map(one, [(k, tf) for k in INSTRUMENTS for tf in ("D1", "H4")]) for x in y]
    for key in dict.fromkeys(x[:4] for x in R):
        t = [x[4] for x in R if x[:4] == key]; s = SPLIT[key[0]]
        a, z = stats([x for x in t if x["t"] < s]), stats([x for x in t if x["t"] >= s])
        print(*key, "| starsze", a["n"], a["avg"], "+-", a["se"], "| nowsze", z["n"], z["avg"], "+-", z["se"], z["win"], "%")

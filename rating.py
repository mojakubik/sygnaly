"""Ocena techniczna wedlug publicznego opisu TradingView Technical Ratings.
Bez VWMA 20 (brak wolumenu dla walut), wiec 14 srednich zamiast 15 oraz 11 oscylatorow."""
from engine import ema, atr


def sma(x, n):
    r, s = [], 0.0
    for i, v in enumerate(x):
        s += v - (x[i - n] if i >= n else 0)
        r.append(s / min(i + 1, n))
    return r


def wma(x, n):
    r = []
    for i in range(len(x)):
        w = x[max(0, i - n + 1):i + 1]
        r.append(sum((k + 1) * v for k, v in enumerate(w)) / (len(w) * (len(w) + 1) / 2))
    return r


def rma(x, n):
    r, v = [], x[0]
    for i, p in enumerate(x):
        v += (p - v) / min(i + 1, n)
        r.append(v)
    return r


def hi(x, n): return [max(x[max(0, i - n + 1):i + 1]) for i in range(len(x))]
def lo(x, n): return [min(x[max(0, i - n + 1):i + 1]) for i in range(len(x))]
def prev(x, k=1): return [x[0]] * k + x[:len(x) - k]


def ratio(a, b, z=50.0): return [100 * p / q if q else z for p, q in zip(a, b)]


def indicators(b):
    o, h, l, c = ([x[k] for x in b] for k in (1, 2, 3, 4))
    n, I = len(c), {}
    for p in (10, 20, 30, 50, 100, 200):
        I["SMA%d" % p], I["EMA%d" % p] = sma(c, p), ema(c, p)
    I["HMA9"] = wma([2 * p - q for p, q in zip(wma(c, 4), wma(c, 9))], 3)
    mid = lambda k: [(p + q) / 2 for p, q in zip(hi(h, k), lo(l, k))]
    I["conv"], I["base"] = mid(9), mid(26)
    I["spanA"] = prev([(p + q) / 2 for p, q in zip(I["conv"], I["base"])], 25)
    I["spanB"] = prev(mid(52), 25)
    d = [0.0] + [c[i] - c[i-1] for i in range(1, n)]
    up, dn = rma([max(v, 0) for v in d], 14), rma([max(-v, 0) for v in d], 14)
    I["RSI"] = ratio(up, [p + q for p, q in zip(up, dn)])
    st = lambda s, a, z, k: ratio([p - q for p, q in zip(s, lo(z, k))], [p - q for p, q in zip(hi(a, k), lo(z, k))])
    raw = st(c, h, l, 14)
    I["K"] = sma(raw, 3); I["D"] = sma(I["K"], 3)
    I["WR"] = [v - 100 for v in raw]
    tp = [(p + q + r) / 3 for p, q, r in zip(h, l, c)]
    m = sma(tp, 20)
    I["CCI"] = []
    for i in range(n):
        w = tp[max(0, i - 19):i + 1]
        md = sum(abs(v - m[i]) for v in w) / len(w)
        I["CCI"].append((tp[i] - m[i]) / (.015 * md) if md else 0.0)
    pdm = [0.0] + [h[i] - h[i-1] if h[i] - h[i-1] > max(l[i-1] - l[i], 0) else 0.0 for i in range(1, n)]
    ndm = [0.0] + [l[i-1] - l[i] if l[i-1] - l[i] > max(h[i] - h[i-1], 0) else 0.0 for i in range(1, n)]
    tr = [h[0] - l[0]] + [max(h[i], c[i-1]) - min(l[i], c[i-1]) for i in range(1, n)]
    t = rma(tr, 14)
    I["DIp"], I["DIm"] = ratio(rma(pdm, 14), t, 0.0), ratio(rma(ndm, 14), t, 0.0)
    I["ADX"] = rma(ratio([abs(p - q) for p, q in zip(I["DIp"], I["DIm"])], [p + q for p, q in zip(I["DIp"], I["DIm"])], 0.0), 14)
    hl = [(p + q) / 2 for p, q in zip(h, l)]
    I["AO"] = [p - q for p, q in zip(sma(hl, 5), sma(hl, 34))]
    I["MOM"] = [c[i] - c[max(0, i - 10)] for i in range(n)]
    I["MACD"] = [p - q for p, q in zip(ema(c, 12), ema(c, 26))]; I["SIG"] = ema(I["MACD"], 9)
    I["SK"] = sma(st(I["RSI"], I["RSI"], I["RSI"], 14), 3); I["SD"] = sma(I["SK"], 3)
    e = ema(c, 13)
    I["BULL"], I["BEAR"] = [p - q for p, q in zip(h, e)], [p - q for p, q in zip(l, e)]
    bp = [0.0] + [c[i] - min(l[i], c[i-1]) for i in range(1, n)]
    a = [ratio(sma(bp, k), sma(tr, k)) for k in (7, 14, 28)]
    I["UO"] = [(4 * p + 2 * q + r) / 7 for p, q, r in zip(*a)]
    return I


def votes(b, I, i):
    c = b[i][4]
    s = lambda p, q: (p > q) - (p < q)
    v = lambda buy, sell: 1 if buy else -1 if sell else 0
    g = lambda k, j=0: I[k][i - j]
    ma = [s(c, I[k][i]) for k in I if k[:3] in ("SMA", "EMA", "HMA")]
    ma.append(v(g("spanA") > g("spanB") and g("base") > g("spanA") and g("conv") > g("base") and c > g("conv"),
                g("spanA") < g("spanB") and g("base") < g("spanA") and g("conv") < g("base") and c < g("conv")))
    up = c > g("EMA50")
    a0, a1, a2 = g("AO"), g("AO", 1), g("AO", 2)
    osc = [
        v(g("RSI") < 30 and g("RSI") > g("RSI", 1), g("RSI") > 70 and g("RSI") < g("RSI", 1)),
        v(max(g("K"), g("D")) < 20 and g("K") > g("D"), min(g("K"), g("D")) > 80 and g("K") < g("D")),
        v(g("CCI") < -100 and g("CCI") > g("CCI", 1), g("CCI") > 100 and g("CCI") < g("CCI", 1)),
        v(g("DIp") > g("DIm") and g("ADX") > 20 and g("ADX") > g("ADX", 1), g("DIp") < g("DIm") and g("ADX") > 20 and g("ADX") > g("ADX", 1)  # strona TV: sprzedaz tylko przy rosnacym ADX
          ),
        v(a0 > 0 >= a1 or (min(a0, a1) > 0 and a0 > a1 and a2 > a1), a0 < 0 <= a1 or (max(a0, a1) < 0 and a0 < a1 and a2 < a1)),
        s(g("MOM"), g("MOM", 1)), s(g("MACD"), g("SIG")),
        v(not up and max(g("SK"), g("SD")) < 20 and g("SK") > g("SD"), up and min(g("SK"), g("SD")) > 80 and g("SK") < g("SD")),
        v(g("WR") < -80 and g("WR") > g("WR", 1), g("WR") > -20 and g("WR") < g("WR", 1)),
        v(up and g("BEAR") < 0 and g("BEAR") > g("BEAR", 1), not up and g("BULL") > 0 and g("BULL") < g("BULL", 1)),
        v(g("UO") > 70, g("UO") < 30)]
    return ma, osc


def ratings(b, start=200):
    """Lista (ogolna, srednie, oscylatory) od -1 do 1 dla kazdej swiecy; None przed rozgrzaniem."""
    I, r = indicators(b), [None] * min(start, len(b))
    for i in range(start, len(b)):
        m, o = votes(b, I, i)
        m, o = sum(m) / len(m), sum(o) / len(o)
        r.append(((m + o) / 2, m, o))
    return r


def label(x):
    return "Mocne kupno" if x > .5 else "Kupno" if x > .1 else "Mocna sprzedaż" if x < -.5 else "Sprzedaż" if x < -.1 else "Neutralnie"

"""Silnik sygnalow: dane, wskazniki, strategie, symulacja. Tylko biblioteka standardowa."""
import json, time, urllib.parse, urllib.request
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo

# id, nazwa, grupa, symbol zrodla danych, miejsca po przecinku, koszt wejscia+wyjscia (ulamek ceny), koszt za noc
INSTRUMENTS = [
    ("EURUSD", "Euro / dolar", "Forex", "EURUSD=X", 5, .00012, .0001),
    ("GBPUSD", "Funt / dolar", "Forex", "GBPUSD=X", 5, .00015, .0001),
    ("USDJPY", "Dolar / jen", "Forex", "USDJPY=X", 3, .00015, .0001),
    ("USDPLN", "Dolar / złoty", "Forex", "USDPLN=X", 4, .0007, .0001),
    ("EURPLN", "Euro / złoty", "Forex", "EURPLN=X", 4, .0007, .0001),
    ("EURCHF", "Euro / frank", "Forex", "EURCHF=X", 5, .0002, .0001),
    ("GBPJPY", "Funt / jen", "Forex", "GBPJPY=X", 3, .0002, .0001),
    ("EURJPY", "Euro / jen", "Forex", "EURJPY=X", 3, .00018, .0001),
    ("AUDUSD", "Dolar australijski / dolar", "Forex", "AUDUSD=X", 5, .00018, .0001),
    ("USDCHF", "Dolar / frank", "Forex", "USDCHF=X", 5, .0002, .0001),
    ("GOLD", "Złoto", "Surowce", "GC=F", 1, .0002, .00015),
    ("SILVER", "Srebro", "Surowce", "SI=F", 3, .0010, .00015),
    ("USOIL", "Ropa WTI", "Surowce", "CL=F", 2, .0006, .00015),
    ("NATGAS", "Gaz ziemny", "Surowce", "NG=F", 3, .0040, .0003),
    ("WIG20", "WIG20", "Indeksy", "WIG20.WA", 1, .0008, .00015),
    ("DAX", "DAX", "Indeksy", "^GDAXI", 1, .0002, .00015),
    ("SPX", "S&P 500", "Indeksy", "^GSPC", 1, .0002, .00015),
    ("US100", "Nasdaq 100", "Indeksy", "^NDX", 1, .0002, .00015),
    ("SX5E", "Euro Stoxx 50", "Indeksy", "^STOXX50E", 1, .0004, .00015),
    ("PKO", "PKO BP", "Akcje", "PKO.WA", 2, .0025, .0002),
    ("JSW", "JSW", "Akcje", "JSW.WA", 2, .0035, .0002),
    ("PKN", "Orlen", "Akcje", "PKN.WA", 2, .0025, .0002),
    ("AAPL", "Apple", "Akcje", "AAPL", 2, .0015, .0002),
    ("TSLA", "Tesla", "Akcje", "TSLA", 2, .0018, .0002),
    ("BTCUSD", "Bitcoin", "Krypto", "BTC-USD", 0, .0025, .0005),
    ("ETHUSD", "Ethereum", "Krypto", "ETH-USD", 1, .0030, .0005),
]
# nazwy pokazywane w aplikacji, jak u brokera CFD; klucze zostaja, zeby nie zgubic historii
TICKER = {"USOIL": "OIL (WTI)", "WIG20": "W20", "DAX": "DE40", "SPX": "US500", "SX5E": "EU50", "BTCUSD": "BITCOIN", "ETHUSD": "ETHEREUM"}
SESSION = {"Indeksy", "Akcje"}


def fetch(symbol, interval, rng, tries=4):
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/%s?interval=%s&range=%s"
           % (urllib.parse.quote(symbol), interval, rng))
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            r = json.load(urllib.request.urlopen(req, timeout=25))["chart"]["result"][0]
            q = r["indicators"]["quote"][0]
            rows = [(t, o, h, l, c) for t, o, h, l, c in
                    zip(r.get("timestamp", []), q["open"], q["high"], q["low"], q["close"])
                    if None not in (o, h, l, c) and min(o, h, l, c) > 0]
            return {"tz": r["meta"]["exchangeTimezoneName"], "rows": rows,
                    "price": r["meta"].get("regularMarketPrice"),
                    "price_time": r["meta"].get("regularMarketTime"),
                    "session_end": r["meta"].get("currentTradingPeriod", {}).get("regular", {}).get("end")}
        except Exception:
            if k == tries - 1:
                raise
            time.sleep(2 * (k + 1))


def aggregate(raw, tf):
    """Sklada swiece D1/H4 w czasie lokalnym gieldy. Wiersz: (start, o, h, l, c, koniec)."""
    tz = ZoneInfo(raw["tz"])
    out = {}
    for t, o, h, l, c in raw["rows"]:
        d = datetime.fromtimestamp(t, tz)
        if tf == "H4":
            s = d.replace(hour=d.hour // 4 * 4, minute=0, second=0, microsecond=0)
            e = s + timedelta(hours=4)
        else:
            s = d.replace(hour=0, minute=0, second=0, microsecond=0)
            e = s + timedelta(days=1)
        k = int(s.timestamp())
        if k in out:
            b = out[k]
            b[2] = max(b[2], h); b[3] = min(b[3], l); b[4] = c
        else:
            out[k] = [k, o, max(o, h, c), min(o, l, c), c, int(e.timestamp())]
    return clean([out[k] for k in sorted(out)])


def clean(bars):
    """Przycina pojedyncze bledne tiki: cien dluzszy niz 6x typowy zakres swiecy."""
    out, rng = [], []
    for b in bars:
        b = list(b)
        if len(rng) >= 20:
            m = sorted(rng[-20:])[10]
            top, bot = max(b[1], b[4]), min(b[1], b[4])
            if m > 0:
                b[2] = min(b[2], top + 6 * m); b[3] = max(b[3], bot - 6 * m)
        rng.append(b[2] - b[3]); out.append(b)
    return out


def closed(bars, now, session_end=None):
    """Tylko zamkniete swiece; ostatnia sesyjna D1 liczy sie 20 min po koncu sesji."""
    out = []
    for b in bars:
        end = b[5]
        if session_end and b[0] <= session_end <= end:
            end = session_end + 1200
        if end <= now:
            out.append(b)
    return out


def ema(x, n):
    a, r, v = 2 / (n + 1), [], x[0]
    for p in x:
        v += a * (p - v); r.append(v)
    return r


def rsi(x, n):
    r, g, l = [50.0], 0.0, 0.0
    for i in range(1, len(x)):
        d = x[i] - x[i - 1]
        g += (max(d, 0) - g) / n; l += (max(-d, 0) - l) / n
        r.append(100 * g / (g + l) if g + l else 50.0)
    return r


def atr(b, n=14):
    r, v = [], b[0][2] - b[0][3]
    for i in range(len(b)):
        pc = b[i - 1][4] if i else b[i][1]
        v += (max(b[i][2], pc) - min(b[i][3], pc) - v) / n
        r.append(v)
    return r


WARMUP = 200


def signals(b, name):
    """Lista -1/0/1 na zamknieciu kazdej swiecy."""
    c = [x[4] for x in b]
    e200, n, s = ema(c, 200), len(b), [0] * len(b)
    if name == "wybicie":
        for i in range(WARMUP, n):
            hi, lo = max(x[2] for x in b[i-20:i]), min(x[3] for x in b[i-20:i])
            s[i] = 1 if c[i] > hi and c[i] > e200[i] else -1 if c[i] < lo and c[i] < e200[i] else 0
    elif name == "srednie":
        a, z = ema(c, 20), ema(c, 50)
        for i in range(WARMUP, n):
            up, was = a[i] > z[i], a[i-1] > z[i-1]
            s[i] = 1 if up and not was and c[i] > e200[i] else -1 if was and not up and c[i] < e200[i] else 0
    elif name == "macd":
        m = [p - q for p, q in zip(ema(c, 12), ema(c, 26))]
        g = ema(m, 9)
        for i in range(WARMUP, n):
            up, was = m[i] > g[i], m[i-1] > g[i-1]
            s[i] = 1 if up and not was and c[i] > e200[i] else -1 if was and not up and c[i] < e200[i] else 0
    elif name == "cofniecie":
        r, z = rsi(c, 2), ema(c, 50)
        for i in range(WARMUP, n):
            s[i] = 1 if r[i] < 10 and c[i] > e200[i] and z[i] > e200[i] else \
                  -1 if r[i] > 90 and c[i] < e200[i] and z[i] < e200[i] else 0
    return s


def simulate(b, sig, sl, tp, hold, cost, night, start=0):
    """Wejscie na otwarciu kolejnej swiecy. TP i SL w jednej swiecy = SL. Wynik w R (1R = ryzyko do SL)."""
    a, out, i, n = atr(b), [], max(WARMUP, start), len(b)
    while i < n - 1:
        d = sig[i]
        if not d:
            i += 1; continue
        e, risk = b[i+1][1], sl * a[i]
        S, T = e - d * risk, e + d * tp * a[i]
        x = why = None
        for j in range(i + 1, min(i + 1 + hold, n)):
            o, h, l, c = b[j][1:5]
            if j > i + 1 and (o - S) * d <= 0: x, why = o, "SL"
            elif j > i + 1 and (o - T) * d >= 0: x, why = o, "TP"
            elif (l <= S if d > 0 else h >= S): x, why = S, "SL"
            elif (h >= T if d > 0 else l <= T): x, why = T, "TP"
            elif j == i + hold: x, why = c, "CZAS"
            if why: break
        if not why:
            break
        nights = (b[j][5] - b[i+1][0]) / 86400
        gross = (x - e) * d / risk
        out.append({"t": b[i+1][0], "d": d, "why": why, "gross": gross,
                    "R": gross - e * (cost + night * nights) / risk})
        i = j
    return out

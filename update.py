"""Uruchamiane co godzine: pobiera dane, rozlicza otwarte sygnaly, dodaje nowe, zapisuje zaszyfrowany docs/data/signals.enc."""
import json, os, sys
from concurrent.futures import ThreadPoolExecutor
import vault
from rating import ratings
from engine import *

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "docs", "data", "signals.enc")
SEED_BARS = 60


def settle(t, bars, cost, night, now):
    """Uzupelnia wejscie i sprawdza SL/TP/czas. Te same zasady co simulate()."""
    after = [b for b in bars if b[0] > t["bar"]]
    if not after:
        return
    d = t["d"]
    if t["status"] == "czeka":
        t["entry"], t["opened"] = after[0][1], after[0][0]
        t["sl"], t["tp"] = t["entry"] - d * t["risk"], t["entry"] + d * t["reward"]
        t["status"] = "otwarty"
    for n, b in enumerate(after):
        o, h, l, c = b[1:5]
        x = why = None
        if n and (o - t["sl"]) * d <= 0: x, why = o, "SL"
        elif n and (o - t["tp"]) * d >= 0: x, why = o, "TP"
        elif (l <= t["sl"] if d > 0 else h >= t["sl"]): x, why = t["sl"], "SL"
        elif (h >= t["tp"] if d > 0 else l <= t["tp"]): x, why = t["tp"], "TP"
        elif n + 1 >= t["hold"] and b[5] <= now: x, why = c, "CZAS"
        if why:
            nights = (min(b[5], now) - t["opened"]) / 86400
            t.update(status="zamkniety", exit=x, why=why, closed=min(b[5], int(now)),
                     R=round((x - t["entry"]) * d / t["risk"] - t["entry"] * (cost + night * nights) / t["risk"], 3))
            return


def new_signal(key, tf, cfg, done, sig, a):
    i = len(done) - 1
    if i < WARMUP or not sig[i]:
        return None
    d, c = sig[i], done[i][4]
    risk, reward = cfg["sl"] * a[i], cfg["tp"] * a[i]
    return {"key": key, "tf": tf, "d": d, "bar": done[i][0], "signal_at": done[i][5], "status": "czeka",
            "entry": c, "sl": c - d * risk, "tp": c + d * reward, "risk": risk, "reward": reward, "hold": cfg["hold"]}


def advance(trades, key, tf, cfg, bars, done, cost, night, now):
    mine = [t for t in trades if t["key"] == key and t["tf"] == tf]
    for t in mine:
        if t["status"] != "zamkniety":
            settle(t, bars, cost, night, now)
    if any(t["status"] != "zamkniety" for t in mine) or not done:
        return
    if any(t["bar"] >= done[-1][0] for t in mine):
        return
    t = new_signal(key, tf, cfg, done, signals(done, cfg["strategy"]), atr(done))
    if t:
        trades.append(t)
        settle(t, bars, cost, night, now)


def seed(key, tf, cfg, done, cost, night):
    """Pierwsze uruchomienie: odtwarza pozycje, ktora wedlug regul jest nadal otwarta."""
    sig, a, cur = signals(done, cfg["strategy"]), atr(done), None
    for i in range(max(WARMUP, len(done) - SEED_BARS), len(done)):
        part = done[:i + 1]
        if cur:
            settle(cur, part, cost, night, part[-1][5])
        if not cur or cur["status"] == "zamkniety":
            cur = new_signal(key, tf, cfg, part, sig, a)
    if cur and cur["status"] != "zamkniety":
        cur["seed"] = cur["bar"] != done[-1][0]
        return cur


def main():
    password = os.environ.get("SYGNALY_HASLO", "").strip()
    if len(password) < vault.MIN_LEN:
        sys.exit("Ustaw sekret SYGNALY_HASLO (co najmniej %d znakow). Nic nie zapisano." % vault.MIN_LEN)
    now = time.time()
    cfg = json.load(open(os.path.join(HERE, "backtest.json")))
    old, salt = vault.read(OUT, password) if os.path.exists(OUT) else ({"trades": [], "keys": []}, None)
    trades, keys, items, errors = old["trades"], set(old["keys"]), [], []

    def get(k):
        try:
            return k, fetch(k[3], "1h", "730d"), None if k[0] == "WIG20" else fetch(k[3], "1d", "3y" if k[2] != "Krypto" else "2y")
        except Exception as e:
            return k, None, str(e)

    with ThreadPoolExecutor(3) as p:
        got = list(p.map(get, INSTRUMENTS))
    for k, h1, d1 in got:
        key, name, group, _, dec, cost, night = k
        info = {"key": key, "ticker": TICKER.get(key, key), "name": name, "group": group, "dec": dec}
        if h1 is None:
            errors.append(key); items.append(info); print("BLAD", key, d1, file=sys.stderr); continue
        info.update(price=h1["price"], price_time=h1["price_time"], rating={})
        items.append(info)
        for tf in ("H4", "D1"):
            raw = h1 if tf == "H4" or d1 is None else d1
            bars = aggregate(raw, tf)
            done = closed(bars, now, raw["session_end"] if tf == "D1" and group in SESSION else None)
            if len(done) <= WARMUP:
                continue
            info["rating"][tf] = [round(x, 3) for x in ratings(bars, len(bars) - 1)[-1]]   # z biezaca swieca, jak na TradingView
            if key + tf not in keys:
                keys.add(key + tf)
                t = seed(key, tf, cfg[tf], done, cost, night)
                if t: trades.append(t)
            else:
                t = None
            advance(trades, key, tf, cfg[tf], bars, done, cost, night, now)
            if t and t.get("seed") and t["status"] == "zamkniety":
                trades.remove(t)      # odtworzona i od razu zamknieta: nigdy nie byla sygnalem na zywo
    if len(errors) == len(INSTRUMENTS):
        sys.exit("Brak danych dla wszystkich instrumentow")
    live = [t for t in trades if t["status"] != "zamkniety"]
    past = sorted((t for t in trades if t["status"] == "zamkniety"), key=lambda t: -t["closed"])
    vault.write(OUT, password, {"updated": int(now), "errors": errors, "instruments": items, "rules": cfg, "keys": sorted(keys),
               "trades": live + past}, salt)
    print("otwarte:", len(live), "zamkniete:", len(past), "bledy:", errors)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Roj bajar band thaya pachhi badha stock no CAR ganine car_data.json banave chhe."""
import json, os, sys, time, math, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
N = 10

def fetch(code):
    if os.environ.get("CAR_MOCK"):
        return json.load(open(os.path.join(os.environ["CAR_MOCK"], code + ".json")))
    sym = urllib.parse.quote(code + ".NS", safe="")
    last = None
    for i in range(5):
        host = "query1" if i % 2 == 0 else "query2"
        url = f"https://{host}.finance.yahoo.com/v8/finance/chart/{sym}?range=1y&interval=1d"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=20) as r:
                j = json.load(r)
            if j["chart"]["result"]:
                return j
            last = "no result"
        except Exception as e:
            last = str(e)
        time.sleep(1 + i)
    raise RuntimeError(last)

def candles(j):
    r = j["chart"]["result"][0]
    ts = r.get("timestamp") or []
    q = r["indicators"]["quote"][0]
    out = []
    for i, t in enumerate(ts):
        o, h, l, c = q["open"][i], q["high"][i], q["low"][i], q["close"][i]
        if any(v is None or not math.isfinite(v) for v in (o, h, l, c)):
            continue
        d = datetime.fromtimestamp(t, IST).strftime("%Y-%m-%d")
        if out and out[-1]["d"] == d:
            out[-1].update(h=max(out[-1]["h"], h), l=min(out[-1]["l"], l), c=c)
        else:
            out.append({"d": d, "h": h, "c": c})
    return out

def compute(cs, now):
    if len(cs) < 20:
        return {"err": "short history"}
    frm = (now - timedelta(days=365)).strftime("%Y-%m-%d")
    best = None
    for x in cs:
        if x["d"] >= frm and (best is None or x["h"] > best["h"]):
            best = x
    hd = best["d"] if best else cs[0]["d"]
    rows = [x for x in cs if x["d"] >= hd]
    s, cars = 0.0, []
    for i, x in enumerate(rows):
        s += x["c"]
        cars.append(s / (i + 1))
    win = cars[-N:]
    ups = sum(1 for k in range(1, len(win)) if win[k] > win[k - 1])
    if len(cars) < N:
        sig, tone = "Short History", "grey"
    elif ups == N - 1:
        sig, tone = "Buy/Average Out", "green"
    else:
        sig, tone = "Avoid/Hold", "red"
    c, car = rows[-1]["c"], cars[-1]
    return {"sig": sig, "tone": tone, "car": car, "c": c, "diff": (c / car - 1) * 100,
            "hd": hd, "falling": car < win[0], "days": len(cars)}

def one(code):
    try:
        return code, compute(candles(fetch(code)), datetime.now(IST))
    except Exception as e:
        return code, {"err": str(e)[:60]}

def main():
    codes = [l.strip() for l in open(os.path.join(os.path.dirname(__file__), "stocks.txt")) if l.strip()]
    with ThreadPoolExecutor(6) as ex:
        res = dict(ex.map(one, codes))
    ok = sum(1 for v in res.values() if "err" not in v)
    print(f"ok {ok}/{len(codes)}")
    if ok < len(codes) * 0.5:
        sys.exit("bahu stock fail - file lakhi nathi")
    good = {k: v for k, v in res.items() if "err" not in v}
    out = {"gen": int(time.time() * 1000), "gen_ist": datetime.now(IST).strftime("%Y-%m-%d %H:%M"), "n": ok, "data": good}
    json.dump(out, open("car_data.json", "w"), separators=(",", ":"))

if __name__ == "__main__":
    main()

"""Roz NSE stocks scan karke docs/data.json banata hai. GitHub Actions isse khud chalata hai."""
import io, json, os, sys, time, datetime as dt
import numpy as np, pandas as pd, requests

NIFTY500 = "https://archives.nseindia.com/content/indices/ind_nifty500list.csv"
FALLBACK = "RELIANCE TCS HDFCBANK INFY ICICIBANK SBIN BHARTIARTL ITC LT AXISBANK KOTAKBANK HINDUNILVR MARUTI SUNPHARMA TITAN BAJFINANCE TATAMOTORS NTPC ONGC ADANIPORTS WIPRO HCLTECH ULTRACEMCO ASIANPAINT M&M POWERGRID COALINDIA".split()
MIN_TURNOVER = 1e7  # Rs 1 crore/din se kam traded stocks skip

NSE_ALL = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"
BSE_API = "https://api.bseindia.com/BseIndiaAPI/api/ListofScripData/w?Group=&Scripcode=&industry=&segment=Equity&status=Active"
HDR = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)", "Referer": "https://www.bseindia.com/", "Origin": "https://www.bseindia.com", "Accept": "application/json, text/csv, */*"}
MAX_OUT = 250  # website par sabse achhe itne signals hi rakhte hain

def get(url):
    r = requests.get(url, headers=HDR, timeout=60); r.raise_for_status(); return r

def pick(row, *keys):
    low = {str(k).strip().lower(): v for k, v in row.items()}
    for k in keys:
        v = low.get(k)
        if v not in (None, ""): return str(v).strip()
    return ""

def nse_list():
    """(yahoo_ticker, naam, exchange, isin)"""
    for url in (NSE_ALL, NIFTY500):
        try:
            df = pd.read_csv(io.StringIO(get(url).text)); df.columns = [c.strip() for c in df.columns]
            if "SERIES" in df.columns: df = df[df["SERIES"].astype(str).str.strip() == "EQ"]
            sym = df["SYMBOL"] if "SYMBOL" in df else df["Symbol"]
            isin = df["ISIN NUMBER"] if "ISIN NUMBER" in df else df["ISIN Code"] if "ISIN Code" in df else pd.Series([""] * len(df), index=df.index)
            out = [(str(s).strip() + ".NS", str(s).strip(), "NSE", str(i).strip()) for s, i in zip(sym, isin)]
            if out: return out
        except Exception as e: print("NSE list nahi mili:", url, e)
    return [(s + ".NS", s, "NSE", "") for s in FALLBACK]

def bse_list(skip_isin):
    rows = []
    try:
        data = get(BSE_API).json(); rows = data if isinstance(data, list) else data.get("Table", [])
    except Exception as e:
        print("BSE list nahi mili:", e)
        if os.path.exists("bse_list.csv"): rows = pd.read_csv("bse_list.csv", dtype=str).fillna("").to_dict("records")
    out = []
    for r in rows:
        code = pick(r, "scrip_cd", "scripcode", "code"); name = pick(r, "scrip_id", "security id", "scrip_name") or code
        isin = pick(r, "isin_number", "isin no", "isin")
        if code and not (isin and isin in skip_isin): out.append((code + ".BO", name, "BSE", isin))
    return out

def universe():
    nse = nse_list(); bse = bse_list({x[3] for x in nse if x[3]}); seen = set(); out = []
    for u in nse + bse:
        if u[0] not in seen: seen.add(u[0]); out.append(u)
    print("NSE:", len(nse), "BSE-only:", len(bse)); return out

ema = lambda s, n: s.ewm(span=n, adjust=False).mean()

def prep(d):
    c = d.Close
    d["e20"], d["e50"], d["e200"] = ema(c, 20), ema(c, 50), ema(c, 200)
    ch = c.diff(); g = ch.clip(lower=0).ewm(alpha=1/14, adjust=False).mean(); l = (-ch.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    d["rsi"] = (100 - 100 / (1 + g / l.replace(0, np.nan))).fillna(100).where(g + l > 0, 50)
    m = ema(c, 12) - ema(c, 26); d["hs"] = m - ema(m, 9)
    tr = pd.concat([d.High - d.Low, (d.High - c.shift()).abs(), (d.Low - c.shift()).abs()], axis=1).max(axis=1)
    d["atr"] = tr.ewm(alpha=1/14, adjust=False).mean()
    d["va"] = d.Volume.rolling(20).mean().shift(1)
    d["hh"] = d.High.rolling(20).max().shift(1); d["ll"] = d.Low.rolling(20).min().shift(1)
    return d

def conds(d):
    c = d.Close
    up = pd.concat([(c > d.e50) & (d.e50 > d.e200), d.e20 > d.e50, (d.rsi > 50) & (d.rsi < 72),
                    (d.hs > 0) & (d.hs > d.hs.shift()), d.Volume > 1.2 * d.va, c >= .98 * d.hh], axis=1)
    dn = pd.concat([(c < d.e50) & (d.e50 < d.e200), d.e20 < d.e50, (d.rsi < 50) & (d.rsi > 28),
                    (d.hs < 0) & (d.hs < d.hs.shift()), d.Volume > 1.2 * d.va, c <= 1.02 * d.ll], axis=1)
    return up.fillna(False), dn.fillna(False)

def texts(rsi_v, up):
    if up: return ["Trend upar hai: price 50 aur 200 EMA ke upar", "20 EMA 50 EMA ke upar, short-term momentum accha",
        f"RSI {rsi_v:.0f} strong zone mein, overbought nahi", "MACD histogram positive aur badh raha hai",
        "Volume average se 20% zyada, buyers active", "Price 20-din ke high ke paas ya breakout par"]
    return ["Trend neeche hai: price 50 aur 200 EMA ke neeche", "20 EMA 50 EMA ke neeche, momentum kamzor",
        f"RSI {rsi_v:.0f} weak zone mein, oversold nahi", "MACD histogram negative aur gir raha hai",
        "Volume average se 20% zyada, sellers active", "Price 20-din ke low ke paas ya breakdown par"]

def backtest(d, sc, dirs, dr):
    o, h, l, c, a = (d[k].values for k in ("Open", "High", "Low", "Close", "atr"))
    R, i = [], 200
    while i < len(d) - 22:
        if sc[i] >= 5 and dirs[i] == dr:
            e = o[i + 1]; r = 1.5 * a[i]; sl = e - dr * r; t = e + dr * 2 * r; x = None
            for j in range(i + 1, i + 21):
                hit_sl = l[j] <= sl if dr > 0 else h[j] >= sl
                hit_t = h[j] >= t if dr > 0 else l[j] <= t
                if hit_sl: x = -1; break
                if hit_t: x = 2; break
            if x is None: x = dr * (c[i + 20] - e) / r
            R.append(x - e * 0.002 / r); i += 10
        i += 1
    n = len(R)
    return {"n": n, "win": round(100 * sum(x > 0 for x in R) / n, 1) if n else 0, "avg": round(float(np.mean(R)), 2) if n else 0}

def analyze(name, df):
    d = prep(df[["Open", "High", "Low", "Close", "Volume"]].copy())
    up, dn = conds(d); su, sd = up.sum(axis=1).values, dn.sum(axis=1).values
    dirs = np.where(su >= sd, 1, -1); sc = np.maximum(su, sd); i = len(d) - 1
    if sc[i] < 5: return None
    dr = int(dirs[i]); row = (up if dr > 0 else dn).iloc[i].values; tx = texts(d.rsi.iloc[i], dr > 0)
    e = float(d.Close.iloc[i]); r = 1.5 * float(d.atr.iloc[i]); bt = backtest(d, sc, dirs, dr)
    q = "Data kam" if bt["n"] < 10 else "Bharosemand" if bt["win"] >= 50 and bt["avg"] > .2 else "Kamzor"
    t = d.tail(130); cols = ["Open", "High", "Low", "Close", "Volume", "e20", "e50", "e200"]
    bars = [[str(ix.date())] + [round(float(v), 2) for v in row] for ix, row in zip(t.index, t[cols].values)]
    return {"name": name, "sig": "BUY" if dr > 0 else "SELL", "score": int(sc[i]), "q": q, "bt": bt,
            "e": round(e, 2), "sl": round(e - dr * r, 2), "t1": round(e + dr * 2 * r, 2), "t2": round(e + dr * 3 * r, 2),
            "pass": [x for x, f in zip(tx, row) if f], "fail": [x for x, f in zip(tx, row) if not f], "bars": bars}

def market_mood(yf):
    try:
        d = prep(yf.download("^NSEI", period="2y", progress=False, auto_adjust=True))
        if isinstance(d.columns, pd.MultiIndex): d.columns = d.columns.get_level_values(0)
        c, a, b = d.Close.iloc[-1], d.e50.iloc[-1], d.e200.iloc[-1]
        return "Nifty tezi mein hai (50 aur 200 EMA ke upar)" if c > a > b else "Nifty kamzor hai (50 aur 200 EMA ke neeche), BUY mein savdhaan" if c < a < b else "Nifty mixed hai, dono taraf ke signals dhyan se lo"
    except Exception as e:
        return ""

def main():
    import yfinance as yf
    U = universe(); info = {u[0]: u for u in U}; tick = list(info); out = []; scanned = {"NSE": 0, "BSE": 0}
    for k in range(0, len(tick), 100):
        ch = tick[k:k + 100]; raw = None
        for _ in range(3):
            try: raw = yf.download(ch, period="3y", interval="1d", group_by="ticker", auto_adjust=True, progress=False, threads=True); break
            except Exception as e: print("retry", e); time.sleep(5)
        if raw is None: continue
        for t in ch:
            try:
                df = raw[t].dropna()
                if len(df) < 260 or (dt.date.today() - df.index[-1].date()).days > 6: continue
                if (df.Close * df.Volume).tail(20).mean() < MIN_TURNOVER: continue
                _, name, ex, _ = info[t]; scanned[ex] += 1; res = analyze(name, df)
                if res: res["ex"] = ex; out.append(res)
            except Exception as e: pass
        print(k + len(ch), "/", len(tick), "done,", len(out), "signals", flush=True)
    rank = {"Bharosemand": 0, "Data kam": 1, "Kamzor": 2}
    out.sort(key=lambda s: (rank[s["q"]], -s["score"], -s["bt"]["win"])); out = out[:MAX_OUT]
    ist = dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=30)
    meta = {"updated": ist.strftime("%d-%m-%Y %H:%M IST"), "scanned": scanned["NSE"] + scanned["BSE"], "nse": scanned["NSE"], "bse": scanned["BSE"], "market": market_mood(yf)}
    json.dump({"meta": meta, "stocks": out}, open("docs/data.json", "w"), separators=(",", ":"))
    print("Done:", meta["scanned"], "scan hue,", len(out), "signals")

if __name__ == "__main__": main()

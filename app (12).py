# ============================================================
# WINNER V6 — Bollinger Reversal Scanner
# ------------------------------------------------------------
# הרעיון: מניה שוברת מתחת לרצועת בולינגר התחתונה, יורדת שני נרות,
# ואז מופיע הנר הירוק הראשון -> קונים בפתיחה של היום שאחרי.
#
# הקובץ עצמאי לגמרי (לא צריך research.py).
# כלי מחקר בלבד — לא ייעוץ השקעות ולא שולח פקודות לברוקר.
# ============================================================

from datetime import datetime, time as dtime

import numpy as np
import pandas as pd
from zoneinfo import ZoneInfo   # מובנה בפייתון — לא צריך להתקין כלום
import requests
import streamlit as st
import yfinance as yf
import plotly.graph_objects as go
from plotly.subplots import make_subplots

APP_VERSION = "WINNER V6"
IL_TZ = ZoneInfo("Asia/Jerusalem")
NY_TZ = ZoneInfo("America/New_York")


# ============================================================
# הגדרות ברירת מחדל של האסטרטגיה
# ============================================================

DEFAULT_CFG = {
    "bb_window": 20,          # ימים לחישוב בולינגר
    "bb_std": 2.0,            # רוחב הרצועה (סטיות תקן)
    "require_two_red": True,  # חובה שני נרות אדומים ברצף
    # סוג השבירה מתחת לרצועה התחתונה:
    #   full_one  — לפחות נר אדום אחד כולו מתחת לרצועה, כולל הזנבות (ברירת מחדל)
    #   full_both — שני הנרות האדומים כולם מתחת לרצועה
    #   close     — מספיק שהנר נסגר מתחת לרצועה
    "break_mode": "full_one",
    "confirm_window": 3,      # כמה ימים מחכים לנר הירוק אחרי הנר האדום
    "stop_atr_buffer": 0.25,  # הסטופ: מתחת לשפל, פחות רבע מהתנודה היומית (ATR)
    "min_rr": 1.5,            # יחס רווח/סיכון מינימלי
    "min_risk_atr": 0.5,      # סטופ צמוד מדי מעוות את הסטטיסטיקה — מינימום חצי ATR
    "max_hold": 10,           # יציאה אחרי 10 ימי מסחר אם לא הגענו ליעד/סטופ
    "market_filter": True,    # רק כש-SPY מעל ממוצע 200 יום
    "vix_min": None,          # מדד הפחד: רק כש-VIX מעל ערך זה (None = בלי סינון)
    "vix_max": None,          # רק כש-VIX מתחת לערך זה (None = בלי סינון)
    "stock_trend_filter": False,  # רק כשהמניה עצמה מעל ממוצע 200 יום
    "cost_bps": 10,           # עמלות + החלקה, הלוך-חזור (10 = 0.1%)
    "min_price": 5.0,         # בלי מניות זולות מ-5$ (מניות "פני" — תנודתיות ומניפולציות)
    "min_dollar_vol": 5e6,    # מחזור מסחר יומי ממוצע של לפחות 5 מיליון $ — אפשר באמת לקנות ולמכור
}

UNIVERSE_60 = [
    "AAPL", "MSFT", "NVDA", "AMD", "AMZN", "META", "GOOGL", "TSLA", "AVGO", "NFLX",
    "JPM", "BAC", "GS", "XOM", "CVX", "LLY", "JNJ", "WMT", "HD", "COST",
    "BA", "CAT", "DIS", "UBER", "PLTR", "CRM", "ORCL", "QCOM", "MU", "SPY",
    "ADBE", "INTC", "AMAT", "LRCX", "KLAC", "PANW", "CRWD", "SNOW", "NET", "ABNB",
    "BKNG", "COIN", "HOOD", "MSTR", "WFC", "C", "MS", "UNH", "ABBV", "MRK",
    "LOW", "NKE", "GE", "MMM", "TMO", "PEP", "KO", "MCD", "SBUX", "PYPL",
]

SP500_URL = (
    "https://raw.githubusercontent.com/datasets/s-and-p-500-companies/"
    "05a928d03abe805698f08446c355c3718c2d55dd/data/constituents.csv"
)
SP500_SECONDARY = {"GOOG", "FOX", "NWS"}

NASDAQ100_URL = "https://en.wikipedia.org/wiki/Nasdaq-100"
# גיבוי: רשימת Nasdaq-100 נכון לדצמבר 2026 (משמשת רק אם ויקיפדיה לא נטענת)
NASDAQ100_BACKUP = [
    "ADBE", "AMD", "ABNB", "ALNY", "GOOGL", "AMZN", "AEP", "AMGN", "ADI", "AAPL", "AMAT", "APP",
    "ARM", "ASML", "ALAB", "ADSK", "ADP", "AXON", "BKR", "BKNG", "AVGO", "CDNS", "CTAS", "CSCO", "CCEP",
    "CMCSA", "CEG", "CPRT", "CRWV", "COST", "CRWD", "CSX", "DDOG", "DXCM", "FANG", "DASH", "EA", "EXC",
    "FAST", "FER", "FTNT", "GEHC", "GILD", "HON", "IDXX", "INTC", "INTU", "ISRG", "KDP", "KLAC", "KHC",
    "LRCX", "LIN", "LITE", "MAR", "MRVL", "MELI", "META", "MCHP", "MU", "MSFT", "MSTR", "MDLZ", "MPWR",
    "MNST", "NBIS", "NFLX", "NVDA", "NXPI", "ORLY", "ODFL", "PCAR", "PLTR", "PANW", "PAYX", "PYPL", "PDD",
    "PEP", "QCOM", "REGN", "RKLB", "ROP", "ROST", "SNDK", "STX", "SHOP", "SBUX", "SNPS", "TMUS", "TTWO",
    "TER", "TSLA", "TXN", "TRI", "VRTX", "WMT", "WBD", "WDC", "WDAY", "XEL",
]
# רשימות שמתעדכנות אוטומטית כל יום לפי ההחזקות של קרנות IWM ו-QQQ
R2K_GITHUB_URL = "https://raw.githubusercontent.com/major/index-etfs/main/tickers/iwm.txt"
N100_GITHUB_URL = "https://raw.githubusercontent.com/major/index-etfs/main/tickers/qqq.txt"
RUSSELL2000_URL = (
    "https://www.ishares.com/us/products/239710/ishares-russell-2000-etf/"
    "1467271812596.ajax?fileType=csv&fileName=IWM_holdings&dataType=fund"
)
BROWSER_HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                                 "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"}


def clean_symbol(s):
    s = str(s).strip().upper().replace(".", "-").replace("/", "-").replace(" ", "-")
    return s if s and s.replace("-", "").isalpha() and len(s) <= 7 else ""


def parse_ishares_holdings(text):
    """קובץ ההחזקות של iShares: כמה שורות כותרת, ואז טבלה שמתחילה ב-Ticker."""
    lines = text.splitlines()
    start = next((i for i, ln in enumerate(lines) if ln.lstrip('\ufeff"').startswith("Ticker")), None)
    if start is None:
        return []
    from io import StringIO
    df = pd.read_csv(StringIO("\n".join(lines[start:])), on_bad_lines="skip")
    if "Ticker" not in df.columns:
        return []
    if "Asset Class" in df.columns:
        df = df[df["Asset Class"].astype(str).str.strip() == "Equity"]
    syms = [clean_symbol(x) for x in df["Ticker"]]
    return list(dict.fromkeys([x for x in syms if x]))


# ============================================================
# ENGINE — חישובים טהורים (בלי ממשק). כל החלטה משתמשת רק
# בנרות שכבר נסגרו עד אותו יום. אין הצצה לעתיד.
# ============================================================

def clean_ohlcv(df):
    """ניקוי נתונים: עמודות, ערכים חסרים, מחירים לא חוקיים, כפילויות."""
    cols = ["Open", "High", "Low", "Close", "Volume"]
    if df is None or df.empty or not all(c in df.columns for c in cols):
        return pd.DataFrame()
    d = df[cols].apply(pd.to_numeric, errors="coerce")
    d = d.dropna(subset=["Open", "High", "Low", "Close"])
    d = d[(d[["Open", "High", "Low", "Close"]] > 0).all(axis=1)]
    idx = pd.to_datetime(d.index)
    if getattr(idx, "tz", None) is not None:
        idx = idx.tz_localize(None)
    d.index = idx.normalize()
    d = d[~d.index.duplicated(keep="last")].sort_index()
    return d.astype("float32")   # חוסך חצי זיכרון כשסורקים אלפי מניות


def drop_unclosed_bar(df, now_ny=None):
    """אם הבורסה בניו יורק עוד פתוחה היום — מוחקים את הנר של היום (הוא עוד לא סופי)."""
    if df is None or df.empty:
        return df
    now_ny = now_ny or datetime.now(NY_TZ)
    last_day = df.index[-1].date()
    if last_day >= now_ny.date() and now_ny.time() < dtime(16, 15):
        return df.iloc[:-1]
    return df


def add_indicators(df, cfg):
    d = df.copy()
    c, o, h, l = d["Close"], d["Open"], d["High"], d["Low"]
    w, k = int(cfg["bb_window"]), float(cfg["bb_std"])

    mid = c.rolling(w).mean()
    sd = c.rolling(w).std(ddof=0)
    d["BB_MID"] = mid
    d["BB_LOW"] = mid - k * sd
    d["BB_UP"] = mid + k * sd
    d["SMA200"] = c.rolling(200).mean()

    prev_c = c.shift(1)
    tr = pd.concat([h - l, (h - prev_c).abs(), (l - prev_c).abs()], axis=1).max(axis=1)
    d["ATR"] = tr.rolling(14).mean()

    delta = c.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    d["RSI"] = 100 - 100 / (1 + gain / loss.replace(0, np.nan))

    d["RED"] = (c < o) & (c < prev_c)
    d["GREEN"] = (c > o) & (c > prev_c)
    d["BELOW"] = c < d["BB_LOW"]
    d["FULL_BELOW"] = h < d["BB_LOW"]   # כל הנר, כולל הזנב העליון, מתחת לרצועה
    d["DOLLAR_VOL"] = (c * d["Volume"]).rolling(20).mean()
    d["VOL_AVG20"] = d["Volume"].rolling(20).mean().shift(1)   # ממוצע 20 הימים שלפני
    return d


def market_ok_series(spy_df, index):
    """True בימים שבהם SPY נסגר מעל ממוצע 200 יום (מיושר לתאריכי המניה)."""
    if spy_df is None or spy_df.empty:
        return pd.Series(False, index=index)
    c = spy_df["Close"]
    ok = (c > c.rolling(200).mean()).astype(float)
    ok[c.rolling(200).mean().isna()] = np.nan
    ok = ok.reindex(index, method="ffill")
    return ok.fillna(0).astype(bool)


def _simulate_exit(o, h, l, c, e, entry, stop, target, max_hold):
    """מה קרה לעסקה מיום הכניסה. אם סטופ ויעד באותו נר — מניחים סטופ (שמרני)."""
    n = len(c)
    last = min(e + max_hold, n)
    for j in range(e, last):
        hit_stop = l[j] <= stop
        hit_target = h[j] >= target
        if hit_stop:
            # פער פתיחה מתחת לסטופ -> יוצאים במחיר הפתיחה (גרוע יותר)
            px = stop if j == e else min(stop, o[j])
            reason = "סטופ (סטופ ויעד באותו יום)" if hit_target else "סטופ"
            return "CLOSED", j, px, reason
        if hit_target:
            px = target if j == e else max(target, o[j])
            return "CLOSED", j, px, "יעד"
    if last - e >= max_hold:
        return "CLOSED", last - 1, c[last - 1], "זמן (10 ימים)"
    return "OPEN", n - 1, c[n - 1], ""


def vix_series(vix_df, index):
    """ערך VIX של יום הסגירה, מיושר לתאריכי המניה."""
    if vix_df is None or vix_df.empty:
        return pd.Series(np.nan, index=index)
    return vix_df["Close"].reindex(index, method="ffill")


def vix_label(v):
    if not np.isfinite(v):
        return "—"
    if v < 15:
        return "רגוע מאוד"
    if v < 20:
        return "רגוע"
    if v < 30:
        return "חשש"
    return "פחד"


VIX_BUCKETS = [(0, 15, "מתחת ל-15 (רגוע מאוד)"), (15, 20, "15–20 (רגוע)"),
               (20, 30, "20–30 (חשש)"), (30, 999, "30+ (פחד)")]


def trade_features(s0, g, o, l, c, vol, vol_avg, atr, bb_low, bb_up, bb_mid, sma200, spy_ok, setup_low):
    """מאפיינים של כל איתות — כולם ידועים ביום הנר הירוק, בלי הצצה לעתיד."""
    nan = np.nan
    seg = slice(s0, g + 1)
    va = vol_avg[s0]
    vol_ratio = float(np.nanmax(vol[seg]) / va) if np.isfinite(va) and va > 0 else nan
    gaps = [(c[j - 1] - o[j]) / atr[j] for j in range(max(s0, 1), g + 1) if np.isfinite(atr[j]) and atr[j] > 0]
    gap_atr = float(max(gaps)) if gaps else nan
    with np.errstate(invalid="ignore", divide="ignore"):
        depth = (bb_low[seg] - l[seg]) / atr[seg]
    depth_atr = float(np.nanmax(depth)) if np.isfinite(depth).any() else nan
    ref = c[s0 - 5] if s0 >= 5 else c[0]
    return {
        "vol_ratio": vol_ratio,
        "gap_atr": gap_atr,
        "depth_atr": depth_atr,
        "drop_pct": float((setup_low / ref - 1) * 100),
        "bandwidth": float((bb_up[g] - bb_low[g]) / bb_mid[g] * 100) if bb_mid[g] > 0 else nan,
        "above200": float(c[g] > sma200[g]) if np.isfinite(sma200[g]) else nan,
        "spy_up": float(spy_ok[g]) if spy_ok is not None else nan,
    }


def scan_ticker(ticker, raw, spy_df, cfg, start_date=None, vix_df=None):
    """
    עובר על כל הנרות של המניה ומחזיר:
      trades  — כל העסקאות (סגורות / פתוחות / כניסה מחר)
      waiting — אם כרגע יש תבנית שמחכה לנר ירוק
    """
    if raw is None or len(raw) < max(60, int(cfg["bb_window"]) + 20):
        return [], None
    d = add_indicators(raw, cfg)
    spy_ok = market_ok_series(spy_df, d.index).to_numpy() if spy_df is not None and not spy_df.empty else None
    mkt = spy_ok if cfg["market_filter"] else None
    if cfg["market_filter"] and mkt is None:
        mkt = np.zeros(len(d), dtype=bool)
    vix = vix_series(vix_df, d.index).to_numpy(float)
    vmin, vmax = cfg.get("vix_min"), cfg.get("vix_max")

    o, h, l, c = (d[x].to_numpy(float) for x in ["Open", "High", "Low", "Close"])
    red, green = d["RED"].to_numpy(bool), d["GREEN"].to_numpy(bool)
    mode = cfg.get("break_mode", "full_one")
    below = d["BELOW" if mode == "close" else "FULL_BELOW"].to_numpy(bool)
    bb_mid, bb_low = d["BB_MID"].to_numpy(float), d["BB_LOW"].to_numpy(float)
    sma200, atr, rsi = d["SMA200"].to_numpy(float), d["ATR"].to_numpy(float), d["RSI"].to_numpy(float)
    dvol = d["DOLLAR_VOL"].fillna(0).to_numpy(float)
    bb_up = d["BB_UP"].to_numpy(float)
    vol = d["Volume"].to_numpy(float)
    vol_avg = d["VOL_AVG20"].to_numpy(float)
    dates = d.index
    n = len(d)
    start_pos = 0 if start_date is None else int(dates.searchsorted(pd.Timestamp(start_date)))

    cost = float(cfg["cost_bps"]) / 10000.0
    W = int(cfg["confirm_window"])
    trades = []
    armed_until = -1
    setup_start = None
    i = max(1, int(cfg["bb_window"]) + 14)

    while i < n:
        # ---- 1. התבנית: שבירה מתחת לבולינגר + נרות אדומים ----
        if cfg["require_two_red"]:
            if mode == "full_both":
                broke = below[i] and below[i - 1]
            else:
                broke = below[i] or below[i - 1]
            setup = red[i] and red[i - 1] and broke
            this_start = i - 1
        else:
            setup = below[i] and red[i]
            this_start = i
        if setup:
            if armed_until < i - 1 or setup_start is None:
                setup_start = this_start
            armed_until = i + W
            i += 1
            continue

        # ---- 2. הנר הירוק הראשון בתוך החלון ----
        if setup_start is not None and i <= armed_until and green[i]:
            g = i
            s0 = setup_start
            armed_until, setup_start = -1, None

            if g < start_pos or not np.isfinite(atr[g]) or not np.isfinite(bb_mid[g]):
                i += 1
                continue
            if cfg["market_filter"] and not mkt[g]:
                i += 1
                continue
            if cfg["stock_trend_filter"] and not (np.isfinite(sma200[g]) and c[g] > sma200[g]):
                i += 1
                continue
            if vmin is not None and not (np.isfinite(vix[g]) and vix[g] >= vmin):
                i += 1
                continue
            if vmax is not None and not (np.isfinite(vix[g]) and vix[g] < vmax):
                i += 1
                continue
            if c[g] < float(cfg.get("min_price", 0)) or not (dvol[g] >= float(cfg.get("min_dollar_vol", 0))):
                i += 1
                continue

            setup_low = float(np.min(l[s0:g + 1]))
            stop = setup_low - float(cfg["stop_atr_buffer"]) * atr[g]
            min_risk = max(float(cfg.get("min_risk_atr", 0.5)) * atr[g], 1e-9)
            target = float(bb_mid[g])
            base = {
                "ticker": ticker,
                "setup_date": dates[s0],
                "green_date": dates[g],
                "target": target,
                "stop": stop,
                "rsi": float(rsi[g]) if np.isfinite(rsi[g]) else np.nan,
                "dist_to_band_pct": float((c[g] / bb_low[g] - 1) * 100),
                "vix": float(vix[g]) if np.isfinite(vix[g]) else np.nan,
                **trade_features(s0, g, o, l, c, vol, vol_avg, atr, bb_low, bb_up, bb_mid, sma200, spy_ok, setup_low),
            }

            # הנר הירוק הוא הנר האחרון שנסגר -> כניסה מחר בפתיחה
            if g + 1 >= n:
                est_entry = c[g]
                risk, reward = est_entry - stop, target - est_entry
                rr = reward / risk if risk > 0 else np.nan
                if risk >= min_risk and reward > 0 and rr >= cfg["min_rr"]:
                    trades.append({**base, "status": "ENTRY_TOMORROW", "entry_date": pd.NaT,
                                   "entry": est_entry, "rr": rr})
                i += 1
                continue

            e = g + 1
            entry = o[e]
            risk, reward = entry - stop, target - entry
            if risk < min_risk or reward <= 0 or reward / risk < cfg["min_rr"]:
                i += 1
                continue
            rr = reward / risk

            status, x, exit_px, reason = _simulate_exit(o, h, l, c, e, entry, stop, target, int(cfg["max_hold"]))
            gross_r = (exit_px - entry) / risk
            cost_r = cost * entry / risk
            trades.append({
                **base, "status": status, "entry_date": dates[e], "entry": entry, "rr": rr,
                "exit_date": dates[x] if status == "CLOSED" else pd.NaT,
                "exit_price": exit_px, "exit_reason": reason,
                "bars_held": x - e + 1,
                "r": gross_r - cost_r,
                "ret_pct": (exit_px / entry - 1 - cost) * 100,
            })
            if status == "OPEN":
                break
            i = x + 1  # בלי עסקאות חופפות באותה מניה
            continue

        if setup_start is not None and i > armed_until:
            armed_until, setup_start = -1, None
        i += 1

    waiting = None
    if setup_start is not None and armed_until >= n - 1 and n - 1 >= start_pos:
        g = n - 1
        waiting = {
            "ticker": ticker,
            "setup_date": dates[setup_start],
            "days_left": int(armed_until - (n - 1)),
            "close": float(c[g]),
            "needed_close_above": float(c[g]),
            "setup_low": float(np.min(l[setup_start:])),
            "bb_mid": float(bb_mid[g]),
            "rsi": float(rsi[g]) if np.isfinite(rsi[g]) else np.nan,
        }
    return trades, waiting


def random_baseline(raw, max_hold):
    """
    קו ייחוס: כמה הייתה מרוויחה קנייה אקראית באותה מניה
    (מחיר פתיחה -> סגירה אחרי h ימים), לכל h בין 1 ל-max_hold.
    """
    o = raw["Open"].to_numpy(float)
    c = raw["Close"].to_numpy(float)
    out = {}
    for hdays in range(1, max_hold + 1):
        if len(o) <= hdays:
            out[hdays] = np.nan
            continue
        r = c[hdays - 1:] / o[: len(o) - hdays + 1] - 1
        out[hdays] = float(np.nanmean(r) * 100)
    return out


def compute_stats(trades_df, seed=7, n_boot=2000):
    """סטטיסטיקה על עסקאות סגורות + רווח סמך 95% (bootstrap לפי חודשים)."""
    empty = {"trades": 0, "win_rate": np.nan, "avg_r": np.nan, "avg_ret": np.nan,
             "pf": np.nan, "total_r": 0.0, "max_dd_r": 0.0, "avg_hold": np.nan,
             "ci_low": np.nan, "ci_high": np.nan, "baseline_ret": np.nan, "edge_vs_random": np.nan}
    if trades_df is None or trades_df.empty:
        return empty
    t = trades_df[trades_df["status"] == "CLOSED"].copy()
    if t.empty:
        return empty
    t = t.sort_values("exit_date")
    r = t["r"].astype(float)
    wins = r[r > 0].sum()
    losses = -r[r < 0].sum()
    eq = np.concatenate([[0.0], r.cumsum().to_numpy()])
    dd = float(np.max(np.maximum.accumulate(eq) - eq))

    # עסקאות באותו חודש תלויות זו בזו (נפילת שוק פוגעת בכולן) —
    # לכן דוגמים חודשים שלמים ולא עסקאות בודדות. זה נותן תשובה כנה יותר.
    months = pd.to_datetime(t["entry_date"]).dt.to_period("M").astype(str).to_numpy()
    groups = {}
    for m, val in zip(months, r.to_numpy()):
        groups.setdefault(m, []).append(val)
    sums = np.array([np.sum(v) for v in groups.values()])
    counts = np.array([len(v) for v in groups.values()])
    rng = np.random.default_rng(seed)
    ci_low = ci_high = np.nan
    if len(sums) >= 5:
        idx = rng.integers(0, len(sums), size=(n_boot, len(sums)))
        means = sums[idx].sum(axis=1) / counts[idx].sum(axis=1)
        ci_low, ci_high = np.percentile(means, [2.5, 97.5])

    base = pd.to_numeric(t.get("baseline_ret"), errors="coerce") if "baseline_ret" in t else pd.Series(dtype=float)
    baseline = float(base.mean()) if len(base.dropna()) else np.nan
    avg_ret = float(t["ret_pct"].mean())
    return {
        "trades": int(len(t)),
        "win_rate": float((r > 0).mean() * 100),
        "avg_r": float(r.mean()),
        "avg_ret": avg_ret,
        "pf": float(wins / losses) if losses > 0 else np.inf,
        "total_r": float(r.sum()),
        "max_dd_r": dd,
        "avg_hold": float(t["bars_held"].mean()),
        "ci_low": float(ci_low),
        "ci_high": float(ci_high),
        "baseline_ret": baseline,
        "edge_vs_random": avg_ret - baseline if np.isfinite(baseline) else np.nan,
    }


def verdict(stats):
    """מתרגם את המספרים למשפט אחד ברור."""
    n = stats["trades"]
    if n < 30:
        return "⚪", "מעט מדי עסקאות", f"רק {n} עסקאות סגורות. צריך לפחות 30 כדי להסיק משהו."
    lo, avg, edge = stats["ci_low"], stats["avg_r"], stats["edge_vs_random"]
    if np.isfinite(lo) and lo > 0 and (not np.isfinite(edge) or edge > 0):
        return "✅", "נראה יתרון אמיתי", (
            "גם בתרחיש הפסימי (רווח סמך 95%) הרווח הממוצע לעסקה חיובי, "
            "והאסטרטגיה עדיפה על קנייה אקראית באותן מניות.")
    if avg > 0:
        return "🟡", "רווחי — אבל עוד לא מוכח", (
            "בממוצע הרוויח, אבל הטווח הסטטיסטי כולל גם אפס/הפסד. "
            "ייתכן שזה מזל. צריך עוד נתונים או בדיקה קדימה.")
    return "❌", "אין יתרון", "בממוצע העסקאות הפסידו אחרי עמלות. לא כדאי לסחור כך."


def split_by_cutoff(trades_df, frac=0.5):
    """חלוקה לחצי ראשון/שני של התקופה — האם התוצאה יציבה לאורך זמן?"""
    t = trades_df[trades_df["status"] == "CLOSED"]
    if t.empty:
        return t, t, None
    dates = pd.to_datetime(t["entry_date"])
    cut = dates.min() + (dates.max() - dates.min()) * frac
    return t[dates < cut], t[dates >= cut], cut


# ============================================================
# 🧠 מנוע מסקנות — לומד על העבר, נבחן על תקופה שלא ראה
# ============================================================

FACTORS = [
    # (שם בעברית, עמודה, סוג חלוקה, יחידה להצגה)
    ("נפח המסחר בנפילה (פי כמה מהרגיל)", "vol_ratio", "q", "x"),
    ("פער פתיחה בנפילה (סימן לחדשות/דוח)", "gap_atr", "q", " ATR"),
    ("עומק השבירה מתחת לרצועה", "depth_atr", "q", " ATR"),
    ("עוצמת הירידה בימים שלפני", "drop_pct", "q", "%"),
    ("RSI ביום הנר הירוק", "rsi", "q", ""),
    ("מדד הפחד (VIX)", "vix", "vix", ""),
    ("תנודתיות המניה (רוחב הבולינגר)", "bandwidth", "q", "%"),
    ("מחיר המניה", "entry", "q", "$"),
    ("המניה מעל ממוצע 200 יום", "above200", "bool", ""),
    ("השוק (SPY) מעל ממוצע 200 יום", "spy_up", "bool", ""),
    ("מדד", "index", "cat", ""),
]
MIN_LEARN, MIN_TEST = 30, 15
# בודקים עשרות קבוצות — לכן הרף גבוה: t≥2.5 בלמידה וגם t≥1.5 באותו כיוון במבחן.
# בבדיקה על נתונים אקראיים זה מוריד כמעט לאפס "תגליות" שקריות.
T_SIG, T_TEST = 2.5, 1.5


def primary_index(tags):
    tags = str(tags)
    if "Russell 2000" in tags:
        return "Russell 2000 (מניות קטנות)"
    if "S&P 500" in tags or "Nasdaq 100" in tags:
        return "S&P 500 / Nasdaq 100 (מניות גדולות)"
    return "אחר"


def welch_t(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    if len(a) < 2 or len(b) < 2:
        return 0.0
    se = np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    return float((a.mean() - b.mean()) / se) if se > 0 else 0.0


def make_bucketer(learn, col, kind, unit):
    """בונה חלוקה לקבוצות לפי תקופת הלמידה בלבד. מחזיר פונקציה: סדרה -> תוויות."""
    if kind == "bool":
        return lambda x: pd.Series(np.where(x == 1, "כן", np.where(x == 0, "לא", None)), index=x.index)
    if kind == "cat":
        return lambda x: x.astype(str)
    if kind == "vix":
        bins = [-np.inf, 15, 20, 30, np.inf]
        labels = ["מתחת ל-15 (רגוע מאוד)", "15–20 (רגוע)", "20–30 (חשש)", "30+ (פחד)"]
        return lambda x: pd.cut(x, bins, labels=labels, right=False).astype(object)
    vals = pd.to_numeric(learn[col], errors="coerce").dropna()
    if len(vals) < 3 * MIN_LEARN:
        return None
    e1, e2 = vals.quantile([1 / 3, 2 / 3]).to_numpy()
    if not e1 < e2:
        return None
    fmt = (lambda v: f"{v:,.0f}{unit}") if unit == "$" else (lambda v: f"{v:.1f}{unit}")
    labels = [f"נמוך (עד {fmt(e1)})", f"בינוני ({fmt(e1)}–{fmt(e2)})", f"גבוה (מעל {fmt(e2)})"]
    return lambda x: pd.cut(pd.to_numeric(x, errors="coerce"), [-np.inf, e1, e2, np.inf],
                            labels=labels).astype(object)


def analyze_factors(trades_df, learn_frac=0.7):
    """
    לכל גורם: מחלק את העסקאות לקבוצות, ובודק בתקופת הלמידה אם קבוצה מסוימת
    שונה באופן מובהק (t ≥ 2) משאר העסקאות. אחר כך בודק אם ההבדל החזיק גם
    בתקופת המבחן — שהמחשב לא ראה כשקבע את הכללים.
    """
    t = trades_df[trades_df["status"] == "CLOSED"].copy()
    if len(t) < 100:
        return None
    t["entry_date"] = pd.to_datetime(t["entry_date"])
    t = t.sort_values("entry_date").reset_index(drop=True)
    cut = t["entry_date"].iloc[int(len(t) * learn_frac)]
    learn, test = t[t["entry_date"] < cut], t[t["entry_date"] >= cut]
    if len(learn) < 60 or len(test) < 30:
        return None

    rows, rules = [], []
    for name, col, kind, unit in FACTORS:
        if col not in t.columns or t[col].notna().sum() < 2 * MIN_LEARN:
            continue
        bucket = make_bucketer(learn, col, kind, unit)
        if bucket is None:
            continue
        lb, tb = bucket(learn[col]), bucket(test[col])
        labs = [x for x in pd.unique(lb.dropna())]
        if len(labs) == 2:
            labs = labs[:1]   # כן/לא — שתי הקבוצות הן תמונת מראה, בודקים פעם אחת
        for lab in labs:
            in_l, in_t = (lb == lab), (tb == lab)
            n_l, n_t = int(in_l.sum()), int(in_t.sum())
            if n_l < MIN_LEARN or (~in_l).sum() < MIN_LEARN:
                continue
            r_in, r_out = learn.loc[in_l, "r"], learn.loc[~in_l, "r"]
            tstat = welch_t(r_in, r_out)
            t_in = test.loc[in_t, "r"] if n_t else pd.Series(dtype=float)
            t_out = test.loc[~in_t, "r"]
            diff_l = r_in.mean() - r_out.mean()
            diff_t = (t_in.mean() - t_out.mean()) if n_t >= MIN_TEST else np.nan
            ttest = welch_t(t_in, t_out) if n_t >= MIN_TEST else np.nan
            if abs(tstat) >= T_SIG:
                if np.isfinite(ttest) and np.sign(ttest) == np.sign(tstat) and abs(ttest) >= T_TEST:
                    status = "✅ מאושר" if diff_l > 0 else "❌ מאושר (להימנע)"
                elif np.isfinite(diff_t):
                    status = "⚠️ לא החזיק במבחן"
                else:
                    status = "⚪ מעט מדי נתונים במבחן"
            else:
                status = "➖ לא משנה"
            rows.append({
                "גורם": name, "קבוצה": str(lab), "col": col,
                "עסקאות (למידה)": n_l, "ממוצע R (למידה)": r_in.mean(), "שאר (למידה)": r_out.mean(),
                "מובהקות t": tstat, "מובהקות במבחן": ttest,
                "עסקאות (מבחן)": n_t,
                "ממוצע R (מבחן)": t_in.mean() if n_t else np.nan, "שאר (מבחן)": t_out.mean(),
                "תוצאה": status, "diff_l": diff_l, "diff_t": diff_t,
            })
            if abs(tstat) >= T_SIG:
                rules.append({"name": name, "col": col, "label": str(lab), "kind": kind, "unit": unit,
                              "points": 1 if diff_l > 0 else -1, "confirmed": status.startswith(("✅", "❌")),
                              "bucket": bucket})
    table = pd.DataFrame(rows)

    # ציון משולב: נבנה רק מתקופת הלמידה, ונבחן על תקופת המבחן
    def score(df, use):
        sc = pd.Series(0, index=df.index, dtype=int)
        for r in use:
            sc += (r["bucket"](df[r["col"]]) == r["label"]).astype(int) * r["points"]
        return sc

    test = test.copy()
    test["score"] = score(test, rules)
    score_rows = []
    for lbl, mask in [("ציון שלילי (‎-1 ומטה)", test["score"] <= -1), ("ציון 0", test["score"] == 0),
                      ("ציון חיובי (1+)", test["score"] >= 1), ("ציון גבוה (2+)", test["score"] >= 2),
                      ("כל העסקאות", test["score"] > -999)]:
        g = test[mask]
        if len(g):
            score_rows.append({"קבוצה": lbl, "עסקאות": len(g), "אחוז הצלחה": (g["r"] > 0).mean() * 100,
                               "ממוצע R": g["r"].mean(), "רווח ממוצע %": g["ret_pct"].mean()})
    hi, lo = test[test["score"] >= 1], test[test["score"] <= 0]
    score_t = welch_t(hi["r"], lo["r"]) if len(hi) >= MIN_TEST and len(lo) >= MIN_TEST else np.nan

    return {"table": table, "rules": rules, "cut": cut, "n_learn": len(learn), "n_test": len(test),
            "score_table": pd.DataFrame(score_rows), "score_t": score_t,
            "hi_avg": hi["r"].mean() if len(hi) else np.nan, "lo_avg": lo["r"].mean() if len(lo) else np.nan,
            "n_hi": len(hi), "test_avg": test["r"].mean()}


def score_signals(df, rules):
    """ציון איכות לאיתותים חדשים לפי הכללים שאושרו (למידה + מבחן)."""
    use = [r for r in rules if r["confirmed"]]
    out_score, out_why = [], []
    for _, row in df.iterrows():
        sc, why = 0, []
        one = pd.DataFrame([row])
        for r in use:
            if r["col"] in one.columns and (r["bucket"](one[r["col"]]) == r["label"]).iloc[0]:
                sc += r["points"]
                why.append(("👍 " if r["points"] > 0 else "👎 ") + f"{r['name']}: {r['label']}")
        out_score.append(sc)
        out_why.append(" • ".join(why) if why else "—")
    return out_score, out_why


def write_conclusions(stats, res):
    """הופך את כל המספרים לרשימת מסקנות בעברית פשוטה."""
    lines = []
    if res is None:
        return ["⚪ אין מספיק עסקאות סגורות (צריך לפחות 100) כדי להסיק מסקנות על הגורמים."]
    tbl = res["table"]
    good = tbl[tbl["תוצאה"] == "✅ מאושר"].sort_values("diff_t", ascending=False)
    bad = tbl[tbl["תוצאה"] == "❌ מאושר (להימנע)"].sort_values("diff_t")
    fake = tbl[tbl["תוצאה"] == "⚠️ לא החזיק במבחן"]
    for _, r in good.iterrows():
        lines.append(f"✅ **{r['גורם']} — {r['קבוצה']}:** איתותים כאלה הרוויחו בממוצע "
                     f"{r['ממוצע R (למידה)']:+.2f}R מול {r['שאר (למידה)']:+.2f}R בשאר, "
                     f"וגם בתקופה שהמחשב לא ראה: {r['ממוצע R (מבחן)']:+.2f}R מול {r['שאר (מבחן)']:+.2f}R.")
    for _, r in bad.iterrows():
        lines.append(f"❌ **להימנע — {r['גורם']}: {r['קבוצה']}.** איתותים כאלה היו חלשים יותר "
                     f"({r['ממוצע R (למידה)']:+.2f}R מול {r['שאר (למידה)']:+.2f}R), וזה חזר גם במבחן "
                     f"({r['ממוצע R (מבחן)']:+.2f}R).")
    if not len(good) and not len(bad):
        lines.append("➖ **אף גורם לא הראה השפעה יציבה.** כלומר — התוצאה של האסטרטגיה לא משתפרת "
                     "כשמסננים לפי נפח, פער, VIX וכו'. זו גם מסקנה חשובה: אין טעם לסבך.")
    for _, r in fake.iterrows():
        lines.append(f"⚠️ {r['גורם']} — {r['קבוצה']}: נראה חשוב בתקופת הלמידה, אבל **לא החזיק** "
                     f"בתקופה החדשה. כנראה מקרי — לא לסמוך עליו.")
    if np.isfinite(res["score_t"]):
        if res["score_t"] >= T_SIG and res["hi_avg"] > res["lo_avg"]:
            lines.append(f"🎯 **הציון המשולב עובד:** בתקופה שהמחשב לא ראה, איתותים עם ציון חיובי הרוויחו "
                         f"{res['hi_avg']:+.2f}R בממוצע, לעומת {res['lo_avg']:+.2f}R לשאר. "
                         f"כדאי להתמקד באיתותים עם ציון 1 ומעלה.")
        elif res["hi_avg"] > res["lo_avg"]:
            lines.append(f"🟡 **הציון המשולב עוזר מעט** ({res['hi_avg']:+.2f}R מול {res['lo_avg']:+.2f}R במבחן), "
                         f"אבל ההבדל עוד לא מובהק. אפשר להשתמש בו בזהירות.")
        else:
            lines.append("❌ **הציון המשולב לא עבד במבחן** — איתותים עם ציון גבוה לא הצליחו יותר. "
                         "עדיף לא לסנן לפיו.")
    return lines


# ============================================================
# 🧩 סריקת מכלול — כל הכיוונים, ציון אחד
# ------------------------------------------------------------
# שלב 1 (כל המניות, מנתוני מחיר): מגמה, מומנטום, חוזק יחסי, סיכון, ירידה בתוך מגמה עולה.
# שלב 2 (המובילות בלבד): דוחות, אנליסטים, איכות החברה, חדשות.
# המשקלות נקבעו מראש לפי גורמים מוכרים במחקר (מומנטום, הפתעה בדוחות, איכות) —
# לא כוונו כדי "להיראות טוב" על העבר.
# ============================================================

HOLI_WEIGHTS = {"tech": 0.50, "earn": 0.20, "analyst": 0.15, "quality": 0.15}
NEWS_RED = ["downgrade", "lawsuit", "sued", "investigation", "probe", "fraud", "bankrupt", "chapter 11",
            "recall", "subpoena", "cuts guidance", "lowers guidance", "lowered guidance", "guidance cut",
            "misses", "missed estimates", "offering", "dilution", "delist", "halted", "short seller",
            "short report", "layoffs", "default", "going concern", "restatement", "plunges", "tumbles"]
NEWS_GOOD = ["upgrade", "beats", "raises guidance", "raised guidance", "record revenue", "approval", "approved",
             "buyback", "repurchase", "partnership", "wins contract", "awarded", "outperform", "price target raised"]


def tech_snapshot(ticker, raw, spy_close):
    """מאפיינים טכניים של מניה ביום המסחר האחרון שנסגר."""
    if raw is None or len(raw) < 130:
        return None
    d = add_indicators(raw, DEFAULT_CFG)
    c = d["Close"].astype(float)
    last = float(c.iloc[-1])
    sma50 = float(c.rolling(50).mean().iloc[-1])
    sma200 = float(d["SMA200"].iloc[-1]) if np.isfinite(d["SMA200"].iloc[-1]) else np.nan
    ret_12_1 = float(c.iloc[-22] / c.iloc[-252] - 1) if len(c) >= 252 else np.nan
    ret_3m = float(c.iloc[-1] / c.iloc[-63] - 1)
    rs_3m = np.nan
    if spy_close is not None and len(spy_close) >= 63:
        sc = spy_close.reindex(c.index, method="ffill")
        if np.isfinite(sc.iloc[-63]) and sc.iloc[-63] > 0:
            rs_3m = ret_3m - float(sc.iloc[-1] / sc.iloc[-63] - 1)
    rsi = float(d["RSI"].iloc[-1])
    uptrend = np.isfinite(sma200) and last > sma200 and sma50 > sma200
    pullback = uptrend and (rsi < 40 or last <= float(d["BB_LOW"].iloc[-1]) * 1.01)
    return {
        "ticker": ticker, "price": last, "sma50": sma50, "sma200": sma200,
        "above200": bool(np.isfinite(sma200) and last > sma200), "golden": bool(np.isfinite(sma200) and sma50 > sma200),
        "ret_12_1": ret_12_1, "ret_3m": ret_3m, "rs_3m": rs_3m, "rsi": rsi,
        "atr_pct": float(d["ATR"].iloc[-1] / last * 100),
        "dollar_vol": float(d["DOLLAR_VOL"].iloc[-1]), "pullback": bool(pullback), "uptrend": bool(uptrend),
        "date": d.index[-1],
    }


def tech_scores(snap):
    """ציון טכני 0–100: דירוג יחסי בתוך כל המניות שנסרקו."""
    df = snap.copy()
    trend = (df["above200"].astype(float) + df["golden"].astype(float)) / 2
    mom = df["ret_12_1"].rank(pct=True).fillna(0.5)
    rs = df["rs_3m"].rank(pct=True).fillna(0.5)
    risk = 1 - df["atr_pct"].rank(pct=True).fillna(0.5)
    df["mom_pct"], df["rs_pct"] = mom, rs
    df["tech"] = (100 * (0.30 * trend + 0.30 * mom + 0.20 * rs + 0.20 * risk)
                  + 15 * df["pullback"].astype(float)).clip(0, 100)
    return df


def _clean_news(items, days=10):
    out = []
    now = pd.Timestamp.now(tz="UTC").tz_localize(None)
    for it in items or []:
        c = it.get("content", it) if isinstance(it, dict) else {}
        title = c.get("title") or ""
        when = c.get("pubDate") or c.get("displayTime") or c.get("providerPublishTime")
        try:
            ts = pd.to_datetime(when, unit="s") if isinstance(when, (int, float)) else pd.to_datetime(when)
            ts = ts.tz_localize(None) if getattr(ts, "tzinfo", None) else ts
        except Exception:
            ts = pd.NaT
        if pd.notna(ts) and (now - ts).days > days:
            continue
        url = ""
        for k in ["canonicalUrl", "clickThroughUrl"]:
            if isinstance(c.get(k), dict) and c[k].get("url"):
                url = c[k]["url"]
                break
        url = url or c.get("link", "")
        prov = c.get("provider", {}).get("displayName", "") if isinstance(c.get("provider"), dict) else c.get("publisher", "")
        if title:
            out.append({"title": title, "date": ts, "url": url, "source": prov})
    return out


def fetch_fundamentals_raw(ticker):
    """שליפת דוחות, אנליסטים, איכות וחדשות למניה אחת. כל חלק שנכשל — פשוט חסר."""
    out = {"ticker": ticker}
    T = yf.Ticker(ticker)
    try:
        info = T.get_info() or {}
    except Exception:
        info = {}
    for k in ["recommendationMean", "numberOfAnalystOpinions", "targetMeanPrice", "currentPrice",
              "profitMargins", "returnOnEquity", "revenueGrowth", "earningsGrowth", "debtToEquity",
              "shortName", "sector", "marketCap"]:
        v = info.get(k)
        out[k] = v if v is not None else np.nan
    try:
        ed = T.get_earnings_dates(limit=8)
    except Exception:
        ed = None
    out["last_surprise"] = out["days_since_report"] = out["days_to_report"] = np.nan
    if ed is not None and not ed.empty:
        ed = ed.copy()
        idx = pd.to_datetime(ed.index)
        ed.index = idx.tz_convert(None) if getattr(idx, "tz", None) is not None else idx
        now = pd.Timestamp.now(tz="UTC").tz_localize(None)
        rep_col = next((c for c in ed.columns if "Reported" in c), None)
        sur_col = next((c for c in ed.columns if "Surprise" in c), None)
        past = ed[ed.index <= now]
        if rep_col is not None:
            past = past[past[rep_col].notna()]
        if not past.empty:
            last = past.sort_index().iloc[-1]
            out["days_since_report"] = (now - past.index.max()).days
            if sur_col is not None and pd.notna(last[sur_col]):
                out["last_surprise"] = float(last[sur_col])
        fut = ed[ed.index > now]
        if not fut.empty:
            out["days_to_report"] = (fut.index.min() - now).days
    try:
        out["news"] = _clean_news(T.get_news(count=10))
    except Exception:
        out["news"] = []
    return out


def fetch_fundamentals_many(tickers, label):
    """שליפה מקבילה, עם זיכרון ל-6 שעות כדי לא להעמיס על Yahoo."""
    from concurrent.futures import ThreadPoolExecutor
    import time as _t
    cache = st.session_state.setdefault("fund_cache", {})
    todo = [t for t in tickers if t not in cache or _t.time() - cache[t][0] > 6 * 3600]
    bar = st.progress(0.0, text=label)
    done = 0
    with ThreadPoolExecutor(max_workers=4) as ex:   # לא להעמיס על Yahoo
        for res in ex.map(fetch_fundamentals_raw, todo):
            cache[res["ticker"]] = (_t.time(), res)
            done += 1
            bar.progress(done / max(len(todo), 1), text=f"{label} • {done}/{len(todo)}")
    bar.empty()
    return {t: cache[t][1] for t in tickers if t in cache}


def holistic_scores(row, f):
    """מחבר הכול לציון 0–100 ולרשימת סיבות בעברית."""
    why, warn = [], []
    parts = {"tech": float(row["tech"])}

    # --- טכני ---
    if row["uptrend"]:
        why.append("📈 מגמה עולה (מעל ממוצע 50 ו-200)")
    elif not row["above200"]:
        warn.append("📉 מתחת לממוצע 200 — מגמה יורדת")
    if row["mom_pct"] >= 0.8:
        why.append(f"🚀 מומנטום שנתי חזק (טופ {100 - row['mom_pct'] * 100:.0f}%)")
    if row["pullback"]:
        why.append("🎯 ירידה זמנית בתוך מגמה עולה — הזדמנות 'לקנות בזול'")

    # --- דוחות ---
    s = f.get("last_surprise", np.nan)
    if np.isfinite(s):
        fresh = f.get("days_since_report", 999) <= 70
        e = 50 + np.clip(s, -30, 30) * (1.5 if fresh else 0.8)
        parts["earn"] = float(np.clip(e, 0, 100))
        if s >= 5:
            why.append(f"📊 הפתיעה לטובה בדוח האחרון ({s:+.0f}% מהתחזית)")
        elif s <= -5:
            warn.append(f"📊 פספסה בדוח האחרון ({s:+.0f}% מהתחזית)")
    dtr = f.get("days_to_report", np.nan)
    if np.isfinite(dtr) and dtr <= 7:
        warn.append(f"⏰ דוח בעוד {int(dtr)} ימים — סיכון לקפיצה חדה לכל כיוון")

    # --- אנליסטים ---
    rm, na = f.get("recommendationMean", np.nan), f.get("numberOfAnalystOpinions", np.nan)
    tgt, px = f.get("targetMeanPrice", np.nan), row["price"]
    if np.isfinite(rm) and np.isfinite(na) and na >= 3:
        upside = (tgt / px - 1) * 100 if np.isfinite(tgt) and px > 0 else 0.0
        a = 0.6 * (5 - rm) / 4 * 100 + 0.4 * (np.clip(upside, -20, 40) + 20) / 60 * 100
        parts["analyst"] = float(np.clip(a, 0, 100))
        word = "קנייה חזקה" if rm <= 1.6 else "קנייה" if rm <= 2.4 else "החזק" if rm <= 3.2 else "מכירה"
        if rm <= 2.4:
            why.append(f"🧑‍💼 {int(na)} אנליסטים: {word}, יעד {upside:+.0f}%")
        elif rm > 3.2:
            warn.append(f"🧑‍💼 אנליסטים ממליצים {word}")

    # --- איכות החברה ---
    pm, roe, rg, de = (f.get(k, np.nan) for k in ["profitMargins", "returnOnEquity", "revenueGrowth", "debtToEquity"])
    if any(np.isfinite(x) for x in [pm, roe, rg, de]):
        q, n = 0.0, 0
        if np.isfinite(pm):
            q += 25 if pm > 0.05 else 12 if pm > 0 else 0; n += 1
        if np.isfinite(roe):
            q += 25 if roe > 0.15 else 12 if roe > 0 else 0; n += 1
        if np.isfinite(rg):
            q += 25 if rg > 0.10 else 12 if rg > 0 else 0; n += 1
        if np.isfinite(de):
            q += 25 if de < 100 else 12 if de < 200 else 0; n += 1
        parts["quality"] = q / n * 4
        if parts["quality"] >= 75:
            why.append("🏢 חברה רווחית, צומחת ועם חוב סביר")
        elif np.isfinite(pm) and pm < 0:
            warn.append("🏢 החברה מפסידה כסף")

    # --- חדשות ---
    news_adj, red, good = 0.0, [], []
    for n_ in f.get("news", []):
        t = n_["title"].lower()
        r = [w for w in NEWS_RED if w in t]
        g = [w for w in NEWS_GOOD if w in t]
        if r:
            red.append(n_["title"])
        elif g:
            good.append(n_["title"])
    news_adj = min(len(good), 2) * 3 - min(len(red), 3) * 5
    if red:
        warn.append(f"📰 {len(red)} כותרות שליליות בימים האחרונים")
    if good:
        why.append(f"📰 {len(good)} כותרות חיוביות בימים האחרונים")

    w = {k: HOLI_WEIGHTS[k] for k in parts}
    total = sum(parts[k] * w[k] for k in parts) / sum(w.values())
    total += news_adj
    if np.isfinite(dtr) and dtr <= 7:
        total -= 10
    return {
        "score": float(np.clip(total, 0, 100)),
        "tech": parts.get("tech"), "earn": parts.get("earn"), "analyst": parts.get("analyst"),
        "quality": parts.get("quality"), "news_adj": news_adj,
        "why": why, "warn": warn, "red_news": red[:3], "good_news": good[:3],
        "coverage": len(parts),
    }


def grade(score):
    if score >= 75:
        return "🟢 מצוין"
    if score >= 60:
        return "🟢 טוב"
    if score >= 45:
        return "🟡 בינוני"
    return "🔴 חלש"


# ============================================================
# DATA — הורדת נתונים מ-Yahoo
# ============================================================

def _split_download(data, tickers):
    out = {}
    if data is None or data.empty:
        return out
    for tk in tickers:
        try:
            if isinstance(data.columns, pd.MultiIndex):
                l0 = set(map(str, data.columns.get_level_values(0)))
                l1 = set(map(str, data.columns.get_level_values(1)))
                if tk in l0:
                    f = data[tk].copy()
                elif tk in l1:
                    f = data.xs(tk, axis=1, level=1).copy()
                else:
                    continue
            else:
                if len(tickers) != 1:
                    continue
                f = data.copy()
            f = clean_ohlcv(f)
            if not f.empty:
                out[tk] = f
        except Exception:
            continue
    return out


@st.cache_data(ttl=1800, show_spinner=False)
def download_chunk(tickers_tuple, period):
    tickers = list(tickers_tuple)
    try:
        data = yf.download(tickers=tickers, period=period, interval="1d", auto_adjust=True,
                           progress=False, threads=True, group_by="ticker")
    except Exception:
        return {}
    return _split_download(data, tickers)


def download_many(tickers, period, label):
    import time
    result = {}
    bar = st.progress(0.0, text=label)
    step = 100
    for s in range(0, len(tickers), step):
        chunk = tickers[s:s + step]
        result.update(download_chunk(tuple(chunk), period))
        done = min(s + step, len(tickers))
        bar.progress(done / len(tickers), text=f"{label} • {done}/{len(tickers)}")
        if len(tickers) > 300:
            time.sleep(0.4)   # לא להעמיס על Yahoo
    # ניסיון שני למניות שלא נטענו (Yahoo לפעמים מגביל)
    missing = [t for t in tickers if t not in result]
    if missing and len(missing) < len(tickers):
        bar.progress(1.0, text=f"{label} • ניסיון חוזר ל-{len(missing)} מניות")
        for s in range(0, len(missing), 50):
            result.update(download_chunk(tuple(missing[s:s + 50]), period))
    bar.empty()
    return {k: drop_unclosed_bar(v) for k, v in result.items() if k in set(tickers)}


@st.cache_data(ttl=1800, show_spinner=False)
def download_spy(period):
    d = download_chunk(("SPY",), period)
    return drop_unclosed_bar(d.get("SPY", pd.DataFrame()))


@st.cache_data(ttl=1800, show_spinner=False)
def download_vix(period):
    d = download_chunk(("^VIX",), period)
    return drop_unclosed_bar(d.get("^VIX", pd.DataFrame()))


@st.cache_data(ttl=86400, show_spinner=False)
def get_sp500():
    try:
        df = pd.read_csv(SP500_URL)
        syms = []
        for s in df["Symbol"]:
            s = str(s).strip().upper().replace(".", "-")
            if s and s not in SP500_SECONDARY:
                syms.append(s)
        syms = list(dict.fromkeys(syms))
        return syms if len(syms) >= 450 else []
    except Exception:
        return []


@st.cache_data(ttl=86400, show_spinner=False)
def get_nasdaq100():
    """מחזיר (רשימה, מקור)."""
    try:
        txt = requests.get(N100_GITHUB_URL, headers=BROWSER_HEADERS, timeout=20).text
        syms = [x for x in dict.fromkeys(clean_symbol(v) for v in txt.split()) if x and x != "GOOG"]
        if 90 <= len(syms) <= 110:
            return syms, "QQQ (מתעדכן יומית)"
    except Exception:
        pass
    try:
        from io import StringIO
        html = requests.get(NASDAQ100_URL, headers=BROWSER_HEADERS, timeout=20).text
        for t in pd.read_html(StringIO(html)):
            if "Ticker" in t.columns and 90 <= len(t) <= 110:
                syms = list(dict.fromkeys(x for x in (clean_symbol(v) for v in t["Ticker"]) if x))
                syms = [x for x in syms if x != "GOOG"]
                if len(syms) >= 90:
                    return syms, "ויקיפדיה (עדכני)"
    except Exception:
        pass
    return list(NASDAQ100_BACKUP), "רשימה שמורה (דצמבר 2026)"


@st.cache_data(ttl=86400, show_spinner=False)
def get_russell2000():
    try:
        txt = requests.get(R2K_GITHUB_URL, headers=BROWSER_HEADERS, timeout=30).text
        syms = [x for x in dict.fromkeys(clean_symbol(v) for v in txt.split()) if x]
        if len(syms) >= 1500:
            return syms
    except Exception:
        pass
    try:
        r = requests.get(RUSSELL2000_URL, headers=BROWSER_HEADERS, timeout=30)
        syms = parse_ishares_holdings(r.text)
        if len(syms) >= 1500:
            return syms
    except Exception:
        pass
    return []


def run_engine(data, spy, cfg, start_date=None, with_baseline=False, vix=None):
    trades, waiting = [], []
    for tk, raw in data.items():
        tr, wt = scan_ticker(tk, raw, spy, cfg, start_date=start_date, vix_df=vix)
        if with_baseline and tr:
            base = random_baseline(raw, int(cfg["max_hold"]))
            for t in tr:
                if t["status"] == "CLOSED":
                    t["baseline_ret"] = base.get(int(t["bars_held"]), np.nan)
        trades.extend(tr)
        if wt:
            waiting.append(wt)
    df = pd.DataFrame(trades)
    if not df.empty:
        df = df.sort_values("green_date", ascending=False).reset_index(drop=True)
    return df, pd.DataFrame(waiting)



# ============================================================
# CHART — גרף נרות ברור לטלפון
# ============================================================

@st.cache_data(ttl=600, show_spinner=False)
def download_hourly(ticker):
    try:
        df = yf.download(ticker, period="60d", interval="1h", auto_adjust=True, progress=False, threads=False)
    except Exception:
        return pd.DataFrame()
    if df is None or df.empty:
        return pd.DataFrame()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    cols = ["Open", "High", "Low", "Close", "Volume"]
    if not all(c in df.columns for c in cols):
        return pd.DataFrame()
    df = df[cols].apply(pd.to_numeric, errors="coerce").dropna(subset=["Open", "High", "Low", "Close"])
    idx = pd.to_datetime(df.index)
    if getattr(idx, "tz", None) is not None:
        idx = idx.tz_convert(NY_TZ).tz_localize(None)
    df.index = idx
    return df[~df.index.duplicated(keep="last")].sort_index()


def to_weekly(daily):
    w = daily.resample("W-FRI").agg({"Open": "first", "High": "max", "Low": "min",
                                     "Close": "last", "Volume": "sum"})
    return w.dropna(subset=["Open", "Close"])


def chart_data(ticker, tf, cfg):
    if tf == "שעתי":
        raw = download_hourly(ticker)
    elif tf == "שבועי":
        daily = download_chunk((ticker,), "5y").get(ticker, pd.DataFrame())
        raw = to_weekly(daily) if not daily.empty else daily
    else:
        raw = drop_unclosed_bar(download_chunk((ticker,), "2y").get(ticker, pd.DataFrame()))
    if raw is None or raw.empty or len(raw) < 25:
        return pd.DataFrame()
    return add_indicators(raw, cfg)


def build_chart(ticker, d, tf, n_bars, trades):
    """
    הגרף מציג רק את הנרות שבטווח שנבחר, בלי רווחים של סופי שבוע,
    והמחירים בציר מותאמים לטווח — כך הנרות גדולים וברורים.
    הגרף נעול לגרירה כדי שלא יזוז כשגוללים בטלפון.
    """
    v = d.tail(n_bars)
    fmt = "%d/%m %H:%M" if tf == "שעתי" else "%d/%m/%y"
    x = v.index.strftime(fmt)
    label_of = dict(zip(v.index, x))

    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.8, 0.2], vertical_spacing=0.02)
    fig.add_trace(go.Candlestick(
        x=x, open=v["Open"], high=v["High"], low=v["Low"], close=v["Close"], name=ticker,
        increasing=dict(line=dict(color="#089981", width=1.3), fillcolor="#089981"),
        decreasing=dict(line=dict(color="#f23645", width=1.3), fillcolor="#f23645"),
        whiskerwidth=0.4,
    ), row=1, col=1)
    for col, color, width, nm in [("BB_UP", "#a0a6b2", 1.1, "BB עליון"), ("BB_MID", "#2962ff", 1.6, "BB אמצע"),
                                  ("BB_LOW", "#a0a6b2", 1.1, "BB תחתון")]:
        fig.add_trace(go.Scatter(x=x, y=v[col], mode="lines", name=nm, line=dict(width=width, color=color),
                                 hoverinfo="skip"), row=1, col=1)

    y_lo = float(np.nanmin([v["Low"].min(), v["BB_LOW"].min()]))
    y_hi = float(np.nanmax([v["High"].max(), v["BB_UP"].max()]))

    if trades:
        t = pd.DataFrame(trades)
        sig = t[pd.to_datetime(t["green_date"]).isin(v.index)]
        if not sig.empty:
            gd = pd.to_datetime(sig["green_date"])
            fig.add_trace(go.Scatter(
                x=[label_of[g] for g in gd], y=v.loc[gd, "Low"].to_numpy() * 0.99, mode="markers",
                name="איתות", marker=dict(symbol="triangle-up", size=14, color="#089981"),
                hovertemplate="איתות קנייה<extra></extra>"), row=1, col=1)
            y_lo = min(y_lo, float(v.loc[gd, "Low"].min() * 0.985))
        if "exit_date" in t.columns:
            ex = t[(t["status"] == "CLOSED") & pd.to_datetime(t["exit_date"]).isin(v.index)]
            if not ex.empty:
                fig.add_trace(go.Scatter(
                    x=[label_of[e] for e in pd.to_datetime(ex["exit_date"])], y=ex["exit_price"], mode="markers",
                    name="יציאה", marker=dict(size=12, symbol="x", color=np.where(ex["r"] > 0, "#089981", "#f23645")),
                    hovertemplate=[f"יציאה: {r:+.2f}R<extra></extra>" for r in ex["r"]]), row=1, col=1)
        last = t.iloc[-1]
        if last["status"] in ("OPEN", "ENTRY_TOMORROW"):
            for y, color, lbl in [(last["target"], "#089981", "יעד"), (last["entry"], "#2962ff", "כניסה"),
                                  (last["stop"], "#f23645", "סטופ")]:
                fig.add_hline(y=y, line_dash="dash", line_width=1.5, line_color=color,
                              annotation_text=lbl, annotation_position="top left", row=1, col=1)
                y_lo, y_hi = min(y_lo, y), max(y_hi, y)

    pad = (y_hi - y_lo) * 0.04
    fig.add_trace(go.Scatter(x=x, y=v["RSI"], mode="lines", name="RSI", line=dict(color="#7e57c2", width=1.4),
                             hovertemplate="RSI %{y:.0f}<extra></extra>"), row=2, col=1)
    fig.add_hline(y=30, line_dash="dot", line_color="#bbb", row=2, col=1)
    fig.add_hline(y=70, line_dash="dot", line_color="#bbb", row=2, col=1)

    last_c, prev_c = float(v["Close"].iloc[-1]), float(v["Close"].iloc[-2])
    chg = (last_c / prev_c - 1) * 100
    fig.update_layout(
        title=dict(text=f"<b>{ticker}</b>  {last_c:,.2f}  "
                        f"<span style='color:{'#089981' if chg >= 0 else '#f23645'}'>{chg:+.2f}%</span>",
                   x=0.01, font=dict(size=16)),
        height=560, showlegend=False, dragmode=False, hovermode="x unified",
        paper_bgcolor="#fff", plot_bgcolor="#fff", margin=dict(l=4, r=52, t=44, b=34),
        xaxis_rangeslider_visible=False,
    )
    fig.update_xaxes(type="category", nticks=5, fixedrange=True, showgrid=False, tickfont=dict(size=10), automargin=True)
    fig.update_yaxes(fixedrange=True, gridcolor="#f0f3fa", tickfont=dict(size=10), side="right", automargin=True)
    fig.update_yaxes(range=[y_lo - pad, y_hi + pad], row=1, col=1)
    fig.update_yaxes(range=[0, 100], tickvals=[30, 70], row=2, col=1)
    return fig

# ============================================================
# TELEGRAM
# ============================================================

def get_secret(key, default=""):
    try:
        return st.secrets.get(key, default)
    except Exception:
        return default


def send_telegram(message):
    token = get_secret("BOT_TOKEN")
    chats = get_secret("CHAT_ID")
    if not token or not chats:
        return False
    ok = True
    for cid in [x.strip() for x in str(chats).split(",") if x.strip()]:
        try:
            r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                              data={"chat_id": cid, "text": message}, timeout=10)
            ok = ok and r.ok
        except Exception:
            ok = False
    return ok



def render_chart(tk, cfg, key):
    """גרף מלא למניה אחת — משמש גם בלשונית הגרף וגם מתחת לתוצאות הסריקה."""
    tf = st.radio("סוג נרות", ["שעתי", "יומי", "שבועי"], index=1, horizontal=True, key=f"{key}_tf")
    windows = {
        "שעתי": {"שבוע": 35, "שבועיים": 70, "חודש": 140, "חודשיים": 280},
        "יומי": {"חודש": 22, "3 חודשים": 65, "6 חודשים": 130, "שנה": 252},
        "שבועי": {"3 חודשים": 13, "6 חודשים": 26, "שנה": 52, "שנתיים": 104},
    }[tf]
    win_name = st.radio("טווח זמן", list(windows), index=1, horizontal=True, key=f"{key}_win_{tf}")
    n_bars = windows[win_name]

    d = chart_data(tk, tf, cfg)
    if d is None or d.empty:
        st.warning(f"לא הצלחתי לטעון נתונים עבור {tk}.")
        return
    trades, waiting = [], None
    if tf == "יומי":
        raw_daily = drop_unclosed_bar(download_chunk((tk,), "2y").get(tk, pd.DataFrame()))
        if not raw_daily.empty:
            trades, waiting = scan_ticker(tk, raw_daily, download_spy("2y"), cfg, vix_df=download_vix("2y"))
    fig = build_chart(tk, d, tf, n_bars, trades)
    st.caption("🟩 נר ירוק = עלייה • 🟥 נר אדום = ירידה • קו כחול = אמצע הבולינגר (היעד) • "
               "קווים אפורים = הרצועות • ▲ = איתות קנייה • ✕ = יציאה מעסקה")
    st.plotly_chart(fig, width="stretch", key=f"{key}_fig",
                    config={"displayModeBar": False, "scrollZoom": False, "staticPlot": False})
    if tf != "יומי":
        st.caption("האסטרטגיה מחושבת על נרות יומיים. סימוני האיתותים מופיעים בתצוגה היומית.")
    if waiting:
        st.warning(f"{tk} ממתינה לנר ירוק: נדרשת סגירה ירוקה מעל {waiting['close']:.2f}.")
    if trades:
        n_closed = len([x for x in trades if x["status"] == "CLOSED"])
        st.caption(f"ב-2 השנים האחרונות: {n_closed} עסקאות סגורות במניה הזו.")


def ticker_picker(tickers, key, label="📈 לחץ על מניה כדי לראות גרף"):
    """כפתורי טיקרים. לחיצה פותחת את הגרף מיד מתחת — בלי לחפש."""
    tickers = [t for t in dict.fromkeys(map(str, tickers)) if t]
    if not tickers:
        return None
    if hasattr(st, "pills"):
        chosen = st.pills(label, tickers, selection_mode="single", key=key)
    else:
        chosen = st.radio(label, ["—"] + tickers, horizontal=True, key=key)
        chosen = None if chosen == "—" else chosen
    if chosen:
        with st.container(border=True):
            st.markdown(f"**📈 {chosen}**")
            render_chart(chosen, st.session_state.get("_cfg", DEFAULT_CFG), key=f"{key}_{chosen}")
    return chosen


# ============================================================
# UI
# ============================================================

def main():
    st.set_page_config(page_title="WINNER V6", page_icon="⚡", layout="wide")

    st.markdown("""
    <style>
    [data-testid="stAppViewContainer"] .main .block-container {direction:rtl;text-align:right;max-width:1400px;}
    [data-testid="stSidebar"] {direction:rtl;text-align:right;}
    div[data-testid="stDataFrame"], div[data-testid="stPlotlyChart"] {direction:ltr;}
    .big-verdict {border-radius:16px;padding:18px 20px;margin:8px 0 14px 0;border:1px solid #e0e3eb;background:#fff;}
    .big-verdict h2 {margin:0 0 6px 0;font-size:1.5rem;}
    .big-verdict p {margin:0;color:#555;font-size:1rem;}
    .rule-box {background:#f6f8ff;border:1px solid #cdd9ff;border-radius:12px;padding:12px 14px;line-height:1.9;}
    </style>
    """, unsafe_allow_html=True)

    # ---------- סיסמה ----------
    pwd = get_secret("APP_PASSWORD")
    if pwd and not st.session_state.get("authenticated"):
        st.title("⚡ WINNER")
        p = st.text_input("סיסמה", type="password")
        if st.button("כניסה"):
            if p == pwd:
                st.session_state.authenticated = True
                st.rerun()
            else:
                st.error("סיסמה שגויה")
        st.stop()

    # ---------- הגדרות ----------
    st.sidebar.title("⚡ WINNER V6")
    with st.sidebar.expander("⚙️ הגדרות (בולינגר + סינון מניות)", expanded=False):
        st.caption("ברירות המחדל נקבעו מראש. אל תשנה אותן כדי שהבדיקה 'תיראה טוב' — זה הופך את התוצאה ללא אמינה.")
        cfg = dict(DEFAULT_CFG)
        modes = {"נר אדום אחד כולו מתחת לרצועה (כולל זנבות)": "full_one",
                 "שני הנרות כולם מתחת לרצועה": "full_both",
                 "מספיק סגירה מתחת לרצועה": "close"}
        cfg["break_mode"] = modes[st.selectbox("סוג השבירה", list(modes), index=0)]
        cfg["require_two_red"] = st.toggle("חובה שני נרות אדומים", value=True)
        cfg["confirm_window"] = st.selectbox("ימים לחכות לנר ירוק", [1, 2, 3, 4, 5], index=2)
        cfg["min_rr"] = st.selectbox("יחס רווח/סיכון מינימלי", [1.0, 1.25, 1.5, 2.0, 2.5, 3.0], index=2)
        cfg["max_hold"] = st.selectbox("מקסימום ימים בעסקה", [5, 10, 15, 20], index=1)
        cfg["market_filter"] = st.toggle("רק כש-SPY מעל ממוצע 200", value=True)
        cfg["stock_trend_filter"] = st.toggle("רק כשהמניה מעל ממוצע 200", value=False)
        cfg["cost_bps"] = st.selectbox("עמלות+החלקה הלוך-חזור (bps)", [0, 5, 10, 20, 30], index=2)
        cfg["min_price"] = float(st.selectbox("מחיר מניה מינימלי ($)", [1, 3, 5, 10], index=2))
        dv = {"1 מיליון $": 1e6, "5 מיליון $": 5e6, "20 מיליון $": 2e7}
        cfg["min_dollar_vol"] = dv[st.selectbox("מחזור מסחר יומי מינימלי", list(dv), index=1)]
        vmin = st.selectbox("😨 מדד הפחד: רק כש-VIX לפחות", ["בלי סינון", 15, 20, 25, 30], index=0)
        vmax = st.selectbox("😨 מדד הפחד: רק כש-VIX מתחת ל-", ["בלי סינון", 20, 25, 30, 40], index=0)
        cfg["vix_min"] = None if vmin == "בלי סינון" else float(vmin)
        cfg["vix_max"] = None if vmax == "בלי סינון" else float(vmax)
        st.caption("עדיף קודם להריץ בדיקה היסטורית בלי סינון, ולראות בטבלת 'לפי מדד הפחד' איפה האסטרטגיה עובדת.")

    st.session_state["_cfg"] = cfg
    st.sidebar.markdown("**📋 אילו מניות לסרוק**")
    pick = st.sidebar.multiselect(
        "מדדים", ["Nasdaq 100", "S&P 500", "Russell 2000", "60 המניות"],
        default=["Nasdaq 100", "S&P 500", "Russell 2000"], label_visibility="collapsed")
    custom = st.sidebar.text_area("טיקרים נוספים (לא חובה, מופרדים בפסיק)", "")
    r2k_file = None
    if "Russell 2000" in pick:
        with st.sidebar.expander("Russell 2000 לא נטען?"):
            st.caption("אפשר להוריד ידנית את קובץ ההחזקות של IWM מאתר iShares "
                       "(Holdings → Detailed Holdings and Analytics) ולהעלות אותו כאן.")
            r2k_file = st.file_uploader("קובץ IWM_holdings.csv", type=["csv"])

    def get_universe():
        """מחזיר רשימת טיקרים, ושומר לכל טיקר לאיזה מדד הוא שייך."""
        tags = {}

        def add(lst, name):
            for t in lst:
                tags.setdefault(t, []).append(name)

        if "Nasdaq 100" in pick:
            n100, src = get_nasdaq100()
            add(n100, "Nasdaq 100")
            if "שמורה" in src:
                st.info(f"Nasdaq 100: {src}")
        if "S&P 500" in pick:
            sp = get_sp500()
            if sp:
                add(sp, "S&P 500")
            else:
                st.warning("לא הצלחתי לטעון את רשימת S&P 500.")
        if "Russell 2000" in pick:
            r2k = []
            if r2k_file is not None:
                r2k = parse_ishares_holdings(r2k_file.getvalue().decode("utf-8", errors="ignore"))
            if not r2k:
                r2k = get_russell2000()
            if r2k:
                add(r2k, "Russell 2000")
            else:
                st.warning("לא הצלחתי לטעון את רשימת Russell 2000. אפשר להעלות את הקובץ ידנית בתפריט הצד.")
        if "60 המניות" in pick:
            add(UNIVERSE_60, "60")
        add([clean_symbol(x) for x in custom.split(",") if clean_symbol(x)], "שלי")
        st.session_state.ticker_tags = {k: ", ".join(v) for k, v in tags.items()}
        return list(tags)

    def show_universe_counts():
        tags = st.session_state.get("ticker_tags", {})
        parts = []
        for name in ["Nasdaq 100", "S&P 500", "Russell 2000", "60", "שלי"]:
            n = sum(1 for v in tags.values() if name in v.split(", "))
            if n:
                parts.append(f"{name}: {n}")
        st.caption(" • ".join(parts) + f" • סה״כ מניות שונות: {len(tags)}")

    def tag_of(t):
        return st.session_state.get("ticker_tags", {}).get(t, "")

    # ---------- כותרת + חוקי האסטרטגיה ----------
    st.markdown("## ⚡ WINNER V6")
    vix_rule_txt = ""
    if cfg["vix_min"]:
        vix_rule_txt += f" • רק כש-VIX לפחות {cfg['vix_min']:.0f}"
    if cfg["vix_max"]:
        vix_rule_txt += f" • רק כש-VIX מתחת ל-{cfg['vix_max']:.0f}"
    if cfg["break_mode"] == "close":
        brk = "נסגר"
    else:
        brk = "<b>כולו</b> (כולל הזנבות) נמצא"
    if cfg["require_two_red"]:
        who = "שניהם" if cfg["break_mode"] == "full_both" else "לפחות אחד מהם"
        two_red_txt = (f"<b>שני נרות אדומים</b> ברצף (נסגרים מתחת לפתיחה ומתחת לאתמול), "
                       f"ו{who} {brk.replace('נמצא', 'נמצאים') if who == 'שניהם' else brk}")
    else:
        two_red_txt = f"נר אדום ש{brk}"
    tab_scan, tab_holi, tab_test, tab_brain, tab_chart, tab_help = st.tabs(
        ["🔎 סריקת בולינגר", "🧩 סריקת מכלול", "📊 בדיקה היסטורית (בולינגר)", "🧠 מסקנות בולינגר",
         "📈 גרף", "❓ הסבר"])

    # ======================================================
    # סורק היום
    # ======================================================
    with tab_scan:
        st.markdown(f"""<div class="rule-box">
        1️⃣ {two_red_txt} <b>מתחת לרצועת הבולינגר התחתונה</b><br>
        2️⃣ תוך {cfg['confirm_window']} ימים — <b>הנר הירוק הראשון</b> (נסגר מעל הפתיחה ומעל אתמול)<br>
        3️⃣ <b>כניסה</b> בפתיחה של היום שאחרי • <b>סטופ</b> מתחת לשפל של הירידה • <b>יעד</b> קו האמצע של הבולינגר<br>
        4️⃣ רק אם הרווח האפשרי ≥ {cfg['min_rr']} × הסיכון • יציאה אחרי {cfg['max_hold']} ימים לכל היותר
        {'• רק כשהשוק (SPY) מעל ממוצע 200 יום' if cfg['market_filter'] else ''}
        {vix_rule_txt}
        </div>""", unsafe_allow_html=True)
        st.caption("משתמשים רק בנרות יומיים שנסגרו. בזמן שהבורסה בניו יורק פתוחה, הנר של היום לא נספר.")

        spy_now = download_spy("2y")
        if not spy_now.empty:
            sc = spy_now["Close"]
            sma = sc.rolling(200).mean().iloc[-1]
            ok = sc.iloc[-1] > sma
            vx = download_vix("2y")
            vnow = float(vx["Close"].iloc[-1]) if not vx.empty else np.nan
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("מצב השוק", "🟢 פתוח לאסטרטגיה" if ok else "🔴 חסום (SPY מתחת ל-200)")
            c2.metric("SPY", f"{sc.iloc[-1]:.2f}")
            c3.metric("ממוצע 200", f"{sma:.2f}")
            c4.metric("😨 מדד הפחד (VIX)", f"{vnow:.1f} • {vix_label(vnow)}" if np.isfinite(vnow) else "N/A")
            st.caption(f"נר סגור אחרון: {spy_now.index[-1].date()}")

        if st.button("🔎 הרץ סריקת בולינגר", type="primary", width="stretch"):
            tickers = get_universe()
            show_universe_counts()
            data = download_many(tickers, "2y", "מוריד נתונים")
            spy = download_spy("2y")
            recent = pd.Timestamp.today().normalize() - pd.Timedelta(days=45)
            trades, waiting = run_engine(data, spy, cfg, start_date=recent, vix=download_vix("2y"))
            st.session_state.scan = {
                "trades": trades, "waiting": waiting, "loaded": len(data), "total": len(tickers),
                "time": datetime.now(IL_TZ).strftime("%d/%m/%Y %H:%M"),
            }

        scan = st.session_state.get("scan")
        if scan:
            st.caption(f"סריקה: {scan['time']} • נטענו {scan['loaded']}/{scan['total']} מניות")
            tr, wt = scan["trades"], scan["waiting"]

            st.markdown("### 🟢 כניסה מחר בפתיחה")
            st.caption("הנר הירוק הופיע ביום המסחר האחרון. הכניסה, הסטופ והיעד משוערים לפי מחיר הסגירה.")
            tom = tr[tr["status"] == "ENTRY_TOMORROW"] if not tr.empty else pd.DataFrame()
            if tom.empty:
                st.info("אין היום מניה שהשלימה את כל התבנית. זה מצב רגיל — התבנית לא מופיעה כל יום.")
            else:
                show = tom[["ticker", "green_date", "entry", "stop", "target", "rr", "rsi", "vix"]].copy()
                show.insert(1, "מדד", show["ticker"].map(tag_of))
                analysis = (st.session_state.get("bt") or {}).get("analysis")
                if analysis and any(r["confirmed"] for r in analysis["rules"]):
                    tmp = tom.copy()
                    tmp["index"] = tmp["ticker"].map(lambda x: primary_index(tag_of(x)))
                    sc, why = score_signals(tmp, analysis["rules"])
                    show.insert(2, "ציון", sc)
                    show.insert(3, "למה", why)
                    show = show.sort_values("ציון", ascending=False)
                elif analysis is None:
                    st.caption("💡 הרץ בדיקה היסטורית כדי לקבל לכל איתות ציון איכות לפי מה שעבד בעבר.")
                show["סיכון %"] = (1 - show["stop"] / show["entry"]) * 100
                show["פוטנציאל %"] = (show["target"] / show["entry"] - 1) * 100
                show = show.rename(columns={"ticker": "מניה", "green_date": "נר ירוק", "entry": "כניסה משוערת",
                                            "stop": "סטופ", "target": "יעד", "rr": "רווח/סיכון", "rsi": "RSI",
                                            "vix": "VIX"})
                show["נר ירוק"] = pd.to_datetime(show["נר ירוק"]).dt.date
                st.dataframe(show.round(2), hide_index=True, width="stretch")
                ticker_picker(show["מניה"].tolist(), "pick_tomorrow")
                if st.button("📨 שלח לטלגרם"):
                    msg = "🟢 WINNER V6 — כניסה מחר בפתיחה\n" + "\n".join(
                        f"{r['ticker']}: כניסה ~{r['entry']:.2f} | סטופ {r['stop']:.2f} | יעד {r['target']:.2f} | R/R {r['rr']:.2f}"
                        for _, r in tom.iterrows())
                    if send_telegram(msg):
                        st.success("נשלח")
                    else:
                        st.error("לא נשלח — בדוק BOT_TOKEN ו-CHAT_ID")

            st.markdown("### 🟡 ממתינות לנר ירוק")
            st.caption("היו שני נרות אדומים ונר שלם מתחת לבולינגר. אם ייסגר נר ירוק מעל הסגירה הקודמת — זה איתות.")
            if wt.empty:
                st.caption("אין כרגע.")
            else:
                w = wt[["ticker", "setup_date", "close", "setup_low", "bb_mid", "rsi", "days_left"]].copy()
                w.insert(1, "מדד", w["ticker"].map(tag_of))
                w["setup_date"] = pd.to_datetime(w["setup_date"]).dt.date
                w = w.rename(columns={"ticker": "מניה", "setup_date": "תחילת ירידה", "close": "סגירה אחרונה",
                                      "setup_low": "שפל", "bb_mid": "יעד (אמצע)", "rsi": "RSI",
                                      "days_left": "ימים שנותרו"})
                st.dataframe(w.round(2), hide_index=True, width="stretch")
                ticker_picker(w["מניה"].tolist(), "pick_waiting")

            st.markdown("### 📘 עסקאות מהשבועות האחרונים")
            recent_tr = tr[tr["status"].isin(["OPEN", "CLOSED"])] if not tr.empty else pd.DataFrame()
            if recent_tr.empty:
                st.caption("אין.")
            else:
                cols = ["ticker", "status", "green_date", "entry_date", "entry", "stop", "target",
                        "exit_reason", "r", "ret_pct"]
                v = recent_tr[[c for c in cols if c in recent_tr.columns]].copy()
                v["status"] = v["status"].map({"OPEN": "פתוחה", "CLOSED": "נסגרה"})
                for c in ["green_date", "entry_date"]:
                    v[c] = pd.to_datetime(v[c]).dt.date
                st.dataframe(v.round(2), hide_index=True, width="stretch")
                ticker_picker(v["ticker"].tolist(), "pick_recent")

    # ======================================================
    # 🧩 סריקת מכלול
    # ======================================================
    with tab_holi:
        st.markdown("#### 🧩 סריקת מכלול — כל הכיוונים, ציון אחד")
        st.markdown('<div class="rule-box">'
                    "<b>שלב 1 — כל המניות:</b> מגמה • מומנטום שנתי • חוזק מול השוק • סיכון • ירידה זמנית בתוך מגמה עולה<br>"
                    "<b>שלב 2 — המובילות:</b> 📊 דוחות (הפתעה, דוח קרוב) • 🧑‍💼 אנליסטים (המלצה, יעד) • "
                    "🏢 איכות החברה (רווחיות, צמיחה, חוב) • 📰 חדשות (כותרות שליליות/חיוביות)"
                    "</div>", unsafe_allow_html=True)
        top_n = st.select_slider("כמה מניות מובילות לבדוק לעומק בשלב 2", [20, 40, 80], value=40)
        st.caption("שלב 2 שולף נתונים לכל מניה בנפרד, ולכן נעשה רק על המובילות. 40 מניות ≈ דקה-שתיים.")

        if st.button("🧩 הרץ סריקת מכלול", type="primary", width="stretch"):
            tickers = get_universe()
            show_universe_counts()
            data = download_many(tickers, "2y", "שלב 1: מוריד מחירים")
            spy = download_spy("2y")
            spy_close = spy["Close"] if not spy.empty else None
            snaps = []
            with st.spinner("שלב 1: מדרג את כל המניות..."):
                for tk, raw in data.items():
                    try:
                        sn = tech_snapshot(tk, raw, spy_close)
                    except Exception:
                        sn = None
                    if sn and sn["price"] >= cfg["min_price"] and sn["dollar_vol"] >= cfg["min_dollar_vol"]:
                        snaps.append(sn)
            if not snaps:
                st.error("לא נמצאו מניות עם נתונים תקינים.")
            else:
                ranked = tech_scores(pd.DataFrame(snaps)).sort_values("tech", ascending=False)
                top = ranked.head(top_n)
                funds = fetch_fundamentals_many(top["ticker"].tolist(), "שלב 2: דוחות, אנליסטים וחדשות")
                rows = []
                for _, r in top.iterrows():
                    h = holistic_scores(r, funds.get(r["ticker"], {}))
                    f = funds.get(r["ticker"], {})
                    rows.append({**r.to_dict(), **h, "name": f.get("shortName", ""), "sector": f.get("sector", ""),
                                 "days_to_report": f.get("days_to_report", np.nan)})
                res_df = pd.DataFrame(rows).sort_values("score", ascending=False).reset_index(drop=True)
                vx = download_vix("2y")
                st.session_state.holi = {
                    "df": res_df, "n_all": len(data), "n_ranked": len(ranked),
                    "time": datetime.now(IL_TZ).strftime("%d/%m/%Y %H:%M"),
                    "spy_ok": bool(spy_close is not None and spy_close.iloc[-1] > spy_close.rolling(200).mean().iloc[-1]),
                    "vix": float(vx["Close"].iloc[-1]) if not vx.empty else np.nan,
                }

        holi = st.session_state.get("holi")
        if holi:
            df_h = holi["df"]
            st.caption(f"סריקה: {holi['time']} • נבדקו {holi['n_ranked']:,} מניות סחירות מתוך {holi['n_all']:,} • "
                       f"{len(df_h)} המובילות נבדקו לעומק")

            # ---- המסקנה ----
            vxv = holi["vix"]
            if holi["spy_ok"] and (not np.isfinite(vxv) or vxv < 20):
                mkt = "🟢 השוק במגמה עולה ורגוע — סביבה נוחה לקניות."
            elif holi["spy_ok"]:
                mkt = f"🟡 השוק במגמה עולה אבל יש חשש (VIX {vxv:.0f}) — להקטין גודל פוזיציות."
            else:
                mkt = "🔴 השוק מתחת לממוצע 200 — סביבה מסוכנת. גם מניות עם ציון גבוה נוטות ליפול עם השוק."
            best = df_h[df_h["score"] >= 60].head(5)
            st.markdown("##### 🧠 המסקנה")
            st.markdown(f"**מצב השוק:** {mkt}")
            if best.empty:
                st.markdown("**אין היום מניה עם ציון 60+.** אף מניה לא מצטיינת בכל הכיוונים — לפעמים הכי נכון לחכות.")
            else:
                names = ", ".join(f"**{t}** ({sc:.0f})" for t, sc in zip(best["ticker"], best["score"]))
                st.markdown(f"**המניות החזקות ביותר היום מכל הכיוונים:** {names}")
                common = pd.Series([w.split(" (")[0] for ws in best["why"] for w in ws]).value_counts()
                if not common.empty:
                    st.markdown("**מה משותף להן:** " + " • ".join(common.head(3).index))
            n_warn = int((df_h["warn"].map(len) > 0).sum())
            if n_warn:
                st.caption(f"⚠️ ל-{n_warn} מתוך {len(df_h)} המניות שנבדקו יש לפחות אזהרה אחת (דוח קרוב, חדשות שליליות וכו').")

            # ---- כרטיסים ----
            bol = st.session_state.get("scan")
            bol_set = set()
            if bol and not bol["trades"].empty:
                bol_set = set(bol["trades"].loc[bol["trades"]["status"] == "ENTRY_TOMORROW", "ticker"])
            st.markdown("##### 🏆 10 המובילות")
            for _, r in df_h.head(10).iterrows():
                with st.container(border=True):
                    head = f"**{r['ticker']}** · {r['score']:.0f}/100 · {grade(r['score'])}"
                    if r["ticker"] in bol_set:
                        head += " · ✅ גם איתות בולינגר!"
                    st.markdown(head)
                    sub = " • ".join(x for x in [str(r.get("name") or ""), tag_of(r["ticker"]),
                                                 f"${r['price']:,.2f}"] if x and x != "nan")
                    st.caption(sub)
                    comp = []
                    for k, lbl in [("tech", "טכני"), ("earn", "דוחות"), ("analyst", "אנליסטים"), ("quality", "איכות")]:
                        v = r.get(k)
                        comp.append(f"{lbl} {v:.0f}" if v is not None and np.isfinite(v) else f"{lbl} —")
                    st.caption(" | ".join(comp))
                    for w in r["why"]:
                        st.markdown(f"- {w}")
                    for w in r["warn"]:
                        st.markdown(f"- {w}")
                    for t in r["red_news"]:
                        st.caption(f"📰❗ {t}")
                    open_set = st.session_state.setdefault("holi_open", set())
                    is_open = r["ticker"] in open_set
                    if st.button("✖️ סגור גרף" if is_open else "📈 הצג גרף", key=f"hbtn_{r['ticker']}",
                                 width="stretch"):
                        open_set.symmetric_difference_update({r["ticker"]})
                        st.rerun()
                    if is_open:
                        render_chart(r["ticker"], cfg, key=f"hchart_{r['ticker']}")

            with st.expander("📋 כל המניות שנבדקו לעומק (טבלה)"):
                tbl = df_h[["ticker", "score", "tech", "earn", "analyst", "quality", "news_adj", "price",
                            "rsi", "days_to_report"]].copy()
                tbl.insert(1, "מדד", tbl["ticker"].map(tag_of))
                tbl["סיבות"] = df_h["why"].map(lambda x: " • ".join(x))
                tbl["אזהרות"] = df_h["warn"].map(lambda x: " • ".join(x))
                tbl = tbl.rename(columns={"ticker": "מניה", "score": "ציון", "tech": "טכני", "earn": "דוחות",
                                          "analyst": "אנליסטים", "quality": "איכות", "news_adj": "חדשות",
                                          "price": "מחיר", "days_to_report": "ימים לדוח"})
                st.dataframe(tbl.round(1), hide_index=True, width="stretch")
                ticker_picker(tbl["מניה"].tolist(), "pick_holi_all")
                st.download_button("⬇️ הורד CSV", tbl.to_csv(index=False).encode("utf-8-sig"),
                                   "winner_holistic.csv", "text/csv", width="stretch")

            with st.expander("ℹ️ איך מחושב הציון — ומה חשוב לדעת"):
                st.markdown("""
**הציון (0–100)** = 50% טכני + 20% דוחות + 15% אנליסטים + 15% איכות, ועוד תוספת/הורדה לפי חדשות.
אם חסר נתון (למשל אין אנליסטים), המשקל עובר לשאר הרכיבים. דוח בשבוע הקרוב מוריד 10 נקודות.

**למה דווקא הגורמים האלה?** אלה גורמים שנחקרו הרבה בעולם ונמצאו קשורים לתשואה:
מומנטום (מניות חזקות נוטות להמשיך), הפתעה חיובית בדוח (מניות נוטות להמשיך לעלות שבועות אחרי),
ואיכות (חברות רווחיות עם חוב נמוך יציבות יותר). המשקלות נקבעו מראש — לא "כוונו" על העבר.

**מה חשוב לדעת:**
- את חלק הדוחות, האנליסטים והחדשות **אי אפשר לבדוק היסטורית** עם נתונים חינמיים — Yahoo נותן רק את המצב של היום.
- ניתוח החדשות בודק מילות מפתח בכותרות (באנגלית). הוא מזהה דגלים אדומים, אבל לא "מבין" כתבה.
- נתוני Yahoo לפעמים חסרים או מתעכבים.
- זה כלי לסינון ומחקר — לא המלצה לקנות. לפני החלטה, תמיד להסתכל בגרף ובחדשות עצמן.
""")

    # ======================================================
    # בדיקה היסטורית
    # ======================================================
    with tab_test:
        st.markdown("#### האם התבנית באמת עובדת? בדיקה על שנים אחורה")
        period = st.radio("תקופה", ["5y", "10y"], index=1, horizontal=True,
                          format_func=lambda x: "5 שנים" if x == "5y" else "10 שנים")
        run_variants = st.toggle("השווה גם גרסאות (בלי שני נרות / בלי פילטר שוק / עם מגמת מניה)", value=True)
        st.caption("⏱️ על כל שלושת המדדים (כ-2,500 מניות) הבדיקה לוקחת כמה דקות — בעיקר הורדת הנתונים מ-Yahoo. "
                   "השאר את הדף פתוח.")

        if st.button("📊 הרץ בדיקה היסטורית", type="primary", width="stretch"):
            tickers = get_universe()
            show_universe_counts()
            data = download_many(tickers, period, "מוריד היסטוריה")
            spy = download_spy(period)
            with st.spinner("מריץ את האסטרטגיה על כל המניות..."):
                vix_hist = download_vix(period)
                main_df, _ = run_engine(data, spy, cfg, with_baseline=True, vix=vix_hist)
                variants = {}
                if run_variants:
                    for name, change in [
                        ("בלי תנאי שני הנרות", {"require_two_red": False}),
                        ("שבירה רגילה (רק סגירה מתחת)", {"break_mode": "close"}),
                        ("שני הנרות כולם מתחת", {"break_mode": "full_both"}),
                        ("בלי פילטר שוק (SPY)", {"market_filter": False}),
                        ("+ המניה מעל ממוצע 200", {"stock_trend_filter": True}),
                        ("+ רק כש-VIX לפחות 20", {"vix_min": 20.0}),
                    ]:
                        v_cfg = {**cfg, **change}
                        if v_cfg == cfg:
                            continue
                        variants[name], _ = run_engine(data, spy, v_cfg, with_baseline=True, vix=vix_hist)
            if not main_df.empty:
                main_df["index"] = main_df["ticker"].map(lambda x: primary_index(tag_of(x)))
            with st.spinner("🧠 מנתח את כל הגורמים (למידה + מבחן)..."):
                analysis = analyze_factors(main_df) if not main_df.empty else None
            st.session_state.bt = {"main": main_df, "variants": variants, "period": period,
                                   "loaded": len(data), "total": len(tickers), "analysis": analysis}
            st.success("הבדיקה הסתיימה. המסקנות מחכות בלשונית 🧠 מסקנות.")

        bt = st.session_state.get("bt")
        if bt:
            df = bt["main"]
            s = compute_stats(df)
            icon, title, text = verdict(s)
            st.markdown(f'<div class="big-verdict"><h2>{icon} {title}</h2><p>{text}</p></div>',
                        unsafe_allow_html=True)
            st.caption(f"נבדקו {bt['loaded']}/{bt['total']} מניות • {'10' if bt['period']=='10y' else '5'} שנים • אחרי עמלות של {cfg['cost_bps']/100:.2f}% לעסקה")

            if s["trades"] > 0:
                m1, m2, m3, m4 = st.columns(4)
                m1.metric("עסקאות", s["trades"])
                m2.metric("אחוז הצלחה", f"{s['win_rate']:.1f}%")
                m3.metric("רווח ממוצע לעסקה", f"{s['avg_ret']:+.2f}%")
                m4.metric("ממוצע ב-R", f"{s['avg_r']:+.3f}")
                m5, m6, m7, m8 = st.columns(4)
                m5.metric("Profit Factor", "∞" if np.isinf(s["pf"]) else f"{s['pf']:.2f}")
                m6.metric("סה״כ R", f"{s['total_r']:+.1f}")
                m7.metric("נפילה מקסימלית", f"{s['max_dd_r']:.1f} R")
                m8.metric("ימים בעסקה (ממוצע)", f"{s['avg_hold']:.1f}")

                st.markdown("##### 🎲 לעומת קנייה אקראית")
                if np.isfinite(s["baseline_ret"]):
                    st.write(
                        f"קנייה אקראית באותן מניות, לאותו מספר ימים, הרוויחה בממוצע **{s['baseline_ret']:+.2f}%**. "
                        f"האסטרטגיה: **{s['avg_ret']:+.2f}%**. "
                        f"ההפרש (היתרון של התבנית): **{s['edge_vs_random']:+.2f}%** לעסקה.")
                st.markdown("##### 📏 כמה אפשר לסמוך על זה")
                if np.isfinite(s["ci_low"]):
                    st.write(
                        f"ברמת ביטחון של 95%, הרווח הממוצע האמיתי לעסקה נמצא בין **{s['ci_low']:+.3f}R** "
                        f"ל-**{s['ci_high']:+.3f}R**. אם גם המספר הנמוך חיובי — יש סיבה טובה להאמין שזה לא מזל.")

                st.markdown("##### ⏳ יציבות לאורך זמן")
                first, second, cut = split_by_cutoff(df)
                if cut is not None:
                    rows = []
                    for lbl, part in [(f"חצי ראשון (עד {cut.date()})", first), (f"חצי שני (מ-{cut.date()})", second)]:
                        ss = compute_stats(part)
                        rows.append({"תקופה": lbl, "עסקאות": ss["trades"], "אחוז הצלחה": ss["win_rate"],
                                     "רווח ממוצע %": ss["avg_ret"], "ממוצע R": ss["avg_r"],
                                     "Profit Factor": ss["pf"]})
                    st.dataframe(pd.DataFrame(rows).round(2), hide_index=True, width="stretch")
                    st.caption("אם רק חצי אחד רווחי — התבנית לא יציבה.")

                closed = df[df["status"] == "CLOSED"].copy()
                closed["שנה"] = pd.to_datetime(closed["entry_date"]).dt.year
                yrows = []
                for y, g in closed.groupby("שנה"):
                    ss = compute_stats(g)
                    yrows.append({"שנה": int(y), "עסקאות": ss["trades"], "אחוז הצלחה": ss["win_rate"],
                                  "רווח ממוצע %": ss["avg_ret"], "סה״כ R": ss["total_r"]})
                st.markdown("##### 😨 לפי מדד הפחד (VIX ביום הנר הירוק)")
                if "vix" in closed.columns and closed["vix"].notna().any():
                    vrows = []
                    for lo_v, hi_v, lbl in VIX_BUCKETS:
                        g = closed[(closed["vix"] >= lo_v) & (closed["vix"] < hi_v)]
                        ss = compute_stats(g)
                        vrows.append({"מדד הפחד": lbl, "עסקאות": ss["trades"], "אחוז הצלחה": ss["win_rate"],
                                      "רווח ממוצע %": ss["avg_ret"], "ממוצע R": ss["avg_r"],
                                      "טווח 95% (נמוך)": ss["ci_low"], "יתרון על אקראי %": ss["edge_vs_random"],
                                      "מדגם": "מספיק" if ss["trades"] >= 30 else "קטן מדי"})
                    st.dataframe(pd.DataFrame(vrows).round(3), hide_index=True, width="stretch")
                    st.caption("שורה עם מדגם 'קטן מדי' — לא להסיק ממנה. אם האסטרטגיה טובה רק ברמת פחד מסוימת, "
                               "אפשר להוסיף את הסינון בהגדרות — ואז לבדוק אותו קדימה, על עסקאות חדשות.")
                else:
                    st.caption("לא נטענו נתוני VIX.")

                with st.expander("📅 לפי שנה"):
                    st.dataframe(pd.DataFrame(yrows).round(2), hide_index=True, width="stretch")

                with st.expander("🚪 איך העסקאות נסגרו"):
                    ex = closed.groupby("exit_reason").agg(עסקאות=("r", "size"), ממוצע_R=("r", "mean"),
                                                            רווח_ממוצע_אחוז=("ret_pct", "mean")).reset_index()
                    st.dataframe(ex.rename(columns={"exit_reason": "סיבת יציאה"}).round(3),
                                 hide_index=True, width="stretch")

                eq = closed.sort_values("exit_date")
                fig = go.Figure(go.Scatter(x=eq["exit_date"], y=eq["r"].cumsum(), mode="lines",
                                           line=dict(color="#2962ff", width=2)))
                fig.update_layout(title="עקומת רווח מצטבר (ב-R)", height=320, margin=dict(l=10, r=10, t=40, b=10),
                                  paper_bgcolor="#fff", plot_bgcolor="#fff")
                st.plotly_chart(fig, width="stretch")

            if bt["variants"]:
                st.markdown("##### 🧪 השוואת גרסאות — מה כל תנאי תורם?")
                rows = [("האסטרטגיה (ברירת מחדל)", s)] + [(k, compute_stats(v)) for k, v in bt["variants"].items()]
                comp = pd.DataFrame([{
                    "גרסה": name, "עסקאות": ss["trades"], "אחוז הצלחה": ss["win_rate"],
                    "רווח ממוצע %": ss["avg_ret"], "ממוצע R": ss["avg_r"],
                    "טווח 95% (נמוך)": ss["ci_low"], "יתרון על אקראי %": ss["edge_vs_random"],
                    "Profit Factor": ss["pf"], "סה״כ R": ss["total_r"],
                } for name, ss in rows])
                st.dataframe(comp.round(3), hide_index=True, width="stretch")
                st.caption("השוו את 'ממוצע R' ואת 'טווח 95% (נמוך)'. אם גרסה בלי תנאי מסוים טובה באותה מידה — התנאי לא תורם.")

            if not df.empty:
                with st.expander("📋 כל העסקאות"):
                    st.dataframe(df.round(3), hide_index=True, width="stretch")
                st.download_button("⬇️ הורד CSV", df.to_csv(index=False).encode("utf-8"),
                                   "winner_v6_backtest.csv", "text/csv", width="stretch")

    # ======================================================
    # 🧠 מסקנות
    # ======================================================
    with tab_brain:
        st.markdown("#### 🧠 כל המרכיבים — מסקנה אחת")
        bt = st.session_state.get("bt")
        if not bt:
            st.info("קודם מריצים בדיקה היסטורית (בלשונית 📊). המסקנות יופיעו כאן אוטומטית.")
        else:
            s_all = compute_stats(bt["main"])
            icon, title, text = verdict(s_all)
            st.markdown(f'<div class="big-verdict"><h2>{icon} האסטרטגיה עצמה: {title}</h2><p>{text}</p></div>',
                        unsafe_allow_html=True)
            res = bt.get("analysis")
            if res:
                st.caption(f"איך זה נבדק: המחשב למד על {res['n_learn']:,} עסקאות עד {res['cut'].date()}, "
                           f"ואז בדק את מה שלמד על {res['n_test']:,} עסקאות מאז — עסקאות שלא ראה בזמן הלמידה. "
                           "רק מה שעבד בשתי התקופות נחשב.")
            st.markdown("##### המסקנות")
            for line in write_conclusions(s_all, res):
                st.markdown(line)

            if res:
                good = [r for r in res["rules"] if r["confirmed"] and r["points"] > 0]
                bad = [r for r in res["rules"] if r["confirmed"] and r["points"] < 0]
                recipe = ["1️⃣ התבנית הבסיסית (שבירה מלאה מתחת לבולינגר → נר ירוק → כניסה)"]
                for r in good:
                    recipe.append(f"➕ עדיפות כש: {r['name']} — {r['label']}")
                for r in bad:
                    recipe.append(f"➖ לדלג כש: {r['name']} — {r['label']}")
                if len(recipe) == 1:
                    recipe.append("✔️ בלי סינונים נוספים — אף גורם לא שיפר בצורה יציבה")
                st.markdown("##### 🍰 המתכון")
                st.markdown('<div class="rule-box">' + "<br>".join(recipe) + "</div>", unsafe_allow_html=True)
                if good or bad:
                    st.caption("הסורק היומי מסמן עכשיו לכל איתות 'ציון' לפי המתכון הזה (👍 / 👎).")

                st.markdown("##### 🎯 האם הציון המשולב עובד? (בתקופה שהמחשב לא ראה)")
                if not res["score_table"].empty:
                    st.dataframe(res["score_table"].round(3), hide_index=True, width="stretch")

                with st.expander("🔬 כל הגורמים שנבדקו (טבלה מלאה)"):
                    cols = ["גורם", "קבוצה", "עסקאות (למידה)", "ממוצע R (למידה)", "שאר (למידה)", "מובהקות t",
                            "עסקאות (מבחן)", "ממוצע R (מבחן)", "שאר (מבחן)", "מובהקות במבחן", "תוצאה"]
                    tb = res["table"]
                    if not tb.empty:
                        st.dataframe(tb[[c for c in cols if c in tb.columns]].round(3),
                                     hide_index=True, width="stretch")
                    st.caption("מובהקות t: מעל 2.5 בלמידה וגם מעל 1.5 במבחן (באותו כיוון) = השפעה אמיתית. "
                               "בבדיקה על נתונים אקראיים, הכלל הזה כמעט אף פעם לא 'מגלה' דברים שלא קיימים.")
            st.caption("⚠️ גם מסקנה שעברה את שני המבחנים מבוססת על העבר. כדאי לאמת אותה במסחר על נייר לפני כסף אמיתי.")

    # ======================================================
    # גרף
    # ======================================================
    with tab_chart:
        opts = []
        sc = st.session_state.get("scan")
        if sc:
            for frame in [sc["trades"], sc["waiting"]]:
                if frame is not None and not frame.empty:
                    opts += frame["ticker"].astype(str).tolist()
        opts = list(dict.fromkeys(opts + UNIVERSE_60))
        c_a, c_b = st.columns(2)
        with c_a:
            tk = st.selectbox("מניה", opts, index=0)
        with c_b:
            manual = st.text_input("או הקלד טיקר", "")
        if manual.strip():
            tk = manual.strip().upper().replace(".", "-")

        render_chart(tk, cfg, "main")

    # ======================================================
    # הסבר
    # ======================================================
    with tab_help:
        st.markdown("""
**"כל הנר מתחת לרצועה"** — גם המחיר הגבוה ביותר של הנר (קצה הזנב העליון) נמוך מהרצועה התחתונה.
זו ירידה חריגה מאוד, ולכן היא נדירה: צפויות הרבה פחות עסקאות מאשר "סגירה מתחת".

**🔎 סריקת בולינגר מול 🧩 סריקת מכלול** — שתי סריקות שונות על אותן מניות.
בולינגר מחפשת **תבנית אחת מדויקת** (נפילה חריגה ואז נר ירוק). מכלול **מדרגת את כל המניות**
לפי הרבה גורמים יחד (מגמה, דוחות, אנליסטים, איכות, חדשות). כשמניה מופיעה בשתיהן — זה סימן מעניין במיוחד.

**🧠 איך המחשב מגיע למסקנות?** כמו תלמיד ומבחן: הוא "לומד" על 70% הראשונים של השנים —
איזה מאפיינים (נפח, VIX, פער פתיחה וכו') היו לעסקאות המוצלחות. אחר כך הוא נבחן על 30% האחרונים,
שאותם לא ראה. רק מה שעבד גם במבחן נחשב מסקנה. ככה לא "מגלים" דברים שקרו במקרה.

**מה זה R?** יחידת סיכון. אם קנית ב-100 והסטופ ב-96, הסיכון הוא 4 ש״ח = 1R.
הגעת ל-108? הרווחת 2R. נעצרת בסטופ? הפסדת 1R.

**רווח ממוצע ב-R** — המספר הכי חשוב. אם הוא חיובי אחרי עמלות, האסטרטגיה מרוויחה לאורך זמן.

**אחוז הצלחה** — לבד הוא לא אומר הרבה. אפשר להצליח ב-80% מהעסקאות ועדיין להפסיד, אם ההפסדים גדולים.

**טווח 95%** — המחשב "מגריל" מחדש את ההיסטוריה אלפי פעמים ובודק כמה התוצאה משתנה.
אם גם הקצה הנמוך של הטווח חיובי — סביר שזה יתרון אמיתי ולא מזל.
הדגימה נעשית לפי חודשים שלמים, כי בחודש של נפילת שוק הרבה עסקאות מפסידות יחד.

**לעומת קנייה אקראית** — בשנים טובות כמעט כל קנייה מרוויחה. השאלה היא אם התבנית מרוויחה *יותר*
מאשר סתם לקנות את אותן מניות לאותו מספר ימים.

**יציבות** — אם רק חצי מהתקופה רווחי, ייתכן שהתבנית עבדה רק בתנאי שוק מסוימים.

**מדד הפחד (VIX)** — מודד כמה המשקיעים מצפים לתנודות בחודש הקרוב.
מתחת ל-15 השוק רגוע, 20–30 יש חשש, ומעל 30 יש פחד. כשיש פחד, מניות נופלות חזק יותר מתחת לבולינגר,
ולפעמים גם מתאוששות חזק יותר. הבדיקה ההיסטורית מראה לך בטבלה נפרדת איך האסטרטגיה עבדה בכל רמת פחד.

**חשוב:** רשימת S&P 500 היא של היום. מניות שנפלו ויצאו מהמדד בעבר לא בפנים,
ולכן התוצאות ההיסטוריות עלולות להיראות מעט טובות מהמציאות.

כלי מחקר בלבד. לא ייעוץ השקעות.
""")

    st.caption(f"{APP_VERSION} • {datetime.now(IL_TZ).strftime('%d/%m/%Y %H:%M')} • כלי מחקר — לא ייעוץ השקעות")


if __name__ == "__main__":
    main()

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
import pytz
import requests
import streamlit as st
import yfinance as yf
import plotly.graph_objects as go
from plotly.subplots import make_subplots

APP_VERSION = "WINNER V6"
IL_TZ = pytz.timezone("Asia/Jerusalem")
NY_TZ = pytz.timezone("America/New_York")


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


def scan_ticker(ticker, raw, spy_df, cfg, start_date=None, vix_df=None):
    """
    עובר על כל הנרות של המניה ומחזיר:
      trades  — כל העסקאות (סגורות / פתוחות / כניסה מחר)
      waiting — אם כרגע יש תבנית שמחכה לנר ירוק
    """
    if raw is None or len(raw) < max(60, int(cfg["bb_window"]) + 20):
        return [], None
    d = add_indicators(raw, cfg)
    mkt = market_ok_series(spy_df, d.index).to_numpy() if cfg["market_filter"] else None
    vix = vix_series(vix_df, d.index).to_numpy(float)
    vmin, vmax = cfg.get("vix_min"), cfg.get("vix_max")

    o, h, l, c = (d[x].to_numpy(float) for x in ["Open", "High", "Low", "Close"])
    red, green = d["RED"].to_numpy(bool), d["GREEN"].to_numpy(bool)
    mode = cfg.get("break_mode", "full_one")
    below = d["BELOW" if mode == "close" else "FULL_BELOW"].to_numpy(bool)
    bb_mid, bb_low = d["BB_MID"].to_numpy(float), d["BB_LOW"].to_numpy(float)
    sma200, atr, rsi = d["SMA200"].to_numpy(float), d["ATR"].to_numpy(float), d["RSI"].to_numpy(float)
    dvol = d["DOLLAR_VOL"].fillna(0).to_numpy(float)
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
    with st.sidebar.expander("⚙️ הגדרות האסטרטגיה", expanded=False):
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
    st.markdown("## ⚡ WINNER V6 — היפוך מתחת לבולינגר")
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
    st.markdown(f"""<div class="rule-box">
    1️⃣ {two_red_txt} <b>מתחת לרצועת הבולינגר התחתונה</b><br>
    2️⃣ תוך {cfg['confirm_window']} ימים — <b>הנר הירוק הראשון</b> (נסגר מעל הפתיחה ומעל אתמול)<br>
    3️⃣ <b>כניסה</b> בפתיחה של היום שאחרי • <b>סטופ</b> מתחת לשפל של הירידה • <b>יעד</b> קו האמצע של הבולינגר<br>
    4️⃣ רק אם הרווח האפשרי ≥ {cfg['min_rr']} × הסיכון • יציאה אחרי {cfg['max_hold']} ימים לכל היותר
    {'• רק כשהשוק (SPY) מעל ממוצע 200 יום' if cfg['market_filter'] else ''}
    {vix_rule_txt}
    </div>""", unsafe_allow_html=True)
    st.caption("משתמשים רק בנרות יומיים שנסגרו. בזמן שהבורסה בניו יורק פתוחה, הנר של היום לא נספר.")

    tab_scan, tab_test, tab_chart, tab_help = st.tabs(["🔎 סורק היום", "📊 בדיקה היסטורית", "📈 גרף", "❓ הסבר"])

    # ======================================================
    # סורק היום
    # ======================================================
    with tab_scan:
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

        if st.button("🔎 סרוק עכשיו", type="primary", width="stretch"):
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
                show["סיכון %"] = (1 - show["stop"] / show["entry"]) * 100
                show["פוטנציאל %"] = (show["target"] / show["entry"] - 1) * 100
                show = show.rename(columns={"ticker": "מניה", "green_date": "נר ירוק", "entry": "כניסה משוערת",
                                            "stop": "סטופ", "target": "יעד", "rr": "רווח/סיכון", "rsi": "RSI",
                                            "vix": "VIX"})
                show["נר ירוק"] = pd.to_datetime(show["נר ירוק"]).dt.date
                st.dataframe(show.round(2), hide_index=True, width="stretch")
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
            st.session_state.bt = {"main": main_df, "variants": variants, "period": period,
                                   "loaded": len(data), "total": len(tickers)}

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

        tf = st.radio("סוג נרות", ["שעתי", "יומי", "שבועי"], index=1, horizontal=True)
        windows = {
            "שעתי": {"שבוע": 35, "שבועיים": 70, "חודש": 140, "חודשיים": 280},
            "יומי": {"חודש": 22, "3 חודשים": 65, "6 חודשים": 130, "שנה": 252},
            "שבועי": {"3 חודשים": 13, "6 חודשים": 26, "שנה": 52, "שנתיים": 104},
        }[tf]
        win_name = st.radio("טווח זמן", list(windows), index=1, horizontal=True)
        n_bars = windows[win_name]

        d = chart_data(tk, tf, cfg)
        if d is None or d.empty:
            st.warning("לא הצלחתי לטעון נתונים.")
        else:
            trades, waiting = [], None
            if tf == "יומי":
                raw_daily = drop_unclosed_bar(download_chunk((tk,), "2y").get(tk, pd.DataFrame()))
                if not raw_daily.empty:
                    trades, waiting = scan_ticker(tk, raw_daily, download_spy("2y"), cfg,
                                                  vix_df=download_vix("2y"))
            fig = build_chart(tk, d, tf, n_bars, trades)
            st.caption("🟩 נר ירוק = עלייה • 🟥 נר אדום = ירידה • קו כחול = אמצע הבולינגר (היעד) • "
                       "קווים אפורים = הרצועות • ▲ = איתות קנייה • ✕ = יציאה מעסקה")
            st.plotly_chart(fig, width="stretch",
                            config={"displayModeBar": False, "scrollZoom": False, "staticPlot": False})
            if tf != "יומי":
                st.caption("האסטרטגיה מחושבת על נרות יומיים. סימוני האיתותים מופיעים בתצוגה היומית.")
            if waiting:
                st.warning(f"{tk} ממתינה לנר ירוק: נדרשת סגירה ירוקה מעל {waiting['close']:.2f}.")
            if trades:
                n_closed = len([x for x in trades if x["status"] == "CLOSED"])
                st.caption(f"ב-2 השנים האחרונות: {n_closed} עסקאות סגורות במניה הזו.")

    # ======================================================
    # הסבר
    # ======================================================
    with tab_help:
        st.markdown("""
**"כל הנר מתחת לרצועה"** — גם המחיר הגבוה ביותר של הנר (קצה הזנב העליון) נמוך מהרצועה התחתונה.
זו ירידה חריגה מאוד, ולכן היא נדירה: צפויות הרבה פחות עסקאות מאשר "סגירה מתחת".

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

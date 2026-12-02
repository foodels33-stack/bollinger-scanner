import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import requests
import pytz
import time
import random

from datetime import datetime
from ta.volatility import BollingerBands
from ta.momentum import RSIIndicator
import plotly.graph_objects as go
from plotly.subplots import make_subplots


# ============================================================
# WINNER V3
# Bollinger + RSI + Volume + Risk/Reward Research Scanner
# ============================================================

APP_VERSION = "WINNER TERMINAL V5.1.1 LIVE"
JERUSALEM_TZ = pytz.timezone("Asia/Jerusalem")


def now_il():
    return datetime.now(JERUSALEM_TZ)


def now_il_str(fmt="%H:%M:%S"):
    return now_il().strftime(fmt)


st.set_page_config(
    page_title="WINNER TERMINAL V5.1.1 LIVE",
    page_icon="🏆",
    layout="wide",
    initial_sidebar_state="collapsed"
)


# ============================================================
# SESSION STATE
# ============================================================

DEFAULT_STATE = {
    "authenticated": False,
    "signals": [],
    "history": [],
    "found": set(),
    "scan_count": 0,
    "last_scan": None,
}

for key, value in DEFAULT_STATE.items():
    if key not in st.session_state:
        st.session_state[key] = value


# ============================================================
# SECURITY
# ============================================================

APP_PASSWORD = st.secrets.get("APP_PASSWORD", "")

if APP_PASSWORD and not st.session_state.authenticated:

    st.title("🏆 WINNER V3")

    password = st.text_input(
        "Password",
        type="password"
    )

    if st.button("Login"):

        if password == APP_PASSWORD:
            st.session_state.authenticated = True
            st.rerun()

        else:
            st.error("Wrong password")

    st.stop()

elif not APP_PASSWORD:
    # Development mode
    st.session_state.authenticated = True


# ============================================================
# TELEGRAM
# ============================================================

BOT_TOKEN = st.secrets.get("BOT_TOKEN", "")
CHAT_IDS = st.secrets.get("CHAT_ID", "")


def send_telegram(message):

    if not BOT_TOKEN or not CHAT_IDS:
        return False

    success = True

    for cid in [
        x.strip()
        for x in CHAT_IDS.split(",")
        if x.strip()
    ]:

        try:

            response = requests.post(
                f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                data={
                    "chat_id": cid,
                    "text": message
                },
                timeout=10
            )

            if not response.ok:
                success = False

        except Exception:
            success = False

    return success


# ============================================================
# SIDEBAR
# ============================================================

st.sidebar.title("⚡ WINNER V5")

APP_VIEW = st.sidebar.radio(
    "ניווט",
    ["⚡ טרמינל", "🧪 מעבדה"],
    index=0,
)

if APP_VIEW == "🧪 מעבדה":

    MODE = st.sidebar.selectbox(
        "Signal Mode",
        ["STRICT", "STRICT + FALLBACK"],
        index=0
    )

    INTERVAL = st.sidebar.selectbox(
        "Interval",
        ["1d", "1h", "15m"],
        index=0
    )

    NUM_SCAN = st.sidebar.selectbox(
        "Stocks to scan",
        [100, 250, 500, 1000, 2000, 3500],
        index=2
    )

    MIN_SCORE = st.sidebar.slider(
        "Minimum Score",
        0.0,
        10.0,
        6.0,
        0.5
    )

    MIN_RR = st.sidebar.selectbox(
        "Minimum RR",
        [1.0, 1.25, 1.5, 2.0, 2.5],
        index=2
    )

    RSI_BUY = st.sidebar.slider(
        "BUY RSI below",
        20,
        50,
        40
    )

    RSI_SELL = st.sidebar.slider(
        "SELL RSI above",
        50,
        80,
        65
    )

    STRICT_PROX = st.sidebar.selectbox(
        "STRICT BB proximity %",
        [0.5, 1.0, 1.5, 2.0, 3.0],
        index=2
    )

    STRICT_VOL = st.sidebar.selectbox(
        "STRICT volume X",
        [0.5, 0.7, 1.0, 1.2, 1.5],
        index=2
    )

    FALLBACK_PROX = st.sidebar.selectbox(
        "FALLBACK BB proximity %",
        [2.0, 3.0, 4.0, 5.0],
        index=2
    )

    FALLBACK_VOL = st.sidebar.selectbox(
        "FALLBACK volume X",
        [0.3, 0.5, 0.7, 1.0],
        index=1
    )

    SL_PCT = st.sidebar.selectbox(
        "Stop Loss %",
        [2.0, 3.0, 4.0, 5.0],
        index=2
    )

    VIX_MIN = st.sidebar.slider(
        "Minimum VIX",
        0.0,
        40.0,
        10.0,
        1.0
    )

    RANDOM_SCAN = st.sidebar.toggle(
        "Randomize universe",
        value=True
    )

    SEND_TELEGRAM = st.sidebar.toggle(
        "Telegram alerts",
        value=False
    )

    if st.sidebar.button("Clear Results"):
        st.session_state.signals = []
        st.session_state.history = []
        st.session_state.found = set()
        st.rerun()

else:
    # Frozen defaults used only so legacy helper functions remain valid.
    MODE = "STRICT"
    INTERVAL = "1d"
    NUM_SCAN = 500
    MIN_SCORE = 7.0
    MIN_RR = 3.0
    RSI_BUY = 40
    RSI_SELL = 65
    STRICT_PROX = 1.5
    STRICT_VOL = 1.0
    FALLBACK_PROX = 4.0
    FALLBACK_VOL = 0.5
    SL_PCT = 4.0
    VIX_MIN = 10.0
    RANDOM_SCAN = False
    SEND_TELEGRAM = False

    st.sidebar.success(
        "Candidate C קפוא\n\n"
        "BUY → FIRST_GREEN → Score >7 → RR ≥3 → SPY > 200DMA"
    )
    st.sidebar.caption(
        "הטרמינל הוא מסך העבודה. המעבדה הישנה נשמרה בנפרד."
    )


# ============================================================
# UNIVERSE
# ============================================================

CORE_TICKERS = [
    "AAPL","MSFT","NVDA","AMZN","META","GOOGL","GOOG",
    "TSLA","AMD","AVGO","NFLX","COST","CRM","ORCL",
    "ADBE","QCOM","INTC","MU","AMAT","LRCX","KLAC",
    "JPM","BAC","GS","MS","WFC","C",
    "WMT","HD","LOW","NKE","DIS",
    "BA","CAT","GE","MMM",
    "XOM","CVX",
    "UNH","LLY","JNJ","ABBV","MRK",
    "PLTR","CRWD","PANW","SNOW","NET",
    "UBER","ABNB","BKNG",
    "COIN","HOOD","MSTR",
    "SPY","QQQ","IWM","DIA"
]


@st.cache_data(ttl=21600)
def get_universe():

    tickers = []

    sources = [
        "https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqlisted.txt",
        "https://www.nasdaqtrader.com/dynamic/SymDir/otherlisted.txt"
    ]

    try:
        nasdaq = pd.read_csv(sources[0], sep="|")

        if "Symbol" in nasdaq.columns:
            tickers.extend(
                nasdaq["Symbol"]
                .dropna()
                .astype(str)
                .tolist()
            )

        other = pd.read_csv(sources[1], sep="|")

        if "ACT Symbol" in other.columns:
            tickers.extend(
                other["ACT Symbol"]
                .dropna()
                .astype(str)
                .tolist()
            )

        clean = []

        for ticker in tickers:

            ticker = ticker.strip().upper()

            if not ticker:
                continue

            if "FILE CREATION" in ticker:
                continue

            ticker = ticker.replace(".", "-")

            if (
                1 <= len(ticker) <= 6
                and ticker.replace("-", "").isalpha()
            ):
                clean.append(ticker)

        clean = list(dict.fromkeys(clean))

        if len(clean) >= 1000:
            return clean

    except Exception:
        pass

    return list(dict.fromkeys(CORE_TICKERS))


# ============================================================
# VIX
# ============================================================

@st.cache_data(ttl=120)
def get_vix():

    try:

        df = yf.download(
            "^VIX",
            period="5d",
            progress=False,
            auto_adjust=True
        )

        if df.empty:
            return None

        close = df["Close"]

        if isinstance(close, pd.DataFrame):
            close = close.iloc[:, 0]

        return float(close.dropna().iloc[-1])

    except Exception:
        return None


# ============================================================
# MARKET DATA
# ============================================================

@st.cache_data(ttl=120)
def download_stock(ticker, interval):

    try:

        if interval == "1d":
            period = "2y"

        elif interval == "1h":
            period = "60d"

        else:
            period = "30d"

        df = yf.download(
            ticker,
            period=period,
            interval=interval,
            progress=False,
            auto_adjust=True,
            threads=False
        )

        if df is None or df.empty:
            return None

        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)

        required = [
            "Open",
            "High",
            "Low",
            "Close",
            "Volume"
        ]

        for col in required:
            if col not in df.columns:
                return None

        df = df.dropna(
            subset=["Close"]
        )

        if len(df) < 40:
            return None

        close = df["Close"]

        bb = BollingerBands(
            close=close,
            window=20,
            window_dev=2
        )

        df["BB_LOW"] = bb.bollinger_lband()
        df["BB_MID"] = bb.bollinger_mavg()
        df["BB_HIGH"] = bb.bollinger_hband()

        df["RSI"] = RSIIndicator(
            close=close,
            window=14
        ).rsi()

        df["VOL_AVG20"] = (
            df["Volume"]
            .rolling(20)
            .mean()
        )

        df["VOL_RATIO"] = (
            df["Volume"] /
            df["VOL_AVG20"]
        )

        df = df.dropna()

        if len(df) < 20:
            return None

        return df.tail(250)

    except Exception:
        return None


# ============================================================
# SCORE ENGINE
# ============================================================

def rsi_score(rsi, side):

    if side == "BUY":

        if rsi <= 20:
            return 2.5

        if rsi <= 25:
            return 2.2

        if rsi <= 30:
            return 1.8

        if rsi <= 35:
            return 1.4

        if rsi <= 40:
            return 1.0

        return 0.5

    else:

        if rsi >= 80:
            return 2.5

        if rsi >= 75:
            return 2.2

        if rsi >= 70:
            return 1.8

        if rsi >= 65:
            return 1.4

        if rsi >= 60:
            return 1.0

        return 0.5


def volume_score(vr):

    if vr >= 2.0:
        return 2.0

    if vr >= 1.5:
        return 1.7

    if vr >= 1.0:
        return 1.3

    if vr >= 0.7:
        return 0.8

    return 0.3


def rr_score(rr):

    if rr >= 3:
        return 3.0

    if rr >= 2:
        return 2.5

    if rr >= 1.5:
        return 2.0

    if rr >= 1.25:
        return 1.3

    if rr >= 1:
        return 0.8

    return 0


def proximity_score(distance):

    if distance <= 0:
        return 1.5

    if distance <= 0.5:
        return 1.3

    if distance <= 1:
        return 1.0

    if distance <= 2:
        return 0.7

    return 0.3


def calculate_score(
    rsi,
    volume_ratio,
    rr,
    distance,
    side
):

    score = (
        rsi_score(rsi, side)
        + volume_score(volume_ratio)
        + rr_score(rr)
        + proximity_score(distance)
    )

    return round(
        min(score, 10),
        1
    )


# ============================================================
# SIGNAL ENGINE
# ============================================================

def analyze_signal(
    ticker,
    signal_type="STRICT"
):

    df = download_stock(
        ticker,
        INTERVAL
    )

    if df is None:
        return None

    row = df.iloc[-1]

    try:

        price = float(row["Close"])
        bb_low = float(row["BB_LOW"])
        bb_mid = float(row["BB_MID"])
        bb_high = float(row["BB_HIGH"])

        rsi = float(row["RSI"])
        volume_ratio = float(row["VOL_RATIO"])

    except Exception:
        return None

    vix = get_vix()

    if vix is None:
        vix = 0

    if vix < VIX_MIN:
        return None

    if signal_type == "STRICT":

        proximity = STRICT_PROX
        min_volume = STRICT_VOL

    else:

        proximity = FALLBACK_PROX
        min_volume = FALLBACK_VOL

    if volume_ratio < min_volume:
        return None

    dist_low = (
        (price - bb_low) /
        price *
        100
    )

    near_low = (
        price <= bb_low
        or dist_low <= proximity
    )

    if (
        near_low
        and rsi < RSI_BUY
    ):

        stop = price * (
            1 - SL_PCT / 100
        )

        target = bb_mid

        if target > price:

            risk = price - stop
            reward = target - price

            if risk > 0:

                rr = reward / risk

                if rr >= MIN_RR:

                    score = calculate_score(
                        rsi,
                        volume_ratio,
                        rr,
                        max(dist_low, 0),
                        "BUY"
                    )

                    if score >= MIN_SCORE:

                        return {
                            "ticker": ticker,
                            "side": "BUY",
                            "type": signal_type,
                            "price": round(price, 2),
                            "target": round(target, 2),
                            "stop": round(stop, 2),
                            "rr": round(rr, 2),
                            "score": score,
                            "rsi": round(rsi, 1),
                            "volume": round(volume_ratio, 2),
                            "distance": round(dist_low, 2),
                            "vix": round(vix, 2),
                            "potential_pct": round(
                                (target - price) /
                                price *
                                100,
                                2
                            ),
                            "df": df
                        }

    dist_high = (
        (bb_high - price) /
        price *
        100
    )

    near_high = (
        price >= bb_high
        or dist_high <= proximity
    )

    if (
        near_high
        and rsi > RSI_SELL
    ):

        stop = price * (
            1 + SL_PCT / 100
        )

        target = bb_mid

        if target < price:

            risk = stop - price
            reward = price - target

            if risk > 0:

                rr = reward / risk

                if rr >= MIN_RR:

                    score = calculate_score(
                        rsi,
                        volume_ratio,
                        rr,
                        max(dist_high, 0),
                        "SELL"
                    )

                    if score >= MIN_SCORE:

                        return {
                            "ticker": ticker,
                            "side": "SELL",
                            "type": signal_type,
                            "price": round(price, 2),
                            "target": round(target, 2),
                            "stop": round(stop, 2),
                            "rr": round(rr, 2),
                            "score": score,
                            "rsi": round(rsi, 1),
                            "volume": round(volume_ratio, 2),
                            "distance": round(dist_high, 2),
                            "vix": round(vix, 2),
                            "potential_pct": round(
                                (price - target) /
                                price *
                                100,
                                2
                            ),
                            "df": df
                        }

    return None


# ============================================================
# SCANNER
# ============================================================

def run_scan():

    universe = get_universe()

    requested = min(
        NUM_SCAN,
        len(universe)
    )

    if RANDOM_SCAN:

        batch = random.sample(
            universe,
            requested
        )

    else:

        batch = universe[:requested]

    for ticker in CORE_TICKERS:

        if ticker not in batch:
            batch.append(ticker)

    progress = st.progress(
        0,
        text="Starting scan..."
    )

    results = []
    strict_found = set()

    for i, ticker in enumerate(batch):

        result = analyze_signal(
            ticker,
            "STRICT"
        )

        if result:

            results.append(result)
            strict_found.add(ticker)

        progress.progress(
            (i + 1) / len(batch),
            text=(
                f"STRICT {i+1}/{len(batch)} "
                f"| signals {len(results)}"
            )
        )

    if MODE == "STRICT + FALLBACK":

        candidates = [
            t for t in batch
            if t not in strict_found
        ]

        for i, ticker in enumerate(candidates):

            result = analyze_signal(
                ticker,
                "FALLBACK"
            )

            if result:
                results.append(result)

            progress.progress(
                (i + 1) / len(candidates),
                text=(
                    f"FALLBACK {i+1}/"
                    f"{len(candidates)}"
                )
            )

    progress.empty()

    unique = {}

    for result in results:

        key = (
            result["ticker"],
            result["side"]
        )

        if key not in unique:

            unique[key] = result

        elif (
            result["type"] == "STRICT"
            and
            unique[key]["type"] == "FALLBACK"
        ):

            unique[key] = result

    results = list(unique.values())

    results.sort(
        key=lambda x: (
            x["type"] == "STRICT",
            x["score"],
            x["rr"]
        ),
        reverse=True
    )

    for result in results:

        signal_key = (
            f"{result['ticker']}_"
            f"{result['side']}_"
            f"{result['type']}_"
            f"{now_il_str('%Y%m%d%H')}"
        )

        if signal_key in st.session_state.found:
            continue

        st.session_state.found.add(
            signal_key
        )

        clean = {
            k: v
            for k, v in result.items()
            if k != "df"
        }

        clean["time"] = now_il_str(
            "%d/%m/%Y %H:%M"
        )

        st.session_state.history.append(
            clean
        )

        if SEND_TELEGRAM:

            emoji = (
                "🟢"
                if result["side"] == "BUY"
                else "🔴"
            )

            send_telegram(
                f"{emoji} WINNER V3\n"
                f"{result['type']} "
                f"{result['side']} "
                f"{result['ticker']}\n"
                f"Score: {result['score']}/10\n"
                f"RR: {result['rr']}\n"
                f"Entry: ${result['price']}\n"
                f"TP: ${result['target']}\n"
                f"SL: ${result['stop']}\n"
                f"RSI: {result['rsi']}\n"
                f"Volume: {result['volume']}x"
            )

    st.session_state.signals = results
    st.session_state.scan_count += 1
    st.session_state.last_scan = now_il_str("%d/%m/%Y %H:%M:%S")

    return results, len(batch)


# ============================================================
# SIMPLE HISTORICAL BACKTEST
# ============================================================

def backtest_ticker(ticker):

    df = download_stock(
        ticker,
        "1d"
    )

    if df is None or len(df) < 100:
        return None

    trades = []

    for i in range(
        30,
        len(df) - 10
    ):

        row = df.iloc[i]

        price = float(row["Close"])
        low_band = float(row["BB_LOW"])
        high_band = float(row["BB_HIGH"])
        middle = float(row["BB_MID"])
        rsi = float(row["RSI"])
        vr = float(row["VOL_RATIO"])

        if not np.isfinite(vr):
            continue

        dist_low = (
            (price - low_band) /
            price *
            100
        )

        if (
            (
                price <= low_band
                or dist_low <= STRICT_PROX
            )
            and rsi < RSI_BUY
            and vr >= STRICT_VOL
            and middle > price
        ):

            stop = price * (
                1 - SL_PCT / 100
            )

            risk = price - stop
            reward = middle - price

            if risk <= 0:
                continue

            rr = reward / risk

            if rr < MIN_RR:
                continue

            outcome = None

            for j in range(
                i + 1,
                min(i + 11, len(df))
            ):

                future = df.iloc[j]

                hit_stop = (
                    float(future["Low"])
                    <= stop
                )

                hit_target = (
                    float(future["High"])
                    >= middle
                )

                if hit_stop:
                    outcome = "LOSS"
                    break

                if hit_target:
                    outcome = "WIN"
                    break

            if outcome:

                trades.append({
                    "side": "BUY",
                    "outcome": outcome,
                    "rr": rr
                })

        dist_high = (
            (high_band - price) /
            price *
            100
        )

        if (
            (
                price >= high_band
                or dist_high <= STRICT_PROX
            )
            and rsi > RSI_SELL
            and vr >= STRICT_VOL
            and middle < price
        ):

            stop = price * (
                1 + SL_PCT / 100
            )

            risk = stop - price
            reward = price - middle

            if risk <= 0:
                continue

            rr = reward / risk

            if rr < MIN_RR:
                continue

            outcome = None

            for j in range(
                i + 1,
                min(i + 11, len(df))
            ):

                future = df.iloc[j]

                hit_stop = (
                    float(future["High"])
                    >= stop
                )

                hit_target = (
                    float(future["Low"])
                    <= middle
                )

                if hit_stop:
                    outcome = "LOSS"
                    break

                if hit_target:
                    outcome = "WIN"
                    break

            if outcome:

                trades.append({
                    "side": "SELL",
                    "outcome": outcome,
                    "rr": rr
                })

    if not trades:
        return {
            "trades": 0,
            "wins": 0,
            "losses": 0,
            "win_rate": 0,
            "avg_rr": 0
        }

    wins = sum(
        1
        for x in trades
        if x["outcome"] == "WIN"
    )

    losses = sum(
        1
        for x in trades
        if x["outcome"] == "LOSS"
    )

    return {
        "trades": len(trades),
        "wins": wins,
        "losses": losses,
        "win_rate": round(
            wins /
            len(trades) *
            100,
            1
        ),
        "avg_rr": round(
            np.mean([
                x["rr"]
                for x in trades
            ]),
            2
        )
    }



# ============================================================
# WINNER TERMINAL V4 — PRIMARY WORKSPACE
# ============================================================

TERMINAL_60_TICKERS = [
    "AAPL", "MSFT", "NVDA", "AMD", "AMZN",
    "META", "GOOGL", "TSLA", "AVGO", "NFLX",
    "JPM", "BAC", "GS", "XOM", "CVX",
    "LLY", "JNJ", "WMT", "HD", "COST",
    "BA", "CAT", "DIS", "UBER", "PLTR",
    "CRM", "ORCL", "QCOM", "MU", "SPY",
    "ADBE", "INTC", "AMAT", "LRCX", "KLAC",
    "PANW", "CRWD", "SNOW", "NET", "ABNB",
    "BKNG", "COIN", "HOOD", "MSTR", "WFC",
    "C", "MS", "UNH", "ABBV", "MRK",
    "LOW", "NKE", "GE", "MMM", "TMO",
    "PEP", "KO", "MCD", "SBUX", "PYPL",
]

TERMINAL_500_SOURCE_URL = (
    "https://raw.githubusercontent.com/"
    "datasets/s-and-p-500-companies/"
    "05a928d03abe805698f08446c355c3718c2d55dd/"
    "data/constituents.csv"
)
TERMINAL_500_SECONDARY_CLASSES = {"GOOG", "FOX", "NWS"}
TERMINAL_60_FREEZE = pd.Timestamp("2026-10-01")
TERMINAL_500_FREEZE = pd.Timestamp("2026-10-02")
TERMINAL_CONFIRMATION_WINDOW = 3
TERMINAL_SL_PCT = 4.0
TERMINAL_MAX_HOLD_BARS = 10
TERMINAL_CONFIG = {
    "confirmation_window": TERMINAL_CONFIRMATION_WINDOW,
    "sl_pct": TERMINAL_SL_PCT,
    "max_hold_bars": TERMINAL_MAX_HOLD_BARS,
}

try:
    from research import (
        add_indicators as _t4_add_indicators,
        build_signal as _t4_build_signal,
    )
    TERMINAL_ENGINE_AVAILABLE = True
    TERMINAL_ENGINE_ERROR = ""
except Exception as _terminal_import_error:
    TERMINAL_ENGINE_AVAILABLE = False
    TERMINAL_ENGINE_ERROR = str(_terminal_import_error)


@st.cache_data(ttl=86400, show_spinner=False)
def _t4_get_500_universe():
    try:
        df = pd.read_csv(TERMINAL_500_SOURCE_URL)
        if "Symbol" not in df.columns:
            return []
        symbols = []
        for raw in df["Symbol"]:
            symbol = str(raw).strip().upper().replace(".", "-")
            if not symbol or symbol in TERMINAL_500_SECONDARY_CLASSES:
                continue
            symbols.append(symbol)
        symbols = list(dict.fromkeys(symbols))
        return symbols if len(symbols) == 500 else []
    except Exception:
        return []


@st.cache_data(ttl=300, show_spinner=False)
def _t4_download_chunk(tickers_tuple, period="1y"):
    tickers = list(tickers_tuple)
    if not tickers:
        return {}
    try:
        data = yf.download(
            tickers=tickers,
            period=period,
            interval="1d",
            auto_adjust=True,
            progress=False,
            threads=True,
            group_by="ticker",
        )
    except Exception:
        return {}
    if data is None or data.empty:
        return {}

    required = ["Open", "High", "Low", "Close", "Volume"]
    result = {}
    for ticker in tickers:
        try:
            if isinstance(data.columns, pd.MultiIndex):
                level0 = set(str(x) for x in data.columns.get_level_values(0))
                if ticker in level0:
                    frame = data[ticker].copy()
                elif len(tickers) == 1:
                    frame = data.copy()
                    frame.columns = frame.columns.get_level_values(0)
                else:
                    continue
            else:
                if len(tickers) != 1:
                    continue
                frame = data.copy()

            if not all(c in frame.columns for c in required):
                continue
            frame = frame[required].copy().dropna()
            if len(frame) < 40:
                continue
            frame.index = pd.to_datetime(frame.index)
            result[ticker] = frame
        except Exception:
            continue
    return result


@st.cache_data(ttl=300, show_spinner=False)
def _t4_spy_context():
    try:
        spy = yf.download(
            "SPY",
            period="2y",
            interval="1d",
            auto_adjust=True,
            progress=False,
            threads=False,
        )
        if spy is None or spy.empty:
            return pd.DataFrame()
        if isinstance(spy.columns, pd.MultiIndex):
            spy.columns = spy.columns.get_level_values(0)
        close = pd.to_numeric(spy["Close"], errors="coerce").dropna()
        out = pd.DataFrame({"spy_close": close})
        out["spy_sma200"] = out["spy_close"].rolling(200, min_periods=200).mean()
        out = out.dropna().copy()
        out.index = pd.to_datetime(out.index)
        out["market_ok"] = out["spy_close"] > out["spy_sma200"]
        return out
    except Exception:
        return pd.DataFrame()


def _t4_market_on(signal_date, spy_context):
    if spy_context is None or spy_context.empty:
        return False, np.nan, np.nan
    eligible = spy_context[spy_context.index <= pd.Timestamp(signal_date)]
    if eligible.empty:
        return False, np.nan, np.nan
    row = eligible.iloc[-1]
    return bool(row["market_ok"]), float(row["spy_close"]), float(row["spy_sma200"])


def _t4_first_green(data, pos):
    if pos <= 0 or pos >= len(data):
        return False
    cur = data.iloc[pos]
    prev = data.iloc[pos - 1]
    return (
        float(cur["Close"]) > float(cur["Open"])
        and float(cur["Close"]) > float(prev["Close"])
    )


def _t4_find_confirmation(data, signal_pos):
    last_pos = min(signal_pos + TERMINAL_CONFIRMATION_WINDOW, len(data) - 1)
    for pos in range(signal_pos + 1, last_pos + 1):
        if _t4_first_green(data, pos):
            return pos
    return None


def _t4_outcome(data, entry_pos, entry, stop, target, risk):
    future = data.iloc[entry_pos: entry_pos + TERMINAL_MAX_HOLD_BARS]
    if future.empty:
        return None

    for bars_seen, (trade_date, row) in enumerate(future.iterrows(), start=1):
        high = float(row["High"])
        low = float(row["Low"])
        hit_stop = low <= stop
        hit_target = high >= target

        if hit_stop and hit_target:
            return {
                "status": "CLOSED", "result": "LOSS", "exit_reason": "STOP_SAME_BAR",
                "exit_date": trade_date, "exit_price": stop, "r_multiple": -1.0,
                "bars_held": bars_seen, "unrealized_r": np.nan,
            }
        if hit_stop:
            return {
                "status": "CLOSED", "result": "LOSS", "exit_reason": "STOP",
                "exit_date": trade_date, "exit_price": stop, "r_multiple": -1.0,
                "bars_held": bars_seen, "unrealized_r": np.nan,
            }
        if hit_target:
            return {
                "status": "CLOSED", "result": "WIN", "exit_reason": "TARGET",
                "exit_date": trade_date, "exit_price": target,
                "r_multiple": float((target - entry) / risk),
                "bars_held": bars_seen, "unrealized_r": np.nan,
            }

    if len(future) >= TERMINAL_MAX_HOLD_BARS:
        last = future.iloc[TERMINAL_MAX_HOLD_BARS - 1]
        exit_date = future.index[TERMINAL_MAX_HOLD_BARS - 1]
        exit_price = float(last["Close"])
        r_mult = float((exit_price - entry) / risk)
        return {
            "status": "CLOSED", "result": "WIN" if r_mult > 0 else "LOSS",
            "exit_reason": "TIME", "exit_date": exit_date, "exit_price": exit_price,
            "r_multiple": r_mult, "bars_held": TERMINAL_MAX_HOLD_BARS,
            "unrealized_r": np.nan,
        }

    mark = float(future.iloc[-1]["Close"])
    return {
        "status": "OPEN", "result": "", "exit_reason": "", "exit_date": pd.NaT,
        "exit_price": np.nan, "r_multiple": np.nan, "bars_held": len(future),
        "unrealized_r": float((mark - entry) / risk),
    }


def _t4_scan_ticker(ticker, raw, spy_context, freeze_date):
    if raw is None or raw.empty or not TERMINAL_ENGINE_AVAILABLE:
        return []
    try:
        data = _t4_add_indicators(raw, TERMINAL_CONFIG)
    except Exception:
        return []
    if data is None or data.empty:
        return []

    trades = []
    pos = 0
    while pos < len(data) - 1:
        signal_date = data.index[pos]
        if signal_date < freeze_date:
            pos += 1
            continue

        try:
            signal = _t4_build_signal(
                data.iloc[pos], ticker, signal_date, TERMINAL_CONFIG
            )
        except Exception:
            signal = None

        if (
            signal is None
            or signal.get("side") != "BUY"
            or float(signal.get("score", 0)) <= 7
        ):
            pos += 1
            continue

        market_ok, spy_close, spy_sma200 = _t4_market_on(signal_date, spy_context)
        if not market_ok:
            pos += 1
            continue

        confirm_pos = _t4_find_confirmation(data, pos)
        if confirm_pos is None:
            pos += 1
            continue

        entry_pos = confirm_pos + 1
        target = float(signal["target"])

        if entry_pos >= len(data):
            trades.append({
                "ticker": ticker, "status": "PENDING", "signal_date": signal_date,
                "confirmation_date": data.index[confirm_pos], "entry_date": pd.NaT,
                "entry": np.nan, "target": target, "stop": np.nan, "rr": np.nan,
                "score": float(signal["score"]), "spy_close": spy_close,
                "spy_sma200": spy_sma200, "result": "", "r_multiple": np.nan,
                "unrealized_r": np.nan, "exit_reason": "", "exit_date": pd.NaT,
                "bars_held": 0,
            })
            pos += 1
            continue

        entry_date = data.index[entry_pos]
        entry = float(data.iloc[entry_pos]["Open"])
        stop = entry * (1.0 - TERMINAL_SL_PCT / 100.0)
        risk = entry - stop
        reward = target - entry
        if risk <= 0 or reward <= 0:
            pos += 1
            continue
        rr = reward / risk
        if rr < 3:
            pos += 1
            continue

        outcome = _t4_outcome(data, entry_pos, entry, stop, target, risk)
        if outcome is None:
            pos += 1
            continue

        trades.append({
            "ticker": ticker, "status": outcome["status"], "signal_date": signal_date,
            "confirmation_date": data.index[confirm_pos], "entry_date": entry_date,
            "entry": entry, "target": target, "stop": stop, "rr": rr,
            "score": float(signal["score"]), "spy_close": spy_close,
            "spy_sma200": spy_sma200, "result": outcome.get("result", ""),
            "r_multiple": outcome.get("r_multiple", np.nan),
            "unrealized_r": outcome.get("unrealized_r", np.nan),
            "exit_reason": outcome.get("exit_reason", ""),
            "exit_date": outcome.get("exit_date", pd.NaT),
            "bars_held": outcome.get("bars_held", 0),
        })

        if outcome["status"] == "OPEN":
            break
        if outcome["status"] == "CLOSED" and pd.notna(outcome.get("exit_date")):
            try:
                exit_pos = data.index.get_loc(outcome["exit_date"])
                pos = max(pos + 1, exit_pos + 1)
                continue
            except Exception:
                pass
        pos += 1

    return trades


def _t4_scan_universe(tickers, freeze_date, progress_label):
    spy_context = _t4_spy_context()
    all_trades = []
    valid = 0
    total = len(tickers)
    progress = st.progress(0, text=progress_label)
    chunk_size = 50

    for chunk_start in range(0, total, chunk_size):
        chunk = tickers[chunk_start:chunk_start + chunk_size]
        chunk_data = _t4_download_chunk(tuple(chunk), period="1y")
        for offset, ticker in enumerate(chunk, start=1):
            raw = chunk_data.get(ticker)
            if raw is not None and not raw.empty:
                valid += 1
                all_trades.extend(_t4_scan_ticker(ticker, raw, spy_context, freeze_date))
            done = min(chunk_start + offset, total)
            progress.progress(done / total, text=f"{progress_label} • {done}/{total}")
    progress.empty()

    if not all_trades:
        return pd.DataFrame(), valid

    df = pd.DataFrame(all_trades)
    for c in ["signal_date", "confirmation_date", "entry_date", "exit_date"]:
        if c in df.columns:
            df[c] = pd.to_datetime(df[c], errors="coerce")
    df = df.sort_values(["signal_date", "ticker"], ascending=[False, True]).reset_index(drop=True)
    return df, valid


def _t4_stats(df):
    if df is None or df.empty:
        return {"trades": 0, "win_rate": np.nan, "pf": np.nan, "total_r": 0.0, "expectancy": np.nan, "max_dd": 0.0}
    closed = df[df["status"] == "CLOSED"].copy()
    if closed.empty:
        return {"trades": 0, "win_rate": np.nan, "pf": np.nan, "total_r": 0.0, "expectancy": np.nan, "max_dd": 0.0}
    r = pd.to_numeric(closed["r_multiple"], errors="coerce").dropna()
    if r.empty:
        return {"trades": 0, "win_rate": np.nan, "pf": np.nan, "total_r": 0.0, "expectancy": np.nan, "max_dd": 0.0}
    wins = int((r > 0).sum())
    gross_win = float(r[r > 0].sum())
    gross_loss = float(-r[r < 0].sum())
    pf = np.inf if gross_loss == 0 and gross_win > 0 else (gross_win / gross_loss if gross_loss > 0 else 0.0)
    equity = pd.Series([0.0] + r.cumsum().tolist())
    dd = equity.cummax() - equity
    return {
        "trades": len(r),
        "win_rate": wins / len(r) * 100.0,
        "pf": pf,
        "total_r": float(r.sum()),
        "expectancy": float(r.mean()),
        "max_dd": float(dd.max()),
    }


@st.cache_data(ttl=300, show_spinner=False)
def _t4_chart_data(ticker):
    try:
        df = yf.download(
            ticker,
            period="2y",
            interval="1d",
            auto_adjust=True,
            progress=False,
            threads=False,
        )
        if df is None or df.empty:
            return pd.DataFrame()
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        needed = ["Open", "High", "Low", "Close", "Volume"]
        if not all(c in df.columns for c in needed):
            return pd.DataFrame()
        df = df[needed].copy().dropna()
        df.index = pd.to_datetime(df.index)
        bb = BollingerBands(close=df["Close"], window=20, window_dev=2)
        df["BB_UPPER"] = bb.bollinger_hband()
        df["BB_MID"] = bb.bollinger_mavg()
        df["BB_LOWER"] = bb.bollinger_lband()
        df["RSI"] = RSIIndicator(close=df["Close"], window=14).rsi()
        return df
    except Exception:
        return pd.DataFrame()


def _t4_support_resistance(df, tolerance_pct=1.5, swing_window=5):
    """Find repeated 2Y support/resistance zones from clustered swing pivots."""
    if df is None or df.empty or len(df) < 40:
        return [], []

    lows = pd.to_numeric(df["Low"], errors="coerce")
    highs = pd.to_numeric(df["High"], errors="coerce")
    local_low = lows == lows.rolling(swing_window * 2 + 1, center=True).min()
    local_high = highs == highs.rolling(swing_window * 2 + 1, center=True).max()

    pivots = []
    for date, price in lows[local_low.fillna(False)].items():
        pivots.append((pd.Timestamp(date), float(price), "S"))
    for date, price in highs[local_high.fillna(False)].items():
        pivots.append((pd.Timestamp(date), float(price), "R"))

    if not pivots:
        return [], []

    pivots.sort(key=lambda x: x[1])
    clusters = []
    for date, price, kind in pivots:
        placed = False
        for cluster in clusters:
            center = cluster["price"]
            if center > 0 and abs(price - center) / center * 100 <= tolerance_pct:
                cluster["points"].append((date, price, kind))
                cluster["price"] = float(np.mean([p[1] for p in cluster["points"]]))
                placed = True
                break
        if not placed:
            clusters.append({"price": price, "points": [(date, price, kind)]})

    current = float(df["Close"].iloc[-1])
    levels = []
    last_date = pd.Timestamp(df.index[-1])
    for cluster in clusters:
        points = cluster["points"]
        touches = len(points)
        if touches < 2:
            continue
        last_touch = max(p[0] for p in points)
        days_ago = max((last_date - pd.Timestamp(last_touch)).days, 0)
        recency_bonus = max(0.0, 1.0 - days_ago / 730.0)
        strength = touches + recency_bonus
        levels.append({
            "price": float(cluster["price"]),
            "touches": touches,
            "strength": strength,
            "last_touch": last_touch,
            "points": list(points),
        })

    supports = [x for x in levels if x["price"] < current]
    resistances = [x for x in levels if x["price"] > current]

    supports = sorted(
        supports,
        key=lambda x: (-x["strength"], abs(current - x["price"])),
    )[:3]
    resistances = sorted(
        resistances,
        key=lambda x: (-x["strength"], abs(current - x["price"])),
    )[:3]

    supports = sorted(supports, key=lambda x: x["price"], reverse=True)
    resistances = sorted(resistances, key=lambda x: x["price"])
    return supports, resistances

def _t4_trade_for_ticker(ticker, frames):
    candidates = []
    for df in frames:
        if df is not None and not df.empty and "ticker" in df.columns:
            part = df[df["ticker"] == ticker]
            if not part.empty:
                candidates.append(part.iloc[0])
    return candidates[0] if candidates else None


def _t4_make_chart(ticker, df, trade_row=None, show_sr=True, show_bollinger=True):
    fig = make_subplots(
        rows=3,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.018,
        row_heights=[0.70, 0.15, 0.15],
    )

    fig.add_trace(
        go.Candlestick(
            x=df.index,
            open=df["Open"], high=df["High"], low=df["Low"], close=df["Close"],
            name=ticker,
            increasing_line_color="#089981",
            decreasing_line_color="#f23645",
            increasing_fillcolor="#089981",
            decreasing_fillcolor="#f23645",
        ),
        row=1, col=1,
    )

    if show_bollinger:
        fig.add_trace(go.Scatter(x=df.index, y=df["BB_UPPER"], mode="lines", name="BB Upper", line=dict(width=1, color="#787b86"), opacity=.75), row=1, col=1)
        fig.add_trace(go.Scatter(x=df.index, y=df["BB_MID"], mode="lines", name="BB Mid", line=dict(width=1.5, color="#2962ff"), opacity=.9), row=1, col=1)
        fig.add_trace(go.Scatter(x=df.index, y=df["BB_LOWER"], mode="lines", name="BB Lower", line=dict(width=1, color="#787b86"), opacity=.75), row=1, col=1)

    fig.add_trace(go.Bar(x=df.index, y=df["Volume"], name="Volume", marker_color="#90a4ae", opacity=0.55), row=2, col=1)
    fig.add_trace(go.Scatter(x=df.index, y=df["RSI"], mode="lines", name="RSI", line=dict(width=1.5, color="#7e57c2")), row=3, col=1)
    fig.add_hline(y=30, line_dash="dot", line_width=1, line_color="#787b86", row=3, col=1)
    fig.add_hline(y=70, line_dash="dot", line_width=1, line_color="#787b86", row=3, col=1)

    if trade_row is not None:
        try:
            if pd.notna(trade_row.get("target")):
                fig.add_hline(y=float(trade_row["target"]), line_dash="dash", line_width=1.8, line_color="#089981", annotation_text="TARGET", annotation_position="top right", row=1, col=1)
            if pd.notna(trade_row.get("entry")):
                fig.add_hline(y=float(trade_row["entry"]), line_dash="dash", line_width=1.8, line_color="#2962ff", annotation_text="ENTRY", annotation_position="top right", row=1, col=1)
            if pd.notna(trade_row.get("stop")):
                fig.add_hline(y=float(trade_row["stop"]), line_dash="dash", line_width=1.8, line_color="#f23645", annotation_text="STOP", annotation_position="bottom right", row=1, col=1)
            if pd.notna(trade_row.get("confirmation_date")):
                cdate = pd.Timestamp(trade_row["confirmation_date"])
                if cdate in df.index:
                    y = float(df.loc[cdate, "Low"])
                    fig.add_trace(
                        go.Scatter(
                            x=[cdate], y=[y], mode="markers+text", text=["FIRST GREEN"],
                            textposition="bottom center", marker=dict(size=10, color="#089981", symbol="triangle-up"),
                            textfont=dict(size=10, color="#089981"), name="FIRST GREEN",
                        ), row=1, col=1,
                    )
        except Exception:
            pass

    supports, resistances = ([], [])
    if show_sr:
        supports, resistances = _t4_support_resistance(df)
        zone_pct = 0.004

        for i, level in enumerate(supports, start=1):
            price = level["price"]
            fig.add_hrect(
                y0=price * (1-zone_pct), y1=price * (1+zone_pct),
                fillcolor="rgba(8,153,129,0.08)", line_width=0, row=1, col=1,
            )
            fig.add_hline(
                y=price, line_dash="dot", line_width=1.4, line_color="#089981",
                annotation_text=f"S{i}  {price:.2f}  • {level['touches']} touches",
                annotation_position="bottom right", row=1, col=1,
            )
            pts = [(d, p) for d, p, _ in level.get("points", []) if d in df.index]
            if pts:
                fig.add_trace(go.Scatter(
                    x=[p[0] for p in pts], y=[p[1] for p in pts], mode="markers",
                    marker=dict(size=6, color="#089981", symbol="circle-open"),
                    name=f"S{i} touches", showlegend=False,
                ), row=1, col=1)

        for i, level in enumerate(resistances, start=1):
            price = level["price"]
            fig.add_hrect(
                y0=price * (1-zone_pct), y1=price * (1+zone_pct),
                fillcolor="rgba(242,54,69,0.07)", line_width=0, row=1, col=1,
            )
            fig.add_hline(
                y=price, line_dash="dot", line_width=1.4, line_color="#f23645",
                annotation_text=f"R{i}  {price:.2f}  • {level['touches']} touches",
                annotation_position="top right", row=1, col=1,
            )
            pts = [(d, p) for d, p, _ in level.get("points", []) if d in df.index]
            if pts:
                fig.add_trace(go.Scatter(
                    x=[p[0] for p in pts], y=[p[1] for p in pts], mode="markers",
                    marker=dict(size=6, color="#f23645", symbol="circle-open"),
                    name=f"R{i} touches", showlegend=False,
                ), row=1, col=1)

    start_view = df.index[-1] - pd.Timedelta(days=365)
    last_close = float(df["Close"].iloc[-1])
    prev_close = float(df["Close"].iloc[-2]) if len(df) > 1 else last_close
    day_pct = ((last_close / prev_close) - 1) * 100 if prev_close else 0.0
    pct_sign = "+" if day_pct >= 0 else ""

    fig.update_layout(
        title=dict(
            text=f"<b>{ticker}</b>  {last_close:.2f}  <span style='font-size:13px'>{pct_sign}{day_pct:.2f}%</span>",
            x=0.01, xanchor="left", y=.985,
        ),
        height=690,
        autosize=True,
        margin=dict(l=8, r=74, t=58, b=18),
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        font=dict(color="#131722", family="Arial, sans-serif"),
        legend=dict(orientation="h", y=1.02, x=0, font=dict(size=10), bgcolor="rgba(255,255,255,.75)"),
        hovermode="x unified",
        xaxis_rangeslider_visible=False,
        hoverlabel=dict(bgcolor="#ffffff", font_color="#131722"),
    )
    fig.update_xaxes(
        range=[start_view, df.index[-1] + pd.Timedelta(days=5)],
        rangeselector=dict(
            buttons=[
                dict(count=3, label="3M", step="month", stepmode="backward"),
                dict(count=6, label="6M", step="month", stepmode="backward"),
                dict(count=1, label="1Y", step="year", stepmode="backward"),
                dict(count=2, label="2Y", step="year", stepmode="backward"),
                dict(step="all", label="MAX"),
            ],
            bgcolor="#f0f3fa", activecolor="#dbe4ff", font=dict(size=10, color="#131722"),
        ),
        row=1, col=1,
    )
    fig.update_xaxes(showgrid=True, gridcolor="#f0f3fa", gridwidth=1, tickfont=dict(size=10, color="#787b86"), zeroline=False)
    fig.update_yaxes(showgrid=True, gridcolor="#f0f3fa", gridwidth=1, tickfont=dict(size=10, color="#787b86"), automargin=True, zeroline=False)
    fig.update_yaxes(title_text="Price", row=1, col=1, side="right")
    fig.update_yaxes(title_text="Volume", row=2, col=1, side="right")
    fig.update_yaxes(title_text="RSI", range=[0, 100], row=3, col=1, side="right")
    return fig, supports, resistances

def _t4_hebrew_table(df):
    if df is None or df.empty:
        return pd.DataFrame()
    cols = [
        "ticker", "status", "signal_date", "confirmation_date", "entry_date",
        "entry", "target", "stop", "score", "rr", "unrealized_r", "result", "r_multiple"
    ]
    out = df[[c for c in cols if c in df.columns]].copy()
    rename = {
        "ticker": "סימול", "status": "סטטוס", "signal_date": "תאריך איתות",
        "confirmation_date": "FIRST GREEN", "entry_date": "תאריך כניסה",
        "entry": "Entry", "target": "Target", "stop": "Stop", "score": "Score",
        "rr": "RR", "unrealized_r": "R פתוח", "result": "תוצאה", "r_multiple": "R סופי",
    }
    out = out.rename(columns=rename)
    for c in ["Entry", "Target", "Stop", "Score", "RR", "R פתוח", "R סופי"]:
        if c in out.columns:
            out[c] = pd.to_numeric(out[c], errors="coerce").round(3)
    return out




# ============================================================
# V5 PRESENTATION / SCAN LOG / MARKET WATCH
# ============================================================

@st.cache_data(ttl=30, show_spinner=False)
def _t5_quote_snapshot(tickers_tuple):
    """Near-real-time display snapshot. Yahoo data may be delayed."""
    tickers = [str(x).strip().upper() for x in tickers_tuple if str(x).strip()]
    if not tickers:
        return {}

    result = {}
    try:
        daily = yf.download(
            tickers=tickers,
            period="5d",
            interval="1d",
            auto_adjust=True,
            progress=False,
            threads=True,
            group_by="ticker",
        )
    except Exception:
        daily = pd.DataFrame()

    try:
        intra = yf.download(
            tickers=tickers,
            period="1d",
            interval="1m",
            auto_adjust=True,
            prepost=True,
            progress=False,
            threads=True,
            group_by="ticker",
        )
    except Exception:
        intra = pd.DataFrame()

    def get_frame(blob, ticker):
        if blob is None or blob.empty:
            return pd.DataFrame()
        try:
            if isinstance(blob.columns, pd.MultiIndex):
                lv0 = set(str(x) for x in blob.columns.get_level_values(0))
                if ticker in lv0:
                    return blob[ticker].copy()
                if len(tickers) == 1:
                    f = blob.copy()
                    f.columns = f.columns.get_level_values(0)
                    return f
                return pd.DataFrame()
            if len(tickers) == 1:
                return blob.copy()
        except Exception:
            pass
        return pd.DataFrame()

    for ticker in tickers:
        d = get_frame(daily, ticker)
        i = get_frame(intra, ticker)
        dclose = pd.to_numeric(d.get("Close"), errors="coerce").dropna() if not d.empty and "Close" in d.columns else pd.Series(dtype=float)
        iclose = pd.to_numeric(i.get("Close"), errors="coerce").dropna() if not i.empty and "Close" in i.columns else pd.Series(dtype=float)

        if not iclose.empty:
            price = float(iclose.iloc[-1])
        elif not dclose.empty:
            price = float(dclose.iloc[-1])
        else:
            continue

        if len(dclose) >= 2:
            prev = float(dclose.iloc[-2])
        elif len(dclose) == 1:
            prev = float(dclose.iloc[-1])
        else:
            prev = price

        change = ((price / prev) - 1) * 100.0 if prev else 0.0
        result[ticker] = {"price": price, "change_pct": change}
    return result


def _t5_scan_universe(tickers, freeze_date, progress_label):
    """Same frozen Candidate C logic, with a transparent per-ticker scan log."""
    spy_context = _t4_spy_context()
    all_trades = []
    rows = []
    total = len(tickers)
    progress = st.progress(0, text=progress_label)
    chunk_size = 50

    for chunk_start in range(0, total, chunk_size):
        chunk = tickers[chunk_start:chunk_start + chunk_size]
        chunk_data = _t4_download_chunk(tuple(chunk), period="1y")
        for offset, ticker in enumerate(chunk, start=1):
            raw = chunk_data.get(ticker)
            if raw is None or raw.empty:
                rows.append({"ticker": ticker, "status": "DATA ERROR", "candidate_count": 0})
            else:
                found = _t4_scan_ticker(ticker, raw, spy_context, freeze_date)
                if found:
                    all_trades.extend(found)
                    latest_status = str(found[-1].get("status", "CANDIDATE"))
                    rows.append({"ticker": ticker, "status": latest_status, "candidate_count": len(found)})
                else:
                    rows.append({"ticker": ticker, "status": "NO SIGNAL", "candidate_count": 0})

            done = min(chunk_start + offset, total)
            progress.progress(done / total, text=f"{progress_label} • {done}/{total}")
    progress.empty()

    scanlog = pd.DataFrame(rows)
    if not all_trades:
        return pd.DataFrame(), scanlog

    df = pd.DataFrame(all_trades)
    for c in ["signal_date", "confirmation_date", "entry_date", "exit_date"]:
        if c in df.columns:
            df[c] = pd.to_datetime(df[c], errors="coerce")
    df = df.sort_values(["signal_date", "ticker"], ascending=[False, True]).reset_index(drop=True)
    return df, scanlog


def _t5_candidate_frame(df60, df500):
    chunks = []
    for source, frame in [("60", df60), ("500", df500)]:
        if frame is not None and not frame.empty:
            f = frame.copy()
            f["source"] = source
            chunks.append(f)
    if not chunks:
        return pd.DataFrame()
    combined = pd.concat(chunks, ignore_index=True)
    if "signal_date" in combined.columns:
        combined = combined.sort_values("signal_date", ascending=False)
    # One card per ticker; the full ledger remains available below.
    return combined.drop_duplicates(subset=["ticker"], keep="first").reset_index(drop=True)


def _t5_render_market_watch():
    watch = ["SPY", "QQQ", "DIA", "IWM", "^VIX"]
    names = {
        "SPY": "S&P 500",
        "QQQ": "Nasdaq 100",
        "DIA": "Dow Jones",
        "IWM": "Russell 2000",
        "^VIX": "VIX",
    }
    quotes = _t5_quote_snapshot(tuple(watch))
    cards = []
    for ticker in watch:
        q = quotes.get(ticker)
        if q is None:
            price = "—"
            pct = "—"
            cls = "flat"
        else:
            price = f"{q['price']:,.2f}"
            pct = f"{q['change_pct']:+.2f}%"
            cls = "up" if q["change_pct"] >= 0 else "down"
        display_ticker = "VIX" if ticker == "^VIX" else ticker
        cards.append(
            f"""<div class="tv-market-card">
                <div class="tv-market-left"><div class="tv-round">{display_ticker[:3]}</div>
                <div><div class="tv-market-name">{names[ticker]}</div><div class="tv-symbol">{display_ticker}</div></div></div>
                <div class="tv-market-right"><div class="tv-market-price">{price}</div><div class="tv-change {cls}">{pct}</div></div>
            </div>"""
        )
    st.markdown('<div class="tv-market-grid">' + ''.join(cards) + '</div>', unsafe_allow_html=True)
    st.caption("Market Watch מתעדכן בקירוב כל 30 שניות מתוך נרות 1 דקה. נתוני Yahoo Finance עשויים להיות מושהים ואינם feed בורסה רשמי.")


if hasattr(st, "fragment"):
    _t5_market_watch_fragment = st.fragment(run_every="30s")(_t5_render_market_watch)
else:
    _t5_market_watch_fragment = _t5_render_market_watch


def _t5_render_candidate_cards(candidate_df):
    if candidate_df is None or candidate_df.empty:
        st.info("אין כרגע טיקר שעבר את כל תנאי Candidate C. הסורק עדיין יכול להיות תקין לחלוטין.")
        return

    tickers = candidate_df["ticker"].astype(str).tolist()
    quotes = _t5_quote_snapshot(tuple(tickers))
    html = []
    for _, row in candidate_df.iterrows():
        ticker = str(row.get("ticker", ""))
        q = quotes.get(ticker, {})
        price = q.get("price")
        change = q.get("change_pct")
        price_text = f"{price:,.2f}" if isinstance(price, (int, float, np.integer, np.floating)) and np.isfinite(price) else "—"
        change_text = f"{change:+.2f}%" if isinstance(change, (int, float, np.integer, np.floating)) and np.isfinite(change) else "—"
        change_cls = "up" if isinstance(change, (int, float, np.integer, np.floating)) and change >= 0 else "down"
        status = str(row.get("status", ""))
        score = pd.to_numeric(pd.Series([row.get("score")]), errors="coerce").iloc[0]
        rr = pd.to_numeric(pd.Series([row.get("rr")]), errors="coerce").iloc[0]
        score_text = f"{score:.1f}" if pd.notna(score) else "—"
        rr_text = f"{rr:.2f}" if pd.notna(rr) else "—"
        source = str(row.get("source", ""))
        html.append(
            f"""<div class="candidate-card">
                <div class="candidate-top"><div><div class="candidate-ticker">{ticker}</div><div class="candidate-source">Candidate C • Universe {source}</div></div>
                <div class="candidate-price"><div>{price_text}</div><span class="{change_cls}">{change_text}</span></div></div>
                <div class="candidate-meta"><span>סטטוס <b>{status}</b></span><span>Score <b>{score_text}</b></span><span>RR <b>{rr_text}</b></span></div>
            </div>"""
        )
    st.markdown('<div class="candidate-grid">' + ''.join(html) + '</div>', unsafe_allow_html=True)


if hasattr(st, "fragment"):
    _t5_candidate_cards_fragment = st.fragment(run_every="30s")(_t5_render_candidate_cards)
else:
    _t5_candidate_cards_fragment = _t5_render_candidate_cards



LIVE_DEFAULT_TICKERS = [
    "AAPL", "MSFT", "NVDA", "AMD", "TSLA",
    "META", "AMZN", "GOOGL", "AVGO", "PLTR",
    "COIN", "HOOD",
]


def _t51_render_live_watchlist(tickers, candidate_tickers=()):
    """TradingView-style near-live rows. Display only; never changes Candidate C."""
    clean = []
    for t in list(candidate_tickers) + list(tickers):
        t = str(t).strip().upper().replace(".", "-")
        if t and t not in clean:
            clean.append(t)
        if len(clean) >= 20:
            break

    if not clean:
        clean = LIVE_DEFAULT_TICKERS[:12]

    quotes = _t5_quote_snapshot(tuple(clean))
    candidate_set = set(str(x).upper() for x in candidate_tickers)
    rows = []

    for ticker in clean:
        q = quotes.get(ticker)
        if q is None:
            price_text = "—"
            pct_text = "—"
            cls = "flat"
        else:
            price_text = f"{q['price']:,.2f}"
            pct_text = f"{q['change_pct']:+.2f}%"
            cls = "up" if q["change_pct"] >= 0 else "down"

        badge = '<span class="live-candidate">CANDIDATE C</span>' if ticker in candidate_set else ""
        rows.append(
            f'<div class="live-row">'
            f'<div class="live-symbol-wrap">'
            f'<div class="live-avatar">{ticker[:2]}</div>'
            f'<div>'
            f'<div class="live-ticker">{ticker} {badge}</div>'
            f'<div class="live-sub">1m display • near-live</div>'
            f'</div>'
            f'</div>'
            f'<div class="live-quote">'
            f'<div class="live-price">{price_text}</div>'
            f'<div class="live-change {cls}">{pct_text}</div>'
            f'</div>'
            f'</div>'
        )

    st.markdown('<div class="live-board">' + ''.join(rows) + '</div>', unsafe_allow_html=True)
    st.caption(
        f"עודכן: {now_il_str('%H:%M:%S')} • רענון אוטומטי ~30 שניות • "
        "המחירים עשויים להיות מושהים ואינם feed בורסה רשמי."
    )


if hasattr(st, "fragment"):
    _t51_live_watchlist_fragment = st.fragment(run_every="30s")(_t51_render_live_watchlist)
else:
    _t51_live_watchlist_fragment = _t51_render_live_watchlist

def _render_winner_terminal():
    st.markdown(
        """
        <style>
        :root {
            --tv-text:#131722; --tv-muted:#787b86; --tv-border:#e0e3eb;
            --tv-bg:#f8f9fd; --tv-card:#ffffff; --tv-blue:#2962ff;
            --tv-green:#089981; --tv-red:#f23645;
        }
        [data-testid="stAppViewContainer"] {background:var(--tv-bg);}
        [data-testid="stAppViewContainer"] .main .block-container {
            direction: rtl; text-align:right; max-width:1500px;
            padding-top:.65rem; padding-left:clamp(.65rem,2vw,1.8rem); padding-right:clamp(.65rem,2vw,1.8rem);
        }
        [data-testid="stSidebar"] {direction:rtl; text-align:right;}
        [data-testid="stSidebar"] h1 {direction:ltr;text-align:left;white-space:nowrap;font-size:1.25rem!important;}
        [data-testid="stSidebar"][aria-expanded="false"] [data-testid="stSidebarContent"] {overflow:hidden!important;}
        [data-testid="stSidebar"][aria-expanded="false"] h1,
        [data-testid="stSidebar"][aria-expanded="false"] [data-testid="stWidgetLabel"] {visibility:hidden!important;}

        .tv-shell {direction:ltr;display:flex;align-items:center;justify-content:space-between;gap:12px;margin:0 0 12px 0;}
        .tv-brand {display:flex;align-items:center;gap:10px;min-width:0;}
        .tv-logo {font-weight:900;font-size:clamp(1.7rem,4.3vw,3rem);letter-spacing:-.045em;color:var(--tv-text);white-space:nowrap;}
        .tv-version {font-size:.78rem;font-weight:800;border:1px solid var(--tv-border);border-radius:8px;padding:4px 8px;color:var(--tv-muted);background:#fff;white-space:nowrap;}
        .tv-engine-badge {direction:rtl;font-size:.82rem;color:var(--tv-muted);white-space:nowrap;}

        .tv-section {background:var(--tv-card);border:1px solid var(--tv-border);border-radius:16px;padding:18px;margin:0 0 14px 0;box-shadow:0 1px 2px rgba(0,0,0,.02);}
        .tv-section-title {font-size:1.16rem;font-weight:800;color:var(--tv-text);margin:0 0 4px 0;}
        .tv-section-sub {font-size:.85rem;color:var(--tv-muted);margin-bottom:12px;}

        .tv-market-grid {display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:0;border:1px solid var(--tv-border);border-radius:16px;overflow:hidden;background:#fff;margin:0 0 8px 0;direction:ltr;}
        .tv-market-card {min-width:0;padding:14px 15px;display:flex;align-items:center;justify-content:space-between;gap:10px;border-right:1px solid var(--tv-border);}
        .tv-market-card:last-child {border-right:none;}
        .tv-market-left {display:flex;align-items:center;gap:9px;min-width:0;}
        .tv-round {width:38px;height:38px;border-radius:50%;background:#eef2ff;color:#2445a7;display:flex;align-items:center;justify-content:center;font-weight:900;font-size:.72rem;flex:0 0 auto;}
        .tv-market-name {font-weight:750;font-size:.86rem;color:var(--tv-text);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:110px;}
        .tv-symbol {font-size:.72rem;color:var(--tv-muted);font-weight:700;margin-top:2px;}
        .tv-market-right {text-align:right;min-width:72px;}
        .tv-market-price {font-weight:760;font-size:1rem;color:var(--tv-text);white-space:nowrap;}
        .tv-change {font-size:.88rem;font-weight:760;margin-top:2px;}
        .up {color:var(--tv-green)!important;} .down {color:var(--tv-red)!important;} .flat {color:var(--tv-muted)!important;}

        .gate-strip {display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin:10px 0 4px 0;}
        .gate-card {border:1px solid var(--tv-border);border-radius:12px;background:#fff;padding:11px 12px;min-width:0;}
        .gate-label {font-size:.72rem;color:var(--tv-muted);margin-bottom:3px;}
        .gate-value {font-size:1rem;font-weight:800;color:var(--tv-text);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
        .gate-value.ok {color:var(--tv-green);} .gate-value.blocked {color:var(--tv-red);}

        .candidate-grid {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;direction:ltr;}
        .candidate-card {border:1px solid var(--tv-border);border-radius:14px;padding:14px;background:#fff;min-width:0;}
        .candidate-top {display:flex;justify-content:space-between;gap:10px;align-items:flex-start;}
        .candidate-ticker {font-size:1.12rem;font-weight:900;color:var(--tv-text);letter-spacing:.01em;}
        .candidate-source {font-size:.72rem;color:var(--tv-muted);margin-top:3px;}
        .candidate-price {text-align:right;font-size:1.05rem;font-weight:800;color:var(--tv-text);}
        .candidate-price span {font-size:.78rem;display:block;margin-top:2px;}
        .candidate-meta {display:flex;gap:6px;flex-wrap:wrap;margin-top:12px;}
        .candidate-meta span {font-size:.74rem;color:var(--tv-muted);background:#f7f8fa;border-radius:7px;padding:5px 7px;}
        .candidate-meta b {color:var(--tv-text);}

        .engine-rule {border:1px solid #cdd9ff;background:#f6f8ff;border-radius:12px;padding:10px 12px;color:#3c4a6b;font-size:.82rem;margin:9px 0 0 0;direction:ltr;text-align:left;overflow-wrap:anywhere;}
        .js-plotly-plot,.plot-container,div[data-testid="stPlotlyChart"] {direction:ltr!important;}
        div[data-testid="stDataFrame"] {direction:ltr;}
        .st-key-scanner_actions button {min-height:56px;border-radius:12px;font-weight:800;font-size:1rem;}
        .st-key-scanner_actions [data-testid="stHorizontalBlock"] {gap:.7rem;}

        .live-board {
            background:#ffffff;
            border:1px solid var(--tv-border);
            border-radius:18px;
            overflow:hidden;
            box-shadow:0 1px 2px rgba(19,23,34,.03);
            direction:ltr;
        }
        .live-row {
            display:flex;
            align-items:center;
            justify-content:space-between;
            gap:14px;
            padding:13px 16px;
            border-bottom:1px solid #f0f3fa;
        }
        .live-row:last-child {border-bottom:none;}
        .live-symbol-wrap {
            display:flex;
            align-items:center;
            gap:11px;
            min-width:0;
        }
        .live-avatar {
            width:38px;
            height:38px;
            border-radius:50%;
            background:#f0f3fa;
            display:flex;
            align-items:center;
            justify-content:center;
            font-weight:800;
            font-size:12px;
            color:#131722;
            flex:0 0 38px;
        }
        .live-ticker {
            font-weight:800;
            font-size:15px;
            color:#131722;
            white-space:nowrap;
        }
        .live-sub {
            margin-top:2px;
            font-size:11px;
            color:#787b86;
        }
        .live-quote {
            text-align:right;
            min-width:92px;
        }
        .live-price {
            font-weight:700;
            font-size:15px;
            color:#131722;
        }
        .live-change {
            margin-top:2px;
            font-size:13px;
            font-weight:700;
        }
        .live-candidate {
            display:inline-block;
            margin-left:6px;
            padding:2px 6px;
            border-radius:999px;
            background:#e8f5f1;
            color:#089981;
            font-size:9px;
            font-weight:800;
            vertical-align:middle;
        }
        @media (min-width: 900px) {
            .live-board {
                display:grid;
                grid-template-columns:repeat(2, minmax(0, 1fr));
            }
            .live-row:nth-child(odd) {border-right:1px solid #f0f3fa;}
        }

        @media (max-width:1000px){
            .tv-market-grid {grid-template-columns:repeat(2,minmax(0,1fr));}
            .tv-market-card {border-bottom:1px solid var(--tv-border);}
            .candidate-grid {grid-template-columns:repeat(2,minmax(0,1fr));}
        }
        @media (max-width:680px){
            [data-testid="stAppViewContainer"] .main .block-container {padding:.45rem .55rem 1rem .55rem;}
            .tv-shell {align-items:flex-start;margin-top:.2rem;}
            .tv-logo {font-size:2rem;}
            .tv-version {font-size:.68rem;padding:3px 6px;}
            .tv-engine-badge {display:none;}
            .tv-section {padding:12px;border-radius:13px;margin-bottom:10px;}
            .tv-market-grid {grid-template-columns:1fr;border-radius:13px;}
            .tv-market-card {border-right:none;border-bottom:1px solid var(--tv-border);padding:12px 13px;}
            .tv-market-card:last-child {border-bottom:none;}
            .tv-market-name {max-width:none;font-size:.9rem;}
            .tv-market-price {font-size:1.02rem;}
            .gate-strip {grid-template-columns:repeat(2,minmax(0,1fr));}
            .candidate-grid {grid-template-columns:1fr;}
            .candidate-card {padding:12px;}
            .st-key-scanner_actions [data-testid="stHorizontalBlock"] {flex-wrap:wrap!important;}
            .st-key-scanner_actions [data-testid="column"] {min-width:100%!important;flex:1 1 100%!important;width:100%!important;}
            div[data-testid="stPlotlyChart"] {margin-left:-.35rem;margin-right:-.35rem;}
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        <div class="tv-shell">
          <div class="tv-brand"><div class="tv-logo">⚡ WINNER</div><div class="tv-version">TERMINAL V5.1.1 LIVE</div></div>
          <div class="tv-engine-badge">Candidate C • Forward Paper Trading</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not TERMINAL_ENGINE_AVAILABLE:
        st.error(f"מנוע המחקר לא נטען: {TERMINAL_ENGINE_ERROR}")
        st.stop()

    # Session state for the two strictly separated forward experiments.
    for key, default in {
        "t4_60": pd.DataFrame(), "t4_500": pd.DataFrame(),
        "t4_60_last": "—", "t4_500_last": "—",
        "t5_log_60": pd.DataFrame(), "t5_log_500": pd.DataFrame(),
    }.items():
        if key not in st.session_state:
            st.session_state[key] = default

    spy = _t4_spy_context()
    current_ok = False
    spy_price = np.nan
    sma200 = np.nan
    if spy is not None and not spy.empty:
        row = spy.iloc[-1]
        current_ok = bool(row["market_ok"])
        spy_price = float(row["spy_close"])
        sma200 = float(row["spy_sma200"])
    vix = get_vix()

    st.markdown('<div class="tv-section-title">Market watch</div><div class="tv-section-sub">תצוגת שוק בסגנון טרמינל. המחירים מיועדים לניטור, לא לביצוע פקודות.</div>', unsafe_allow_html=True)
    _t5_market_watch_fragment()

    market_text = "פתוח למנוע" if current_ok else "חסום"
    market_cls = "ok" if current_ok else "blocked"
    spy_text = f"{spy_price:.2f}" if np.isfinite(spy_price) else "N/A"
    sma_text = f"{sma200:.2f}" if np.isfinite(sma200) else "N/A"
    vix_text = f"{vix:.2f}" if vix is not None else "N/A"
    st.markdown(
        f"""<div class="gate-strip">
            <div class="gate-card"><div class="gate-label">Candidate C gate</div><div class="gate-value {market_cls}">{market_text}</div></div>
            <div class="gate-card"><div class="gate-label">SPY</div><div class="gate-value">{spy_text}</div></div>
            <div class="gate-card"><div class="gate-label">SPY 200DMA</div><div class="gate-value">{sma_text}</div></div>
            <div class="gate-card"><div class="gate-label">VIX</div><div class="gate-value">{vix_text}</div></div>
        </div>""",
        unsafe_allow_html=True,
    )
    st.markdown('<div class="engine-rule"><b>FROZEN ENGINE:</b> BUY → FIRST_GREEN → Score &gt; 7 → RR ≥ 3 → SPY above 200DMA</div>', unsafe_allow_html=True)

    st.markdown('<br><div class="tv-section-title">סריקות</div><div class="tv-section-sub">ה־60 נשאר Benchmark קפוא. ה־500 הוא ניסוי Forward נפרד עם אותם חוקים בדיוק.</div>', unsafe_allow_html=True)
    with st.container(key="scanner_actions"):
        c60, c500 = st.columns(2)
        with c60:
            run60 = st.button("🟢 סרוק Validation 60", type="primary", use_container_width=True, key="t5_scan_60")
        with c500:
            run500 = st.button("🔎 סרוק Forward 500", use_container_width=True, key="t5_scan_500")

    if run60:
        df, scanlog = _t5_scan_universe(TERMINAL_60_TICKERS, TERMINAL_60_FREEZE, "Validation 60")
        st.session_state.t4_60 = df
        st.session_state.t5_log_60 = scanlog
        valid = int((scanlog["status"] != "DATA ERROR").sum()) if not scanlog.empty else 0
        st.session_state.t4_60_last = f"{now_il_str('%d/%m/%Y %H:%M:%S')} • {valid}/60 תקינים"

    if run500:
        tickers500 = _t4_get_500_universe()
        if len(tickers500) != 500:
            st.error("לא הצלחתי לטעון את יקום 500 המניות הקפוא. נסה שוב בעוד רגע.")
        else:
            df, scanlog = _t5_scan_universe(tickers500, TERMINAL_500_FREEZE, "Forward 500")
            st.session_state.t4_500 = df
            st.session_state.t5_log_500 = scanlog
            valid = int((scanlog["status"] != "DATA ERROR").sum()) if not scanlog.empty else 0
            st.session_state.t4_500_last = f"{now_il_str('%d/%m/%Y %H:%M:%S')} • {valid}/500 תקינים"

    st.caption(f"Validation 60 • סריקה אחרונה: {st.session_state.t4_60_last}")
    st.caption(f"Forward 500 • סריקה אחרונה: {st.session_state.t4_500_last}")

    df60 = st.session_state.t4_60
    df500 = st.session_state.t4_500
    candidate_df = _t5_candidate_frame(df60, df500)

    st.markdown('<div class="tv-section-title">מועמדים שנמצאו</div><div class="tv-section-sub">רק טיקרים שעברו את תנאי Candidate C מופיעים כאן.</div>', unsafe_allow_html=True)
    _t5_candidate_cards_fragment(candidate_df)

    candidate_tickers_live = [] if candidate_df.empty else candidate_df["ticker"].astype(str).tolist()
    scanned_live_options = []
    for _log in [st.session_state.t5_log_500, st.session_state.t5_log_60]:
        if _log is not None and not _log.empty and "ticker" in _log.columns:
            scanned_live_options.extend(_log["ticker"].astype(str).tolist())

    live_options = list(dict.fromkeys(candidate_tickers_live + LIVE_DEFAULT_TICKERS + scanned_live_options))
    st.markdown(
        '<br><div class="tv-section-title">Live Watchlist</div>'
        '<div class="tv-section-sub">תצוגת טיקרים בסגנון TradingView. '
        'מועמדי Candidate C מוצמדים לראש הרשימה. עד 20 טיקרים לתצוגה חיה.</div>',
        unsafe_allow_html=True,
    )

    default_live = candidate_tickers_live[:8]
    for _t in LIVE_DEFAULT_TICKERS:
        if _t not in default_live:
            default_live.append(_t)
        if len(default_live) >= 12:
            break

    live_selected = st.multiselect(
        "טיקרים לתצוגה חיה",
        options=live_options,
        default=[x for x in default_live if x in live_options][:12],
        max_selections=20,
        key="t51_live_symbols",
        label_visibility="collapsed",
    )
    _t51_live_watchlist_fragment(live_selected, tuple(candidate_tickers_live))

    with st.expander("📋 הצג את כל הטיקרים שנסרקו"):
        source_choice = st.radio("יקום", ["500", "60"], horizontal=True, key="t5_log_source")
        log = st.session_state.t5_log_500 if source_choice == "500" else st.session_state.t5_log_60
        if log is None or log.empty:
            universe_preview = _t4_get_500_universe() if source_choice == "500" else TERMINAL_60_TICKERS
            if universe_preview:
                st.caption("עדיין לא בוצעה סריקה בסשן הזה. זו רשימת היקום שיועבר לסורק:")
                st.dataframe(pd.DataFrame({"Ticker": universe_preview}), use_container_width=True, hide_index=True, height=330)
            else:
                st.info("אין רשימת יקום זמינה כרגע.")
        else:
            status_counts = log["status"].value_counts().to_dict()
            st.caption(" • ".join([f"{k}: {v}" for k, v in status_counts.items()]))
            show = log.rename(columns={"ticker":"Ticker", "status":"Status", "candidate_count":"Signals"})
            st.dataframe(show, use_container_width=True, hide_index=True, height=380)

    # Ledger summary, without mixing the validation conclusions of the two universes.
    combined = []
    for source_name, frame in [("60", df60), ("500", df500)]:
        if frame is not None and not frame.empty:
            f = frame.copy(); f["source"] = source_name; combined.append(f)
    combined_df = pd.concat(combined, ignore_index=True) if combined else pd.DataFrame()
    stats = _t4_stats(combined_df)
    open_count = 0 if combined_df.empty else int((combined_df["status"] == "OPEN").sum())
    pending_count = 0 if combined_df.empty else int((combined_df["status"] == "PENDING").sum())
    closed_count = stats["trades"]
    st.markdown(
        f"""<div class="gate-strip">
            <div class="gate-card"><div class="gate-label">Open</div><div class="gate-value">{open_count}</div></div>
            <div class="gate-card"><div class="gate-label">Pending</div><div class="gate-value">{pending_count}</div></div>
            <div class="gate-card"><div class="gate-label">Closed</div><div class="gate-value">{closed_count}</div></div>
            <div class="gate-card"><div class="gate-label">Total R</div><div class="gate-value">{stats['total_r']:.2f}</div></div>
        </div>""", unsafe_allow_html=True,
    )

    st.markdown('<br><div class="tv-section-title">גרף טיקר</div><div class="tv-section-sub">Candles + Bollinger + Volume + RSI + תמיכה/התנגדות לשנתיים. בחר טיקר מרשימת הסריקה או הקלד ידנית.</div>', unsafe_allow_html=True)

    scan_tickers = []
    for log in [st.session_state.t5_log_500, st.session_state.t5_log_60]:
        if log is not None and not log.empty and "ticker" in log.columns:
            scan_tickers.extend(log["ticker"].astype(str).tolist())
    signal_tickers = [] if candidate_df.empty else candidate_df["ticker"].astype(str).tolist()
    options = list(dict.fromkeys(signal_tickers + scan_tickers + TERMINAL_60_TICKERS))
    if not options:
        options = ["AAPL"]

    default_index = 0
    chart_ticker = st.selectbox("Ticker", options, index=default_index, key="t5_chart_select")
    manual = st.text_input("טיקר אחר", value="", placeholder="למשל AMD", key="t5_manual_ticker")
    if manual.strip():
        chart_ticker = manual.strip().upper().replace(".", "-")

    selected_quote = _t5_quote_snapshot((chart_ticker,)).get(chart_ticker, {})
    if selected_quote:
        q_price = selected_quote.get("price")
        q_change = selected_quote.get("change_pct")
        q_cls = "up" if q_change is not None and q_change >= 0 else "down"
        st.markdown(
            f"""<div class="gate-strip">
                <div class="gate-card"><div class="gate-label">{chart_ticker} • Near-live</div><div class="gate-value">{q_price:,.2f}</div></div>
                <div class="gate-card"><div class="gate-label">שינוי יומי</div><div class="gate-value {q_cls}">{q_change:+.2f}%</div></div>
                <div class="gate-card"><div class="gate-label">רענון</div><div class="gate-value">{now_il_str('%H:%M:%S')}</div></div>
            </div>""",
            unsafe_allow_html=True,
        )

    show_sr = st.toggle("📍 תמיכה / התנגדות 2Y", value=True, key="t5_show_sr")
    show_bb = st.toggle("Bollinger Bands", value=True, key="t5_show_bb")

    if chart_ticker:
        chart_df = _t4_chart_data(chart_ticker)
        if chart_df is None or chart_df.empty:
            st.warning("לא הצלחתי לטעון נתונים לגרף הזה.")
        else:
            trade_row = _t4_trade_for_ticker(chart_ticker, [df60, df500])
            fig, supports, resistances = _t4_make_chart(chart_ticker, chart_df, trade_row, show_sr, show_bb)
            st.plotly_chart(
                fig, use_container_width=True,
                config={"displaylogo": False, "scrollZoom": True, "responsive": True, "modeBarButtonsToRemove": ["lasso2d", "select2d"]},
            )

            if show_sr:
                current = float(chart_df["Close"].iloc[-1])
                sr_rows = []
                for i, x in enumerate(resistances, start=1):
                    sr_rows.append({"Ticker": chart_ticker, "Level": f"R{i}", "Price": round(x["price"], 2), "Distance": f"{(x['price']/current-1)*100:+.2f}%", "Touches": x["touches"], "Last touch": pd.Timestamp(x["last_touch"]).date()})
                for i, x in enumerate(supports, start=1):
                    sr_rows.append({"Ticker": chart_ticker, "Level": f"S{i}", "Price": round(x["price"], 2), "Distance": f"{(x['price']/current-1)*100:+.2f}%", "Touches": x["touches"], "Last touch": pd.Timestamp(x["last_touch"]).date()})
                if sr_rows:
                    st.dataframe(pd.DataFrame(sr_rows), use_container_width=True, hide_index=True)
                else:
                    st.caption("לא נמצאו מספיק נגיעות חוזרות בשנתיים האחרונות כדי להציג רמות משמעותיות.")

    st.caption("WINNER V5.1.1 LIVE הוא כלי מחקר ו־Forward Paper Trading. תצוגת ה־Live Watchlist משתמשת בנתוני 1 דקה מ־Yahoo ועשויה להיות מושהית; Candidate C נשאר קפוא ואינו משתנה בגלל התצוגה החיה, העיצוב, הגרף או רמות S/R.")


if APP_VIEW == "⚡ טרמינל":
    _render_winner_terminal()
    st.stop()


# ============================================================
# UI
# ============================================================

st.title("🏆 WINNER V3")

st.caption(
    "Research Scanner • Bollinger • RSI • Volume • RR"
)

vix = get_vix()
universe = get_universe()

m1, m2, m3, m4 = st.columns(4)

m1.metric(
    "Universe",
    len(universe)
)

m2.metric(
    "VIX",
    f"{vix:.2f}"
    if vix is not None
    else "N/A"
)

m3.metric(
    "Scans",
    st.session_state.scan_count
)

m4.metric(
    "Signals",
    len(st.session_state.signals)
)

if len(universe) < 500:

    st.warning(
        "⚠️ Full ticker universe unavailable. "
        f"Using fallback universe of "
        f"{len(universe)} real unique symbols."
    )

if st.session_state.last_scan:

    st.info(
        f"Last scan: "
        f"{st.session_state.last_scan}"
    )


# ============================================================
# SCAN BUTTON
# ============================================================

if st.button(
    f"🔥 SCAN {NUM_SCAN} NOW",
    type="primary",
    use_container_width=True
):

    results, scanned = run_scan()

    if results:

        st.success(
            f"Scanned {scanned} symbols • "
            f"Found {len(results)} valid signals"
        )

    else:

        st.warning(
            f"Scanned {scanned} symbols • "
            "No valid signals found. "
            "No signal is better than a bad signal."
        )


# ============================================================
# SIGNAL TABLE
# ============================================================

st.divider()

st.subheader("🏆 Current Signals")

if st.session_state.signals:

    display = pd.DataFrame([
        {
            k: v
            for k, v in x.items()
            if k != "df"
        }
        for x in st.session_state.signals
    ])

    order = [
        "ticker",
        "side",
        "type",
        "score",
        "rr",
        "price",
        "target",
        "stop",
        "potential_pct",
        "rsi",
        "volume",
        "distance",
        "vix"
    ]

    existing = [
        x
        for x in order
        if x in display.columns
    ]

    st.dataframe(
        display[existing],
        use_container_width=True,
        hide_index=True
    )

else:

    st.info(
        "No current signals."
    )


# ============================================================
# MANUAL ANALYSIS
# ============================================================

st.divider()

st.subheader("🔎 Manual Stock Analysis")

manual = st.text_input(
    "Ticker",
    value="AMD"
).upper().strip()

c1, c2 = st.columns(2)

with c1:

    if st.button(
        "Analyze ticker",
        use_container_width=True
    ):

        result = analyze_signal(
            manual,
            "STRICT"
        )

        df = download_stock(
            manual,
            INTERVAL
        )

        if df is None:

            st.error(
                "No market data."
            )

        else:

            if result:

                st.success(
                    f"{result['side']} "
                    f"{manual} | "
                    f"Score {result['score']} | "
                    f"RR {result['rr']}"
                )

            else:

                st.warning(
                    "No STRICT signal right now."
                )

            fig = go.Figure()

            fig.add_trace(
                go.Candlestick(
                    x=df.index,
                    open=df["Open"],
                    high=df["High"],
                    low=df["Low"],
                    close=df["Close"],
                    name=manual
                )
            )

            fig.add_trace(
                go.Scatter(
                    x=df.index,
                    y=df["BB_LOW"],
                    name="BB Low"
                )
            )

            fig.add_trace(
                go.Scatter(
                    x=df.index,
                    y=df["BB_MID"],
                    name="BB Mid"
                )
            )

            fig.add_trace(
                go.Scatter(
                    x=df.index,
                    y=df["BB_HIGH"],
                    name="BB High"
                )
            )

            fig.update_layout(
                height=600,
                xaxis_rangeslider_visible=False
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

with c2:

    if st.button(
        "🧪 Backtest ticker",
        use_container_width=True
    ):

        with st.spinner(
            f"Backtesting {manual}..."
        ):

            result = backtest_ticker(
                manual
            )

        if result is None:

            st.error(
                "Not enough historical data."
            )

        else:

            st.write(
                f"### {manual} Backtest"
            )

            b1, b2 = st.columns(2)

            b1.metric(
                "Trades",
                result["trades"]
            )

            b2.metric(
                "Win Rate",
                f"{result['win_rate']}%"
            )

            b3, b4 = st.columns(2)

            b3.metric(
                "Wins",
                result["wins"]
            )

            b4.metric(
                "Losses",
                result["losses"]
            )

            st.metric(
                "Average RR",
                result["avg_rr"]
            )


# ============================================================
# HISTORY
# ============================================================

st.divider()

with st.expander(
    "📚 Signal History"
):

    if st.session_state.history:

        history_df = pd.DataFrame(
            st.session_state.history
        )

        st.dataframe(
            history_df,
            use_container_width=True,
            hide_index=True
        )

    else:

        st.caption(
            "No signal history yet."
        )


st.caption(
    f"{APP_VERSION} • "
    f"{now_il_str('%d/%m/%Y %H:%M:%S')} • "
    "Research tool — not financial advice"
)


# ============================================================
# WINNER V3 - RESEARCH LAB
# ============================================================

st.divider()
st.header("🔬 WINNER V3 RESEARCH LAB")

st.caption(
    "BUY-only mean-reversion research. "
    "We compare entry timing, then drill into FIRST_GREEN only."
)

try:
    from research import (
        backtest_universe,
        backtest_entry_modes,
        create_research_report,
        calculate_statistics,
        add_indicators,
        build_signal,
    )

    RESEARCH_TICKERS = [
        "AAPL", "MSFT", "NVDA", "AMD", "AMZN",
        "META", "GOOGL", "TSLA", "AVGO", "NFLX",
        "JPM", "BAC", "GS", "XOM", "CVX",
        "LLY", "JNJ", "WMT", "HD", "COST",
        "BA", "CAT", "DIS", "UBER", "PLTR",
        "CRM", "ORCL", "QCOM", "MU", "SPY"
    ]

    if "buy_research_trades" not in st.session_state:
        st.session_state.buy_research_trades = pd.DataFrame()

    if "buy_research_meta" not in st.session_state:
        st.session_state.buy_research_meta = {}

    def _round_research_table(df):
        if df is None or df.empty:
            return pd.DataFrame()

        out = df.copy()
        numeric_cols = [
            "win_rate",
            "profit_factor",
            "expectancy_r",
            "total_r",
            "avg_r",
            "avg_rr",
            "max_drawdown_r",
        ]

        for col in numeric_cols:
            if col in out.columns:
                out[col] = pd.to_numeric(
                    out[col],
                    errors="coerce"
                ).round(3)

        return out

    def _first_green_by_year(first_green_trades):
        if first_green_trades is None or first_green_trades.empty:
            return pd.DataFrame()

        data = first_green_trades.copy()
        data["year"] = pd.to_datetime(
            data["signal_date"]
        ).dt.year

        rows = []

        for year, group in data.groupby("year"):
            stats = calculate_statistics(group)
            stats["year"] = int(year)
            rows.append(stats)

        if not rows:
            return pd.DataFrame()

        cols = ["year"] + [
            c for c in rows[0]
            if c != "year"
        ]

        return (
            pd.DataFrame(rows)[cols]
            .sort_values("year")
            .reset_index(drop=True)
        )

    def _score_rr_matrix(first_green_trades):
        if first_green_trades is None or first_green_trades.empty:
            return pd.DataFrame()

        data = first_green_trades.copy()

        data["score_bucket"] = pd.cut(
            pd.to_numeric(data["score"], errors="coerce"),
            bins=[-np.inf, 4, 5, 6, 7, np.inf],
            labels=["<=4", "4-5", "5-6", "6-7", ">7"],
            right=True,
        )

        data["rr_bucket"] = pd.cut(
            pd.to_numeric(data["rr"], errors="coerce"),
            bins=[1.5, 2.0, 3.0, np.inf],
            labels=["1.5-2", "2-3", "3+"],
            include_lowest=True,
            right=False,
        )

        rows = []

        for (score_bucket, rr_bucket), group in data.groupby(
            ["score_bucket", "rr_bucket"],
            observed=True,
        ):
            stats = calculate_statistics(group)
            stats["score"] = str(score_bucket)
            stats["rr_range"] = str(rr_bucket)
            stats["sample_note"] = (
                "OK" if stats["trades"] >= 30 else "SMALL"
            )
            rows.append(stats)

        if not rows:
            return pd.DataFrame()

        cols = [
            "score",
            "rr_range",
            "trades",
            "wins",
            "losses",
            "win_rate",
            "profit_factor",
            "expectancy_r",
            "total_r",
            "avg_rr",
            "max_drawdown_r",
            "sample_note",
        ]

        result = pd.DataFrame(rows)

        return result[[
            c for c in cols
            if c in result.columns
        ]]

    rc1, rc2, rc3 = st.columns(3)

    with rc1:
        research_period = st.selectbox(
            "Research period",
            ["2y", "5y", "10y"],
            index=1,
            key="research_period"
        )

    with rc2:
        research_size = st.selectbox(
            "Research sample",
            [10, 20, 30],
            index=2,
            key="research_size"
        )

    with rc3:
        confirmation_window = st.selectbox(
            "Confirmation window",
            [1, 2, 3, 4, 5],
            index=2,
            key="confirmation_window"
        )

    st.info(
        f"BUY-only test • {research_size} liquid symbols • "
        f"Period: {research_period} • "
        f"Confirmation search: up to {confirmation_window} bars"
    )

    st.markdown(
        "**BASE** = enter next bar open  •  "
        "**FIRST GREEN** = green candle + close above previous close  •  "
        "**CONFIRMED** = FIRST GREEN + close above previous high"
    )

    if st.button(
        "🧪 COMPARE BUY ENTRY MODES",
        type="primary",
        use_container_width=True,
        key="run_buy_mode_research"
    ):

        selected_tickers = RESEARCH_TICKERS[:research_size]

        research_progress = st.progress(
            0,
            text="Preparing BUY-only research..."
        )

        def update_research_progress(current, total, ticker):
            research_progress.progress(
                current / total,
                text=f"Testing {ticker} • {current}/{total}"
            )

        research_config = {
            "confirmation_window": confirmation_window
        }

        with st.spinner(
            "Running BASE vs FIRST GREEN vs CONFIRMED..."
        ):

            trades = backtest_entry_modes(
                tickers=selected_tickers,
                period=research_period,
                config=research_config,
                progress_callback=update_research_progress,
                side_filter="BUY"
            )

        research_progress.empty()

        if trades.empty:
            st.warning(
                "No BUY trades matched the research rules."
            )

        else:
            st.session_state.buy_research_trades = trades.copy()
            st.session_state.buy_research_meta = {
                "period": research_period,
                "size": research_size,
                "confirmation_window": confirmation_window,
            }

    trades = st.session_state.buy_research_trades

    if trades is not None and not trades.empty:

        report = create_research_report(trades)
        comparison = report["by_entry_mode"]
        meta = st.session_state.buy_research_meta

        st.success(
            "Research results loaded • "
            f"{len(trades)} simulated trades across all entry modes"
        )

        if meta:
            st.caption(
                f"Saved result: {meta.get('size', '?')} symbols • "
                f"{meta.get('period', '?')} • "
                f"confirmation window {meta.get('confirmation_window', '?')}"
            )

        if not comparison.empty:

            display_cols = [
                "entry_mode",
                "trades",
                "wins",
                "losses",
                "win_rate",
                "profit_factor",
                "expectancy_r",
                "total_r",
                "avg_rr",
                "max_drawdown_r"
            ]

            comparison_display = comparison[[
                c for c in display_cols
                if c in comparison.columns
            ]].copy()

            comparison_display = _round_research_table(
                comparison_display
            )

            st.subheader("📊 BASE vs FIRST GREEN vs CONFIRMED")

            st.dataframe(
                comparison_display,
                use_container_width=True,
                hide_index=True
            )

            st.caption(
                "Descriptive comparison only. "
                "We care about consistency, not a single best-looking number."
            )

        if not report["entry_mode_by_year"].empty:

            st.subheader("📅 Entry Mode Performance by Year")

            year_table = _round_research_table(
                report["entry_mode_by_year"]
            )

            st.dataframe(
                year_table,
                use_container_width=True,
                hide_index=True
            )

        first_green = trades[
            trades["entry_mode"] == "FIRST_GREEN"
        ].copy()

        st.divider()
        st.header("🟢 FIRST_GREEN DEEP DIVE")

        st.caption(
            "Only FIRST_GREEN BUY trades are shown below. "
            "This avoids mixing BASE and CONFIRMED into the score/RR analysis."
        )

        if first_green.empty:
            st.warning(
                "No FIRST_GREEN trades are available in this run."
            )

        else:
            fg_stats = calculate_statistics(first_green)

            fg1, fg2, fg3, fg4 = st.columns(4)

            fg1.metric(
                "FIRST_GREEN Trades",
                fg_stats["trades"]
            )

            fg2.metric(
                "Win Rate",
                f"{fg_stats['win_rate']:.2f}%"
            )

            fg_pf = fg_stats["profit_factor"]

            fg3.metric(
                "Profit Factor",
                "∞" if np.isinf(fg_pf) else f"{fg_pf:.3f}"
            )

            fg4.metric(
                "Expectancy",
                f"{fg_stats['expectancy_r']:.3f} R"
            )

            fg5, fg6, fg7 = st.columns(3)

            fg5.metric(
                "Total R",
                f"{fg_stats['total_r']:.3f}"
            )

            fg6.metric(
                "Max Drawdown",
                f"{fg_stats['max_drawdown_r']:.3f} R"
            )

            fg7.metric(
                "Average RR",
                f"{fg_stats['avg_rr']:.3f}"
            )

            fg_report = create_research_report(first_green)

            st.subheader("📅 FIRST_GREEN by Year")

            fg_year = _round_research_table(
                _first_green_by_year(first_green)
            )

            if not fg_year.empty:
                st.dataframe(
                    fg_year,
                    use_container_width=True,
                    hide_index=True
                )

            st.subheader("🎯 FIRST_GREEN by Score")

            fg_score = _round_research_table(
                fg_report["by_score"]
            )

            if not fg_score.empty:
                st.dataframe(
                    fg_score,
                    use_container_width=True,
                    hide_index=True
                )

            st.subheader("⚖️ FIRST_GREEN by RR")

            fg_rr = _round_research_table(
                fg_report["by_rr"]
            )

            if not fg_rr.empty:
                st.dataframe(
                    fg_rr,
                    use_container_width=True,
                    hide_index=True
                )

            st.subheader("🧩 FIRST_GREEN Score × RR")

            st.caption(
                "SMALL means fewer than 30 historical trades in that cell. "
                "Treat small samples cautiously and do not optimize around them."
            )

            score_rr = _round_research_table(
                _score_rr_matrix(first_green)
            )

            if not score_rr.empty:
                st.dataframe(
                    score_rr,
                    use_container_width=True,
                    hide_index=True
                )

            with st.expander(
                "📋 View FIRST_GREEN trades only"
            ):
                st.dataframe(
                    first_green,
                    use_container_width=True,
                    hide_index=True
                )

        with st.expander(
            "📋 View all BUY research trades"
        ):
            st.dataframe(
                trades,
                use_container_width=True,
                hide_index=True
            )

        if st.button(
            "🗑️ Clear saved research results",
            use_container_width=True,
            key="clear_saved_research"
        ):
            st.session_state.buy_research_trades = pd.DataFrame()
            st.session_state.buy_research_meta = {}
            st.rerun()

    # ====================================================
    # FROZEN OUT-OF-SAMPLE VALIDATION
    # ====================================================

    st.divider()
    st.header("🧪 OUT-OF-SAMPLE VALIDATION")

    st.caption(
        "Frozen symbol-holdout test. These 30 symbols were not used "
        "to choose the two candidate setups. Rules are fixed before "
        "seeing the results."
    )

    OOS_TICKERS = [
        "ADBE", "INTC", "AMAT", "LRCX", "KLAC",
        "PANW", "CRWD", "SNOW", "NET", "ABNB",
        "BKNG", "COIN", "HOOD", "MSTR", "WFC",
        "C", "MS", "UNH", "ABBV", "MRK",
        "LOW", "NKE", "GE", "MMM", "TMO",
        "PEP", "KO", "MCD", "SBUX", "PYPL"
    ]

    OOS_PERIOD = "5y"
    OOS_CONFIRMATION_WINDOW = 3

    if "oos_research_trades" not in st.session_state:
        st.session_state.oos_research_trades = pd.DataFrame()

    if "oos_research_meta" not in st.session_state:
        st.session_state.oos_research_meta = {}

    st.markdown(
        "**Frozen Candidate A:** FIRST_GREEN + Score >5 and ≤6 + RR ≥2 and <3  "
        "\n\n**Frozen Candidate B:** FIRST_GREEN + Score >7 + RR ≥3"
    )

    st.info(
        f"Holdout universe: {len(OOS_TICKERS)} unseen liquid symbols • "
        f"Period: {OOS_PERIOD} • Confirmation window: {OOS_CONFIRMATION_WINDOW}"
    )

    overlap = sorted(set(RESEARCH_TICKERS) & set(OOS_TICKERS))
    if overlap:
        st.error(
            "OOS universe overlaps the development universe: "
            + ", ".join(overlap)
        )

    if st.button(
        "🔒 RUN FROZEN OUT-OF-SAMPLE TEST",
        type="primary",
        use_container_width=True,
        key="run_oos_validation"
    ):
        oos_progress = st.progress(
            0,
            text="Preparing frozen OOS validation..."
        )

        def update_oos_progress(current, total, ticker):
            oos_progress.progress(
                current / total,
                text=f"OOS {ticker} • {current}/{total}"
            )

        with st.spinner(
            "Running FIRST_GREEN on unseen symbols..."
        ):
            oos_trades = backtest_universe(
                tickers=OOS_TICKERS,
                period=OOS_PERIOD,
                config={
                    "confirmation_window": OOS_CONFIRMATION_WINDOW
                },
                progress_callback=update_oos_progress,
                entry_mode="FIRST_GREEN",
                side_filter="BUY"
            )

        oos_progress.empty()

        if oos_trades.empty:
            st.warning(
                "No FIRST_GREEN BUY trades were found in the OOS universe."
            )
        else:
            st.session_state.oos_research_trades = oos_trades.copy()
            st.session_state.oos_research_meta = {
                "period": OOS_PERIOD,
                "confirmation_window": OOS_CONFIRMATION_WINDOW,
                "symbols": list(OOS_TICKERS),
            }

    oos_trades = st.session_state.oos_research_trades

    if oos_trades is not None and not oos_trades.empty:
        oos_all_stats = calculate_statistics(oos_trades)

        candidate_a = oos_trades[
            (pd.to_numeric(oos_trades["score"], errors="coerce") > 5)
            & (pd.to_numeric(oos_trades["score"], errors="coerce") <= 6)
            & (pd.to_numeric(oos_trades["rr"], errors="coerce") >= 2)
            & (pd.to_numeric(oos_trades["rr"], errors="coerce") < 3)
        ].copy()

        candidate_b = oos_trades[
            (pd.to_numeric(oos_trades["score"], errors="coerce") > 7)
            & (pd.to_numeric(oos_trades["rr"], errors="coerce") >= 3)
        ].copy()

        a_stats = calculate_statistics(candidate_a)
        b_stats = calculate_statistics(candidate_b)

        st.success(
            "Frozen OOS result loaded • "
            f"{oos_all_stats['trades']} FIRST_GREEN trades before candidate filters"
        )

        st.subheader("📊 Frozen Candidate Comparison")

        candidate_rows = []
        for name, frame, stats in [
            ("A: Score 5-6 + RR 2-3", candidate_a, a_stats),
            ("B: Score >7 + RR 3+", candidate_b, b_stats),
        ]:
            candidate_rows.append({
                "candidate": name,
                "trades": stats["trades"],
                "wins": stats["wins"],
                "losses": stats["losses"],
                "win_rate": stats["win_rate"],
                "profit_factor": stats["profit_factor"],
                "expectancy_r": stats["expectancy_r"],
                "total_r": stats["total_r"],
                "avg_rr": stats["avg_rr"],
                "max_drawdown_r": stats["max_drawdown_r"],
                "unique_tickers": (
                    int(frame["ticker"].nunique())
                    if not frame.empty and "ticker" in frame.columns
                    else 0
                ),
                "sample_note": (
                    "OK" if stats["trades"] >= 30 else "SMALL"
                ),
            })

        candidate_table = _round_research_table(
            pd.DataFrame(candidate_rows)
        )

        st.dataframe(
            candidate_table,
            use_container_width=True,
            hide_index=True
        )

        st.caption(
            "This is a symbol-holdout validation, not a final proof. "
            "Do not change the frozen rules based on this table; the next "
            "stage is a separate time holdout / walk-forward check."
        )

        st.subheader("📅 Candidate A by Year")
        a_year = _round_research_table(
            _first_green_by_year(candidate_a)
        )
        if a_year.empty:
            st.info("Candidate A has no OOS trades.")
        else:
            st.dataframe(
                a_year,
                use_container_width=True,
                hide_index=True
            )

        st.subheader("📅 Candidate B by Year")
        b_year = _round_research_table(
            _first_green_by_year(candidate_b)
        )
        if b_year.empty:
            st.info("Candidate B has no OOS trades.")
        else:
            st.dataframe(
                b_year,
                use_container_width=True,
                hide_index=True
            )

        with st.expander("📋 View frozen OOS trades"):
            st.dataframe(
                oos_trades,
                use_container_width=True,
                hide_index=True
            )

        if st.button(
            "🗑️ Clear OOS validation results",
            use_container_width=True,
            key="clear_oos_research"
        ):
            st.session_state.oos_research_trades = pd.DataFrame()
            st.session_state.oos_research_meta = {}
            st.rerun()



    # ====================================================
    # FROZEN TEMPORAL HOLDOUT - CANDIDATE B
    # ====================================================

    st.divider()
    st.header("⏳ TEMPORAL HOLDOUT — CANDIDATE B")

    st.caption(
        "Candidate B stays frozen: FIRST_GREEN + Score >7 + RR ≥3. "
        "This test goes back to older years that were not used in the "
        "5-year development / symbol-holdout work. It is an additional "
        "temporal robustness check, not a substitute for future paper trading."
    )

    TEMPORAL_PERIOD = "10y"
    TEMPORAL_CUTOFF = pd.Timestamp("2021-01-01")
    TEMPORAL_CONFIRMATION_WINDOW = 3
    TEMPORAL_SL_PCT = 4.0

    if "temporal_research_trades" not in st.session_state:
        st.session_state.temporal_research_trades = pd.DataFrame()

    if "temporal_research_meta" not in st.session_state:
        st.session_state.temporal_research_meta = {}

    def _candidate_b_filter(frame):
        if frame is None or frame.empty:
            return pd.DataFrame()

        score = pd.to_numeric(frame["score"], errors="coerce")
        rr = pd.to_numeric(frame["rr"], errors="coerce")

        return frame[
            (score > 7)
            & (rr >= 3)
        ].copy()

    def _stats_row(label, frame):
        stats = calculate_statistics(frame)
        return {
            "sample": label,
            "trades": stats["trades"],
            "wins": stats["wins"],
            "losses": stats["losses"],
            "win_rate": stats["win_rate"],
            "profit_factor": stats["profit_factor"],
            "expectancy_r": stats["expectancy_r"],
            "total_r": stats["total_r"],
            "avg_rr": stats["avg_rr"],
            "max_drawdown_r": stats["max_drawdown_r"],
            "unique_tickers": (
                int(frame["ticker"].nunique())
                if frame is not None
                and not frame.empty
                and "ticker" in frame.columns
                else 0
            ),
        }

    def _apply_round_trip_cost(frame, bps):
        if frame is None or frame.empty:
            return pd.DataFrame()

        adjusted = frame.copy()

        # Risk is 4% of entry in this frozen research setup.
        # Example: 25 bps round trip = 0.25% / 4% = 0.0625 R.
        cost_r = (float(bps) / 10000.0) / (TEMPORAL_SL_PCT / 100.0)

        adjusted["r_multiple_raw"] = pd.to_numeric(
            adjusted["r_multiple"],
            errors="coerce"
        )
        adjusted["r_multiple"] = (
            adjusted["r_multiple_raw"] - cost_r
        )

        return adjusted

    st.markdown(
        "**Frozen rule:** BUY only → FIRST_GREEN → Score >7 → RR ≥3  "
        "\n\n**New time holdout:** signals before 01/01/2021 on the 30 OOS symbols."
    )

    st.info(
        f"Universe: same {len(OOS_TICKERS)} symbol-holdout names • "
        f"Download window: {TEMPORAL_PERIOD} • "
        "Primary holdout: dates before 2021"
    )

    if st.button(
        "🧪 RUN TEMPORAL HOLDOUT — CANDIDATE B",
        type="primary",
        use_container_width=True,
        key="run_temporal_holdout"
    ):
        temporal_progress = st.progress(
            0,
            text="Preparing temporal holdout..."
        )

        def update_temporal_progress(current, total, ticker):
            temporal_progress.progress(
                current / total,
                text=f"Temporal {ticker} • {current}/{total}"
            )

        with st.spinner(
            "Running frozen Candidate B across older history..."
        ):
            temporal_all = backtest_universe(
                tickers=OOS_TICKERS,
                period=TEMPORAL_PERIOD,
                config={
                    "confirmation_window": TEMPORAL_CONFIRMATION_WINDOW,
                    "sl_pct": TEMPORAL_SL_PCT,
                },
                progress_callback=update_temporal_progress,
                entry_mode="FIRST_GREEN",
                side_filter="BUY"
            )

        temporal_progress.empty()

        if temporal_all.empty:
            st.warning(
                "No FIRST_GREEN BUY trades were found in the temporal run."
            )
        else:
            temporal_b = _candidate_b_filter(temporal_all)

            st.session_state.temporal_research_trades = temporal_b.copy()
            st.session_state.temporal_research_meta = {
                "period": TEMPORAL_PERIOD,
                "cutoff": str(TEMPORAL_CUTOFF.date()),
                "confirmation_window": TEMPORAL_CONFIRMATION_WINDOW,
                "sl_pct": TEMPORAL_SL_PCT,
                "symbols": list(OOS_TICKERS),
            }

    temporal_b = st.session_state.temporal_research_trades

    if temporal_b is not None and not temporal_b.empty:

        signal_dates = pd.to_datetime(
            temporal_b["signal_date"],
            errors="coerce"
        )

        old_holdout = temporal_b[
            signal_dates < TEMPORAL_CUTOFF
        ].copy()

        seen_reference = temporal_b[
            signal_dates >= TEMPORAL_CUTOFF
        ].copy()

        st.success(
            "Frozen Candidate B temporal result loaded • "
            f"{len(temporal_b)} total Candidate B trades"
        )

        st.subheader("📊 Temporal Split")

        temporal_table = _round_research_table(
            pd.DataFrame([
                _stats_row(
                    "UNSEEN older holdout (<2021)",
                    old_holdout
                ),
                _stats_row(
                    "Previously seen era (2021+)",
                    seen_reference
                ),
            ])
        )

        st.dataframe(
            temporal_table,
            use_container_width=True,
            hide_index=True
        )

        st.caption(
            "The pre-2021 row is the important new evidence here. "
            "The 2021+ row is shown only as a reference because those years "
            "were already visible during development."
        )

        st.subheader("📅 Candidate B — Older Holdout by Year")

        old_year = _round_research_table(
            _first_green_by_year(old_holdout)
        )

        if old_year.empty:
            st.info(
                "No frozen Candidate B trades occurred before 2021."
            )
        else:
            st.dataframe(
                old_year,
                use_container_width=True,
                hide_index=True
            )

        st.subheader("💸 Cost / Slippage Stress — Older Holdout")

        st.caption(
            "Round-trip basis points are subtracted from every trade. "
            "This is a simple stress test, not a full execution simulator."
        )

        stress_rows = []

        for bps in [0, 10, 25, 50]:
            stressed = _apply_round_trip_cost(
                old_holdout,
                bps
            )
            stats = calculate_statistics(stressed)

            stress_rows.append({
                "round_trip_bps": bps,
                "trades": stats["trades"],
                "wins_after_cost": stats["wins"],
                "losses_after_cost": stats["losses"],
                "win_rate": stats["win_rate"],
                "profit_factor": stats["profit_factor"],
                "expectancy_r": stats["expectancy_r"],
                "total_r": stats["total_r"],
                "max_drawdown_r": stats["max_drawdown_r"],
            })

        stress_table = _round_research_table(
            pd.DataFrame(stress_rows)
        )

        st.dataframe(
            stress_table,
            use_container_width=True,
            hide_index=True
        )

        st.warning(
            "Do not change Candidate B from this result. "
            "After this historical robustness check, the clean next test is "
            "forward paper trading on signals that occur after the rules were frozen."
        )

        with st.expander(
            "📋 View Candidate B temporal trades"
        ):
            st.dataframe(
                temporal_b,
                use_container_width=True,
                hide_index=True
            )

        if st.button(
            "🗑️ Clear temporal holdout results",
            use_container_width=True,
            key="clear_temporal_holdout"
        ):
            st.session_state.temporal_research_trades = pd.DataFrame()
            st.session_state.temporal_research_meta = {}
            st.rerun()



    # ====================================================
    # MARKET REGIME DIAGNOSTIC - FROZEN CANDIDATE B
    # ====================================================

    st.divider()
    st.header("🌦️ MARKET REGIME DIAGNOSTIC — CANDIDATE B")

    st.caption(
        "Candidate B remains frozen: FIRST_GREEN + Score >7 + RR ≥3. "
        "This section does NOT optimize the rule. It only asks whether "
        "performance changed with broad market regime."
    )

    REGIME_PERIOD = "10y"
    REGIME_CUTOFF = pd.Timestamp("2021-01-01")
    REGIME_CONFIRMATION_WINDOW = 3
    REGIME_SL_PCT = 4.0

    if "regime_candidate_b" not in st.session_state:
        st.session_state.regime_candidate_b = pd.DataFrame()

    if "regime_meta" not in st.session_state:
        st.session_state.regime_meta = {}

    @st.cache_data(ttl=21600)
    def _download_regime_context(period="10y"):
        def _close_series(symbol):
            df = yf.download(
                symbol,
                period=period,
                interval="1d",
                auto_adjust=True,
                progress=False,
                threads=False,
            )

            if df is None or df.empty:
                return pd.Series(dtype=float)

            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)

            if "Close" not in df.columns:
                return pd.Series(dtype=float)

            s = pd.to_numeric(
                df["Close"],
                errors="coerce"
            ).dropna()

            s.index = pd.to_datetime(s.index)
            return s

        spy = _close_series("SPY")
        vix = _close_series("^VIX")

        if spy.empty:
            return pd.DataFrame()

        context = pd.DataFrame(
            {"spy_close": spy}
        ).sort_index()

        context["spy_sma200"] = (
            context["spy_close"]
            .rolling(200, min_periods=200)
            .mean()
        )

        context["spy_sma50"] = (
            context["spy_close"]
            .rolling(50, min_periods=50)
            .mean()
        )

        if not vix.empty:
            context["vix"] = (
                vix.reindex(context.index)
                .ffill()
            )
        else:
            context["vix"] = np.nan

        context = context.dropna(
            subset=["spy_sma200"]
        ).copy()

        context["trend_regime"] = np.where(
            context["spy_close"] > context["spy_sma200"],
            "SPY ABOVE 200DMA",
            "SPY BELOW 200DMA",
        )

        context["vix_regime"] = np.where(
            context["vix"] >= 20,
            "VIX >= 20",
            "VIX < 20",
        )

        context["combined_regime"] = (
            context["trend_regime"]
            + " | "
            + context["vix_regime"]
        )

        context = context.reset_index()

        # yfinance may name the DatetimeIndex "Date" instead of "index".
        # Rename the first column robustly so merge_asof always receives
        # the expected market_date column.
        first_col = context.columns[0]
        context = context.rename(
            columns={first_col: "market_date"}
        )

        context["market_date"] = pd.to_datetime(
            context["market_date"]
        )

        return context

    def _regime_candidate_b_filter(frame):
        if frame is None or frame.empty:
            return pd.DataFrame()

        score = pd.to_numeric(
            frame["score"],
            errors="coerce"
        )

        rr = pd.to_numeric(
            frame["rr"],
            errors="coerce"
        )

        return frame[
            (score > 7)
            & (rr >= 3)
        ].copy()

    def _attach_regime_context(trades, context):
        if (
            trades is None
            or trades.empty
            or context is None
            or context.empty
        ):
            return pd.DataFrame()

        left = trades.copy()
        left["signal_date"] = pd.to_datetime(
            left["signal_date"],
            errors="coerce"
        )
        left = left.dropna(
            subset=["signal_date"]
        ).sort_values("signal_date")

        right = context.copy()
        right["market_date"] = pd.to_datetime(
            right["market_date"],
            errors="coerce"
        )
        right = right.dropna(
            subset=["market_date"]
        ).sort_values("market_date")

        enriched = pd.merge_asof(
            left,
            right,
            left_on="signal_date",
            right_on="market_date",
            direction="backward",
            tolerance=pd.Timedelta("7D"),
        )

        enriched["era"] = np.where(
            enriched["signal_date"] < REGIME_CUTOFF,
            "OLDER HOLDOUT (<2021)",
            "SEEN ERA (2021+)",
        )

        return enriched.dropna(
            subset=["trend_regime"]
        )

    def _regime_group_table(frame, group_cols):
        if frame is None or frame.empty:
            return pd.DataFrame()

        if isinstance(group_cols, str):
            group_cols = [group_cols]

        rows = []

        for keys, group in frame.groupby(
            group_cols,
            dropna=False
        ):
            if not isinstance(keys, tuple):
                keys = (keys,)

            stats = calculate_statistics(group)

            row = {
                col: key
                for col, key in zip(group_cols, keys)
            }

            row.update({
                "trades": stats["trades"],
                "wins": stats["wins"],
                "losses": stats["losses"],
                "win_rate": stats["win_rate"],
                "profit_factor": stats["profit_factor"],
                "expectancy_r": stats["expectancy_r"],
                "total_r": stats["total_r"],
                "avg_rr": stats["avg_rr"],
                "max_drawdown_r": stats["max_drawdown_r"],
                "unique_tickers": (
                    int(group["ticker"].nunique())
                    if "ticker" in group.columns
                    else 0
                ),
                "sample_note": (
                    "OK"
                    if stats["trades"] >= 30
                    else "SMALL"
                ),
            })

            rows.append(row)

        if not rows:
            return pd.DataFrame()

        return _round_research_table(
            pd.DataFrame(rows)
        )

    st.info(
        "Fixed diagnostic definitions: "
        "SPY above/below its 200-day moving average, and VIX below/above 20. "
        "These thresholds are not chosen from Candidate B results."
    )

    if st.button(
        "🌦️ RUN MARKET REGIME DIAGNOSTIC",
        type="primary",
        use_container_width=True,
        key="run_regime_diagnostic"
    ):
        regime_progress = st.progress(
            0,
            text="Preparing regime diagnostic..."
        )

        def update_regime_progress(current, total, ticker):
            regime_progress.progress(
                current / total,
                text=f"Regime test {ticker} • {current}/{total}"
            )

        with st.spinner(
            "Running frozen Candidate B and loading SPY/VIX context..."
        ):
            regime_all = backtest_universe(
                tickers=OOS_TICKERS,
                period=REGIME_PERIOD,
                config={
                    "confirmation_window": REGIME_CONFIRMATION_WINDOW,
                    "sl_pct": REGIME_SL_PCT,
                },
                progress_callback=update_regime_progress,
                entry_mode="FIRST_GREEN",
                side_filter="BUY",
            )

            context = _download_regime_context(
                REGIME_PERIOD
            )

        regime_progress.empty()

        if regime_all.empty:
            st.warning(
                "No FIRST_GREEN BUY trades were found."
            )
        elif context.empty:
            st.warning(
                "SPY/VIX market context could not be loaded."
            )
        else:
            candidate_b = _regime_candidate_b_filter(
                regime_all
            )

            enriched = _attach_regime_context(
                candidate_b,
                context
            )

            st.session_state.regime_candidate_b = (
                enriched.copy()
            )

            st.session_state.regime_meta = {
                "period": REGIME_PERIOD,
                "cutoff": str(REGIME_CUTOFF.date()),
                "symbols": list(OOS_TICKERS),
                "rule": (
                    "FIRST_GREEN + Score >7 + RR >=3"
                ),
            }

    regime_b = st.session_state.regime_candidate_b

    if regime_b is not None and not regime_b.empty:

        st.success(
            "Regime diagnostic loaded • "
            f"{len(regime_b)} frozen Candidate B trades"
        )

        old_regime = regime_b[
            pd.to_datetime(
                regime_b["signal_date"]
            ) < REGIME_CUTOFF
        ].copy()

        seen_regime = regime_b[
            pd.to_datetime(
                regime_b["signal_date"]
            ) >= REGIME_CUTOFF
        ].copy()

        st.subheader(
            "📈 Candidate B by SPY 200DMA Regime"
        )

        st.dataframe(
            _regime_group_table(
                regime_b,
                ["era", "trend_regime"]
            ),
            use_container_width=True,
            hide_index=True
        )

        st.subheader(
            "🌡️ Candidate B by VIX Regime"
        )

        st.dataframe(
            _regime_group_table(
                regime_b,
                ["era", "vix_regime"]
            ),
            use_container_width=True,
            hide_index=True
        )

        st.subheader(
            "🧩 Combined Regime — Older Holdout Only"
        )

        if old_regime.empty:
            st.info(
                "No older-holdout Candidate B trades available."
            )
        else:
            st.dataframe(
                _regime_group_table(
                    old_regime,
                    "combined_regime"
                ),
                use_container_width=True,
                hide_index=True
            )

        st.subheader(
            "🔎 Regime Mix Comparison"
        )

        mix_rows = []

        for label, frame in [
            ("OLDER HOLDOUT (<2021)", old_regime),
            ("SEEN ERA (2021+)", seen_regime),
        ]:
            total = len(frame)

            if total == 0:
                continue

            above = int(
                (frame["trend_regime"] == "SPY ABOVE 200DMA").sum()
            )

            high_vix = int(
                (frame["vix_regime"] == "VIX >= 20").sum()
            )

            mix_rows.append({
                "era": label,
                "trades": total,
                "pct_spy_above_200dma": round(
                    above / total * 100.0,
                    2
                ),
                "pct_vix_ge_20": round(
                    high_vix / total * 100.0,
                    2
                ),
            })

        st.dataframe(
            pd.DataFrame(mix_rows),
            use_container_width=True,
            hide_index=True
        )

        st.warning(
            "Interpret this diagnostically only. "
            "Do not turn the best-looking regime into a new trading filter yet. "
            "If a simple pattern appears, the next step is to define Candidate C "
            "once, freeze it, and validate it from scratch."
        )

        with st.expander(
            "📋 View regime-enriched Candidate B trades"
        ):
            regime_cols = [
                "ticker",
                "signal_date",
                "entry_date",
                "score",
                "rr",
                "result",
                "r_multiple",
                "spy_close",
                "spy_sma200",
                "vix",
                "trend_regime",
                "vix_regime",
                "combined_regime",
                "era",
            ]

            regime_cols = [
                col for col in regime_cols
                if col in regime_b.columns
            ]

            st.dataframe(
                regime_b[regime_cols],
                use_container_width=True,
                hide_index=True
            )

        if st.button(
            "🗑️ Clear regime diagnostic",
            use_container_width=True,
            key="clear_regime_diagnostic"
        ):
            st.session_state.regime_candidate_b = pd.DataFrame()
            st.session_state.regime_meta = {}
            st.rerun()



    # ====================================================
    # FORWARD PAPER TRADING - FROZEN CANDIDATE C
    # ====================================================

    st.divider()
    st.header("🟢 WINNER PAPER TRADING")

    st.caption(
        "Forward paper ledger only — no broker orders and no real money. "
        "The rules are frozen and the ledger is rebuilt from market data each run, "
        "so a Streamlit reboot does not erase the experiment."
    )

    PAPER_FREEZE_DATE = pd.Timestamp("2026-10-01")
    PAPER_CONFIRMATION_WINDOW = 3
    PAPER_SL_PCT = 4.0
    PAPER_MAX_HOLD_BARS = 10

    PAPER_TICKERS = list(
        dict.fromkeys(
            RESEARCH_TICKERS + OOS_TICKERS
        )
    )

    PAPER_CONFIG = {
        "confirmation_window": PAPER_CONFIRMATION_WINDOW,
        "sl_pct": PAPER_SL_PCT,
        "max_hold_bars": PAPER_MAX_HOLD_BARS,
    }

    if "paper_forward_trades" not in st.session_state:
        st.session_state.paper_forward_trades = pd.DataFrame()

    if "paper_forward_meta" not in st.session_state:
        st.session_state.paper_forward_meta = {}

    @st.cache_data(ttl=300)
    def _paper_download_daily(ticker, period="1y"):
        try:
            df = yf.download(
                ticker,
                period=period,
                interval="1d",
                auto_adjust=True,
                progress=False,
                threads=False,
            )

            if df is None or df.empty:
                return None

            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)

            required = [
                "Open",
                "High",
                "Low",
                "Close",
                "Volume",
            ]

            if not all(
                col in df.columns
                for col in required
            ):
                return None

            df = df[required].copy().dropna()

            if len(df) < 220:
                return None

            df.index = pd.to_datetime(df.index)

            return df

        except Exception:
            return None

    @st.cache_data(ttl=300, show_spinner=False)
    def _paper_download_chunk(tickers_tuple, period="1y"):
        """Download a chunk once and split it into per-ticker OHLCV frames."""
        tickers = list(tickers_tuple)

        if not tickers:
            return {}

        try:
            data = yf.download(
                tickers=tickers,
                period=period,
                interval="1d",
                auto_adjust=True,
                progress=False,
                threads=True,
                group_by="ticker",
            )
        except Exception:
            return {}

        if data is None or data.empty:
            return {}

        required = [
            "Open",
            "High",
            "Low",
            "Close",
            "Volume",
        ]

        result = {}

        for ticker in tickers:
            try:
                if isinstance(data.columns, pd.MultiIndex):
                    level0 = set(
                        str(x)
                        for x in data.columns.get_level_values(0)
                    )
                    level1 = set(
                        str(x)
                        for x in data.columns.get_level_values(1)
                    )

                    if ticker in level0:
                        frame = data[ticker].copy()
                    elif ticker in level1:
                        frame = data.xs(
                            ticker,
                            axis=1,
                            level=1
                        ).copy()
                    else:
                        continue
                else:
                    # Flat columns occur when yfinance effectively returns
                    # a single ticker from the requested chunk.
                    if len(tickers) != 1:
                        continue
                    frame = data.copy()

                if not all(
                    col in frame.columns
                    for col in required
                ):
                    continue

                frame = (
                    frame[required]
                    .copy()
                    .dropna()
                )

                if len(frame) < 220:
                    continue

                frame.index = pd.to_datetime(
                    frame.index
                )

                result[ticker] = frame

            except Exception:
                continue

        return result


    @st.cache_data(ttl=300)
    def _paper_spy_context(period="2y"):
        try:
            spy = yf.download(
                "SPY",
                period=period,
                interval="1d",
                auto_adjust=True,
                progress=False,
                threads=False,
            )

            if spy is None or spy.empty:
                return pd.DataFrame()

            if isinstance(spy.columns, pd.MultiIndex):
                spy.columns = spy.columns.get_level_values(0)

            close = pd.to_numeric(
                spy["Close"],
                errors="coerce"
            ).dropna()

            context = pd.DataFrame(
                {"spy_close": close}
            )

            context["spy_sma200"] = (
                context["spy_close"]
                .rolling(200, min_periods=200)
                .mean()
            )

            context = context.dropna().copy()
            context.index = pd.to_datetime(
                context.index
            )

            context["market_ok"] = (
                context["spy_close"]
                > context["spy_sma200"]
            )

            return context

        except Exception:
            return pd.DataFrame()

    def _paper_market_ok_on(signal_date, spy_context):
        if spy_context is None or spy_context.empty:
            return False, np.nan, np.nan

        signal_date = pd.Timestamp(signal_date)

        eligible = spy_context[
            spy_context.index <= signal_date
        ]

        if eligible.empty:
            return False, np.nan, np.nan

        row = eligible.iloc[-1]

        return (
            bool(row["market_ok"]),
            float(row["spy_close"]),
            float(row["spy_sma200"]),
        )

    def _paper_first_green(data, confirm_pos):
        if confirm_pos <= 0 or confirm_pos >= len(data):
            return False

        current = data.iloc[confirm_pos]
        previous = data.iloc[confirm_pos - 1]

        return (
            float(current["Close"]) > float(current["Open"])
            and
            float(current["Close"]) > float(previous["Close"])
        )

    def _paper_find_confirmation(data, signal_pos):
        last_pos = min(
            signal_pos + PAPER_CONFIRMATION_WINDOW,
            len(data) - 1,
        )

        for confirm_pos in range(
            signal_pos + 1,
            last_pos + 1
        ):
            if _paper_first_green(
                data,
                confirm_pos
            ):
                return confirm_pos

        return None

    def _paper_trade_result(
        data,
        entry_pos,
        entry,
        stop,
        target,
        risk,
    ):
        """
        Forward-compatible evaluator:
        - stop wins ties on same daily bar (conservative)
        - target/stop can close a trade immediately
        - TIME exit occurs only after 10 available bars
        - otherwise the trade remains OPEN
        """
        future = data.iloc[
            entry_pos:
            entry_pos + PAPER_MAX_HOLD_BARS
        ]

        if future.empty:
            return None

        bars_seen = 0

        for trade_date, row in future.iterrows():
            bars_seen += 1

            high = float(row["High"])
            low = float(row["Low"])

            hit_stop = low <= stop
            hit_target = high >= target

            if hit_stop and hit_target:
                return {
                    "status": "CLOSED",
                    "result": "LOSS",
                    "exit_reason": "STOP_SAME_BAR",
                    "exit_date": trade_date,
                    "exit_price": stop,
                    "r_multiple": -1.0,
                    "bars_held": bars_seen,
                }

            if hit_stop:
                return {
                    "status": "CLOSED",
                    "result": "LOSS",
                    "exit_reason": "STOP",
                    "exit_date": trade_date,
                    "exit_price": stop,
                    "r_multiple": -1.0,
                    "bars_held": bars_seen,
                }

            if hit_target:
                r_multiple = (
                    (target - entry) / risk
                )

                return {
                    "status": "CLOSED",
                    "result": "WIN",
                    "exit_reason": "TARGET",
                    "exit_date": trade_date,
                    "exit_price": target,
                    "r_multiple": float(r_multiple),
                    "bars_held": bars_seen,
                }

        # Ten bars exist and neither target nor stop was touched.
        if len(future) >= PAPER_MAX_HOLD_BARS:
            last = future.iloc[
                PAPER_MAX_HOLD_BARS - 1
            ]

            exit_date = future.index[
                PAPER_MAX_HOLD_BARS - 1
            ]

            exit_price = float(
                last["Close"]
            )

            r_multiple = (
                (exit_price - entry) / risk
            )

            return {
                "status": "CLOSED",
                "result": (
                    "WIN"
                    if r_multiple > 0
                    else "LOSS"
                ),
                "exit_reason": "TIME",
                "exit_date": exit_date,
                "exit_price": exit_price,
                "r_multiple": float(r_multiple),
                "bars_held": PAPER_MAX_HOLD_BARS,
            }

        # Not enough future bars yet -> genuinely open forward trade.
        last = future.iloc[-1]
        mark = float(last["Close"])

        unrealized_r = (
            (mark - entry) / risk
        )

        return {
            "status": "OPEN",
            "result": "",
            "exit_reason": "",
            "exit_date": pd.NaT,
            "exit_price": np.nan,
            "r_multiple": np.nan,
            "bars_held": len(future),
            "mark_price": mark,
            "unrealized_r": float(unrealized_r),
        }

    def _paper_scan_ticker(
        ticker,
        spy_context,
        freeze_date=None,
        raw_data=None,
        allow_individual_download=True,
    ):
        if freeze_date is None:
            freeze_date = PAPER_FREEZE_DATE

        freeze_date = pd.Timestamp(
            freeze_date
        )

        raw = raw_data

        if (
            raw is None
            and allow_individual_download
        ):
            raw = _paper_download_daily(
                ticker,
                period="1y"
            )

        if raw is None or raw.empty:
            return []

        data = add_indicators(
            raw,
            PAPER_CONFIG
        )

        if data is None or data.empty:
            return []

        trades = []
        pos = 0

        while pos < len(data) - 1:
            signal_date = data.index[pos]

            # The forward experiment begins only after the rule was frozen.
            if signal_date < freeze_date:
                pos += 1
                continue

            row = data.iloc[pos]

            signal = build_signal(
                row,
                ticker,
                signal_date,
                PAPER_CONFIG
            )

            if (
                signal is None
                or signal.get("side") != "BUY"
                or float(signal.get("score", 0)) <= 7
            ):
                pos += 1
                continue

            market_ok, spy_close, spy_sma200 = (
                _paper_market_ok_on(
                    signal_date,
                    spy_context
                )
            )

            if not market_ok:
                pos += 1
                continue

            confirm_pos = _paper_find_confirmation(
                data,
                pos
            )

            if confirm_pos is None:
                pos += 1
                continue

            entry_pos = confirm_pos + 1

            # Confirmation exists but next session has not happened yet.
            if entry_pos >= len(data):
                trades.append({
                    "ticker": ticker,
                    "status": "PENDING",
                    "signal_date": signal_date,
                    "confirmation_date": data.index[confirm_pos],
                    "entry_date": pd.NaT,
                    "entry": np.nan,
                    "target": float(signal["target"]),
                    "stop": np.nan,
                    "rr": np.nan,
                    "score": float(signal["score"]),
                    "spy_close": spy_close,
                    "spy_sma200": spy_sma200,
                    "result": "",
                    "r_multiple": np.nan,
                    "unrealized_r": np.nan,
                    "exit_reason": "",
                    "exit_date": pd.NaT,
                    "bars_held": 0,
                })
                pos += 1
                continue

            entry_date = data.index[entry_pos]
            entry = float(
                data.iloc[entry_pos]["Open"]
            )

            target = float(
                signal["target"]
            )

            stop = entry * (
                1.0 - PAPER_SL_PCT / 100.0
            )

            risk = entry - stop
            reward = target - entry

            if risk <= 0 or reward <= 0:
                pos += 1
                continue

            actual_rr = reward / risk

            # Candidate C keeps Candidate B's frozen RR rule.
            if actual_rr < 3:
                pos += 1
                continue

            outcome = _paper_trade_result(
                data=data,
                entry_pos=entry_pos,
                entry=entry,
                stop=stop,
                target=target,
                risk=risk,
            )

            if outcome is None:
                pos += 1
                continue

            trade = {
                "ticker": ticker,
                "status": outcome["status"],
                "signal_date": signal_date,
                "confirmation_date": data.index[confirm_pos],
                "entry_date": entry_date,
                "entry": entry,
                "target": target,
                "stop": stop,
                "rr": actual_rr,
                "score": float(signal["score"]),
                "spy_close": spy_close,
                "spy_sma200": spy_sma200,
                "result": outcome.get("result", ""),
                "r_multiple": outcome.get(
                    "r_multiple",
                    np.nan
                ),
                "unrealized_r": outcome.get(
                    "unrealized_r",
                    np.nan
                ),
                "exit_reason": outcome.get(
                    "exit_reason",
                    ""
                ),
                "exit_date": outcome.get(
                    "exit_date",
                    pd.NaT
                ),
                "bars_held": outcome.get(
                    "bars_held",
                    0
                ),
            }

            trades.append(trade)

            # Prevent overlapping paper trades in the same ticker.
            if (
                outcome["status"] == "CLOSED"
                and pd.notna(
                    outcome.get("exit_date")
                )
            ):
                try:
                    exit_pos = data.index.get_loc(
                        outcome["exit_date"]
                    )
                    pos = max(
                        pos + 1,
                        exit_pos + 1
                    )
                    continue
                except Exception:
                    pass

            # For an open trade, stop searching later signals
            # in that ticker until it is resolved.
            if outcome["status"] == "OPEN":
                break

            pos += 1

        return trades

    spy_context = _paper_spy_context(
        period="2y"
    )

    current_market_ok = False
    current_spy = np.nan
    current_sma200 = np.nan

    if (
        spy_context is not None
        and not spy_context.empty
    ):
        latest_spy = spy_context.iloc[-1]
        current_market_ok = bool(
            latest_spy["market_ok"]
        )
        current_spy = float(
            latest_spy["spy_close"]
        )
        current_sma200 = float(
            latest_spy["spy_sma200"]
        )

    pc1, pc2, pc3 = st.columns(3)

    pc1.metric(
        "Market Gate",
        (
            "🟢 MARKET OK"
            if current_market_ok
            else "🔴 MARKET BLOCKED"
        )
    )

    pc2.metric(
        "SPY",
        (
            f"{current_spy:.2f}"
            if np.isfinite(current_spy)
            else "N/A"
        )
    )

    pc3.metric(
        "SPY 200DMA",
        (
            f"{current_sma200:.2f}"
            if np.isfinite(current_sma200)
            else "N/A"
        )
    )

    st.markdown(
        "**Frozen Candidate C:** BUY → FIRST_GREEN → Score >7 → "
        "RR ≥3 → SPY above 200DMA"
    )

    st.info(
        f"Forward freeze date: {PAPER_FREEZE_DATE.date()} • "
        f"Paper universe: {len(PAPER_TICKERS)} liquid symbols • "
        "Maximum hold: 10 daily bars"
    )

    if st.button(
        "🟢 RUN VALIDATION 60",
        type="primary",
        use_container_width=True,
        key="run_forward_paper_scan"
    ):
        paper_progress = st.progress(
            0,
            text="Preparing forward paper scan..."
        )

        all_paper = []

        for i, ticker in enumerate(
            PAPER_TICKERS,
            start=1
        ):
            found = _paper_scan_ticker(
                ticker,
                spy_context
            )

            if found:
                all_paper.extend(found)

            paper_progress.progress(
                i / len(PAPER_TICKERS),
                text=(
                    f"Paper {ticker} • "
                    f"{i}/{len(PAPER_TICKERS)}"
                )
            )

        paper_progress.empty()

        if all_paper:
            paper_df = pd.DataFrame(
                all_paper
            )

            for col in [
                "signal_date",
                "confirmation_date",
                "entry_date",
                "exit_date",
            ]:
                if col in paper_df.columns:
                    paper_df[col] = pd.to_datetime(
                        paper_df[col],
                        errors="coerce"
                    )

            paper_df = (
                paper_df
                .sort_values(
                    ["signal_date", "ticker"]
                )
                .reset_index(drop=True)
            )

            st.session_state.paper_forward_trades = (
                paper_df
            )
        else:
            st.session_state.paper_forward_trades = (
                pd.DataFrame()
            )

        st.session_state.paper_forward_meta = {
            "last_scan": now_il_str(
                "%d/%m/%Y %H:%M:%S"
            ),
            "freeze_date": str(
                PAPER_FREEZE_DATE.date()
            ),
            "symbols": len(
                PAPER_TICKERS
            ),
        }

    paper_trades = (
        st.session_state.paper_forward_trades
    )

    paper_meta = (
        st.session_state.paper_forward_meta
    )

    if paper_meta.get("last_scan"):
        st.caption(
            "Last paper reconstruction: "
            + paper_meta["last_scan"]
        )

    if (
        paper_trades is None
        or paper_trades.empty
    ):
        st.caption(
            "No frozen Candidate C paper trades have been found "
            "since the forward freeze date yet."
        )
    else:
        open_trades = paper_trades[
            paper_trades["status"] == "OPEN"
        ].copy()

        pending_trades = paper_trades[
            paper_trades["status"] == "PENDING"
        ].copy()

        closed_trades = paper_trades[
            paper_trades["status"] == "CLOSED"
        ].copy()

        realized_stats = (
            calculate_statistics(
                closed_trades
            )
            if not closed_trades.empty
            else calculate_statistics(
                pd.DataFrame()
            )
        )

        pm1, pm2, pm3, pm4 = st.columns(4)

        pm1.metric(
            "Paper Trades",
            len(paper_trades)
        )

        pm2.metric(
            "Open",
            len(open_trades)
        )

        pm3.metric(
            "Pending",
            len(pending_trades)
        )

        pm4.metric(
            "Closed",
            len(closed_trades)
        )

        pm5, pm6, pm7, pm8 = st.columns(4)

        pm5.metric(
            "Closed Win Rate",
            (
                f"{realized_stats['win_rate']:.2f}%"
                if realized_stats["trades"] > 0
                else "N/A"
            )
        )

        pf = realized_stats[
            "profit_factor"
        ]

        pm6.metric(
            "Closed PF",
            (
                "∞"
                if np.isinf(pf)
                else (
                    f"{pf:.3f}"
                    if realized_stats["trades"] > 0
                    else "N/A"
                )
            )
        )

        pm7.metric(
            "Closed Total R",
            (
                f"{realized_stats['total_r']:.3f}"
                if realized_stats["trades"] > 0
                else "0"
            )
        )

        pm8.metric(
            "Closed Expectancy",
            (
                f"{realized_stats['expectancy_r']:.3f} R"
                if realized_stats["trades"] > 0
                else "N/A"
            )
        )

        if not open_trades.empty:
            st.subheader(
                "🟢 Open Paper Trades"
            )

            open_cols = [
                "ticker",
                "signal_date",
                "confirmation_date",
                "entry_date",
                "entry",
                "target",
                "stop",
                "score",
                "rr",
                "bars_held",
                "unrealized_r",
            ]

            st.dataframe(
                _round_research_table(
                    open_trades[
                        [
                            c for c in open_cols
                            if c in open_trades.columns
                        ]
                    ]
                ),
                use_container_width=True,
                hide_index=True
            )

        if not pending_trades.empty:
            st.subheader(
                "🟡 Pending — Next Session Open"
            )

            pending_cols = [
                "ticker",
                "signal_date",
                "confirmation_date",
                "score",
                "target",
                "spy_close",
                "spy_sma200",
            ]

            st.dataframe(
                _round_research_table(
                    pending_trades[
                        [
                            c for c in pending_cols
                            if c in pending_trades.columns
                        ]
                    ]
                ),
                use_container_width=True,
                hide_index=True
            )

        if not closed_trades.empty:
            st.subheader(
                "📘 Closed Forward Paper Trades"
            )

            closed_cols = [
                "ticker",
                "signal_date",
                "entry_date",
                "entry",
                "target",
                "stop",
                "score",
                "rr",
                "result",
                "r_multiple",
                "exit_reason",
                "exit_date",
                "bars_held",
            ]

            st.dataframe(
                _round_research_table(
                    closed_trades[
                        [
                            c for c in closed_cols
                            if c in closed_trades.columns
                        ]
                    ]
                ),
                use_container_width=True,
                hide_index=True
            )

        export_df = paper_trades.copy()

        st.download_button(
            "⬇️ Download paper ledger CSV",
            data=export_df.to_csv(
                index=False
            ).encode("utf-8"),
            file_name="winner_v3_paper_ledger.csv",
            mime="text/csv",
            use_container_width=True,
            key="download_paper_ledger"
        )

    st.caption(
        "This is a forward validation ledger, not a trading recommendation. "
        "No live broker orders are sent."
    )

    # ====================================================
    # FORWARD 500 - SAME FROZEN CANDIDATE C RULES
    # ====================================================

    st.divider()
    st.header("🔎 CANDIDATE C — FORWARD 500")

    st.caption(
        "Second forward experiment. The original 60-name validation remains "
        "untouched. This scan uses the same Candidate C rules on a separate "
        "frozen 500-name large-cap universe."
    )

    PAPER_500_FREEZE_DATE = pd.Timestamp("2026-10-02")
    PAPER_500_SOURCE_URL = (
        "https://raw.githubusercontent.com/"
        "datasets/s-and-p-500-companies/"
        "05a928d03abe805698f08446c355c3718c2d55dd/"
        "data/constituents.csv"
    )

    # The S&P 500 dataset has 503 listed securities because a few companies
    # have two share classes. Keep the more liquid representative class for
    # Alphabet, Fox and News Corp so the experiment is exactly 500 symbols.
    PAPER_500_SECONDARY_CLASSES = {
        "GOOG",
        "FOX",
        "NWS",
    }

    @st.cache_data(ttl=86400, show_spinner=False)
    def _paper_get_frozen_500_universe():
        try:
            universe_df = pd.read_csv(
                PAPER_500_SOURCE_URL
            )

            if "Symbol" not in universe_df.columns:
                return []

            symbols = []

            for raw_symbol in universe_df["Symbol"]:
                symbol = (
                    str(raw_symbol)
                    .strip()
                    .upper()
                    .replace(".", "-")
                )

                if (
                    not symbol
                    or symbol in PAPER_500_SECONDARY_CLASSES
                ):
                    continue

                symbols.append(symbol)

            symbols = list(
                dict.fromkeys(symbols)
            )

            # The pinned snapshot should resolve to exactly 500 symbols.
            if len(symbols) != 500:
                return []

            return symbols

        except Exception:
            return []

    if "paper_500_trades" not in st.session_state:
        st.session_state.paper_500_trades = pd.DataFrame()

    if "paper_500_meta" not in st.session_state:
        st.session_state.paper_500_meta = {}

    st.markdown(
        "**Same frozen engine:** BUY → FIRST_GREEN → Score >7 → "
        "RR ≥3 → SPY above 200DMA"
    )

    st.info(
        f"500 experiment freeze date: {PAPER_500_FREEZE_DATE.date()} • "
        "Universe: 500 frozen S&P 500 large-cap symbols • "
        "The 60-name validation stays separate"
    )

    if st.button(
        "🔎 RUN FORWARD 500 SCAN",
        type="primary",
        use_container_width=True,
        key="run_forward_500_scan"
    ):
        paper_500_tickers = (
            _paper_get_frozen_500_universe()
        )

        if len(paper_500_tickers) != 500:
            st.error(
                "Could not load the frozen 500-symbol universe. "
                "Please retry in a moment."
            )
        else:
            paper_500_progress = st.progress(
                0,
                text="Preparing 500-name forward scan..."
            )

            all_paper_500 = []
            valid_data_count = 0
            chunk_size = 50

            for chunk_start in range(
                0,
                len(paper_500_tickers),
                chunk_size
            ):
                chunk = paper_500_tickers[
                    chunk_start:
                    chunk_start + chunk_size
                ]

                chunk_data = _paper_download_chunk(
                    tuple(chunk),
                    period="1y"
                )

                for offset, ticker in enumerate(
                    chunk,
                    start=1
                ):
                    raw_frame = chunk_data.get(
                        ticker
                    )

                    if (
                        raw_frame is not None
                        and not raw_frame.empty
                    ):
                        valid_data_count += 1

                    found = _paper_scan_ticker(
                        ticker=ticker,
                        spy_context=spy_context,
                        freeze_date=PAPER_500_FREEZE_DATE,
                        raw_data=raw_frame,
                        allow_individual_download=False,
                    )

                    if found:
                        all_paper_500.extend(
                            found
                        )

                    processed = (
                        chunk_start + offset
                    )

                    paper_500_progress.progress(
                        processed / len(
                            paper_500_tickers
                        ),
                        text=(
                            f"Candidate C 500 • {ticker} • "
                            f"{processed}/500"
                        )
                    )

            paper_500_progress.empty()

            if all_paper_500:
                paper_500_df = pd.DataFrame(
                    all_paper_500
                )

                for col in [
                    "signal_date",
                    "confirmation_date",
                    "entry_date",
                    "exit_date",
                ]:
                    if col in paper_500_df.columns:
                        paper_500_df[col] = pd.to_datetime(
                            paper_500_df[col],
                            errors="coerce"
                        )

                paper_500_df = (
                    paper_500_df
                    .sort_values(
                        ["signal_date", "ticker"]
                    )
                    .reset_index(drop=True)
                )

                st.session_state.paper_500_trades = (
                    paper_500_df
                )
            else:
                st.session_state.paper_500_trades = (
                    pd.DataFrame()
                )

            st.session_state.paper_500_meta = {
                "last_scan": now_il_str(
                    "%d/%m/%Y %H:%M:%S"
                ),
                "freeze_date": str(
                    PAPER_500_FREEZE_DATE.date()
                ),
                "symbols": 500,
                "valid_data": valid_data_count,
            }

    paper_500_trades = (
        st.session_state.paper_500_trades
    )

    paper_500_meta = (
        st.session_state.paper_500_meta
    )

    if paper_500_meta.get("last_scan"):
        st.caption(
            "Last 500 reconstruction: "
            + paper_500_meta["last_scan"]
            + " • Data loaded: "
            + str(
                paper_500_meta.get(
                    "valid_data",
                    0
                )
            )
            + "/500"
        )

    if (
        paper_500_trades is None
        or paper_500_trades.empty
    ):
        st.caption(
            "No Candidate C trades have been found in the frozen "
            "500-name forward experiment yet."
        )
    else:
        paper_500_open = paper_500_trades[
            paper_500_trades["status"] == "OPEN"
        ].copy()

        paper_500_pending = paper_500_trades[
            paper_500_trades["status"] == "PENDING"
        ].copy()

        paper_500_closed = paper_500_trades[
            paper_500_trades["status"] == "CLOSED"
        ].copy()

        paper_500_stats = (
            calculate_statistics(
                paper_500_closed
            )
            if not paper_500_closed.empty
            else calculate_statistics(
                pd.DataFrame()
            )
        )

        p5a, p5b, p5c, p5d = st.columns(4)

        p5a.metric(
            "500 Trades",
            len(paper_500_trades)
        )

        p5b.metric(
            "Open",
            len(paper_500_open)
        )

        p5c.metric(
            "Pending",
            len(paper_500_pending)
        )

        p5d.metric(
            "Closed",
            len(paper_500_closed)
        )

        p5e, p5f, p5g, p5h = st.columns(4)

        p5e.metric(
            "Closed Win Rate",
            (
                f"{paper_500_stats['win_rate']:.2f}%"
                if paper_500_stats["trades"] > 0
                else "N/A"
            )
        )

        paper_500_pf = paper_500_stats[
            "profit_factor"
        ]

        p5f.metric(
            "Closed PF",
            (
                "∞"
                if np.isinf(paper_500_pf)
                else (
                    f"{paper_500_pf:.3f}"
                    if paper_500_stats["trades"] > 0
                    else "N/A"
                )
            )
        )

        p5g.metric(
            "Closed Total R",
            (
                f"{paper_500_stats['total_r']:.3f}"
                if paper_500_stats["trades"] > 0
                else "0"
            )
        )

        p5h.metric(
            "Closed Expectancy",
            (
                f"{paper_500_stats['expectancy_r']:.3f} R"
                if paper_500_stats["trades"] > 0
                else "N/A"
            )
        )

        if not paper_500_open.empty:
            st.subheader(
                "🟢 500 — Open Paper Trades"
            )

            open_500_cols = [
                "ticker",
                "signal_date",
                "confirmation_date",
                "entry_date",
                "entry",
                "target",
                "stop",
                "score",
                "rr",
                "bars_held",
                "unrealized_r",
            ]

            st.dataframe(
                _round_research_table(
                    paper_500_open[
                        [
                            c for c in open_500_cols
                            if c in paper_500_open.columns
                        ]
                    ]
                ),
                use_container_width=True,
                hide_index=True
            )

        if not paper_500_pending.empty:
            st.subheader(
                "🟡 500 — Pending Next Session"
            )

            pending_500_cols = [
                "ticker",
                "signal_date",
                "confirmation_date",
                "score",
                "target",
                "spy_close",
                "spy_sma200",
            ]

            st.dataframe(
                _round_research_table(
                    paper_500_pending[
                        [
                            c for c in pending_500_cols
                            if c in paper_500_pending.columns
                        ]
                    ]
                ),
                use_container_width=True,
                hide_index=True
            )

        if not paper_500_closed.empty:
            st.subheader(
                "📘 500 — Closed Forward Trades"
            )

            closed_500_cols = [
                "ticker",
                "signal_date",
                "entry_date",
                "entry",
                "target",
                "stop",
                "score",
                "rr",
                "result",
                "r_multiple",
                "exit_reason",
                "exit_date",
                "bars_held",
            ]

            st.dataframe(
                _round_research_table(
                    paper_500_closed[
                        [
                            c for c in closed_500_cols
                            if c in paper_500_closed.columns
                        ]
                    ]
                ),
                use_container_width=True,
                hide_index=True
            )

        st.download_button(
            "⬇️ Download 500 paper ledger CSV",
            data=paper_500_trades.to_csv(
                index=False
            ).encode("utf-8"),
            file_name="winner_v3_candidate_c_forward_500.csv",
            mime="text/csv",
            use_container_width=True,
            key="download_paper_500_ledger"
        )

    st.caption(
        "The 60-name and 500-name experiments are tracked separately so "
        "expanding the search universe does not contaminate the original validation."
    )


    with st.expander(
        "🧾 Optional: run old full BASE research (BUY + SELL)"
    ):

        st.caption(
            "This keeps the previous baseline available for comparison."
        )

        if st.button(
            "RUN OLD BASELINE",
            use_container_width=True,
            key="run_old_baseline"
        ):

            selected_tickers = RESEARCH_TICKERS[:research_size]

            baseline_progress = st.progress(
                0,
                text="Preparing baseline..."
            )

            def update_baseline_progress(current, total, ticker):
                baseline_progress.progress(
                    current / total,
                    text=f"Backtesting {ticker} • {current}/{total}"
                )

            with st.spinner(
                "Running original BASE research..."
            ):

                baseline_trades = backtest_universe(
                    tickers=selected_tickers,
                    period=research_period,
                    progress_callback=update_baseline_progress,
                    entry_mode="BASE",
                    side_filter=None
                )

            baseline_progress.empty()

            if baseline_trades.empty:

                st.warning(
                    "No historical trades matched the baseline rules."
                )

            else:

                baseline_report = create_research_report(
                    baseline_trades
                )

                overall = baseline_report["overall"]

                bm1, bm2, bm3, bm4 = st.columns(4)

                bm1.metric(
                    "Trades",
                    overall["trades"]
                )

                bm2.metric(
                    "Win Rate",
                    f"{overall['win_rate']:.2f}%"
                )

                pf = overall["profit_factor"]

                bm3.metric(
                    "Profit Factor",
                    "∞" if np.isinf(pf) else f"{pf:.3f}"
                )

                bm4.metric(
                    "Expectancy",
                    f"{overall['expectancy_r']:.3f} R"
                )

                if not baseline_report["by_side"].empty:

                    st.subheader("BUY vs SELL")

                    st.dataframe(
                        _round_research_table(
                            baseline_report["by_side"]
                        ),
                        use_container_width=True,
                        hide_index=True
                    )

except Exception as research_error:

    st.error(
        f"Research Lab error: {research_error}"
    )

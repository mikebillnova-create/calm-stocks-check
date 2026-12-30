"""Does a calm S&P 500 stock stay calm for the next year?

Ranks S&P 500 stocks by the volatility of the past 252 trading days, then looks at the
next 252 trading days. Stocks count only from the day they joined the index.
Known limit: only stocks that are in the index today are counted. The ones that left it are missing.

    pip install pandas scipy lxml requests
    python calm.py            # downloads the prices once, then reads prices.csv.gz
    python calm.py --test     # checks the maths on made-up prices, no download
"""
import io
import pathlib
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

WINDOW = 252
START = "2010-01-01"
CACHE = pathlib.Path(__file__).with_name("prices.csv.gz")
MEMBERS = pathlib.Path(__file__).with_name("members.csv")


def members():
    if not MEMBERS.exists():
        import requests
        page = requests.get("https://en.wikipedia.org/wiki/List_of_S%26P_500_companies",
                            headers={"User-Agent": "calm-stocks-check"}, timeout=30).text
        table = pd.read_html(io.StringIO(page))[0][["Symbol", "Date added"]]
        table["Symbol"] = table["Symbol"].str.replace(".", "-", regex=False)
        table.to_csv(MEMBERS, index=False)
    table = pd.read_csv(MEMBERS)
    return pd.to_datetime(table.set_index("Symbol")["Date added"], errors="coerce")


def one_stock(symbol):
    """Daily closes, corrected for splits and dividends. Asks again when Yahoo does not answer."""
    import requests
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
    span = {"period1": int(pd.Timestamp(START).timestamp()), "period2": int(time.time()), "interval": "1d"}
    for wait in (0, 2, 6, 15):
        time.sleep(wait)
        try:
            answer = requests.get(url, params=span, headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
            data = answer.json()["chart"]["result"][0]
            days = pd.to_datetime(data["timestamp"], unit="s").normalize()
            close = pd.Series(data["indicators"]["adjclose"][0]["adjclose"], index=days, name=symbol, dtype=float)
            return close[~close.index.duplicated(keep="last")]
        except (requests.RequestException, ValueError, KeyError, TypeError, IndexError):
            continue
    return None


def prices(symbols):
    if not CACHE.exists():
        with ThreadPoolExecutor(6) as pool:
            got = dict(zip(symbols, pool.map(one_stock, symbols)))
        missing = [s for s, close in got.items() if close is None]
        if len(missing) > 0.05 * len(symbols):
            sys.exit(f"no prices for {len(missing)} of {len(symbols)} stocks, stopping: {missing}")
        print(f"no prices for: {missing or 'none missing'}")
        pd.concat([c for c in got.values() if c is not None], axis=1).sort_index().round(4).to_csv(CACHE)
    return pd.read_csv(CACHE, index_col=0, parse_dates=True)


def drawdown(close):
    """Deepest fall from a high to a later low, per column."""
    return (close / close.cummax() - 1).min()


def one_date(close, added, t):
    """Volatility of the year up to row t and of the year after it, for the index members on that day."""
    day = close.index[t]
    past, ahead = close.iloc[t - WINDOW:t + 1], close.iloc[t:t + WINDOW + 1]
    ok = (added.reindex(close.columns) <= day) & past.notna().all() & ahead.notna().all()
    names = close.columns[ok]
    vol = lambda part: np.log(part[names]).diff().iloc[1:].std() * np.sqrt(252)
    out = pd.DataFrame({"past": vol(past), "ahead": vol(ahead), "drop": drawdown(ahead[names])})
    out["past_fifth"] = np.ceil(out["past"].rank(pct=True) * 5).astype(int)      # 1 = calmest
    out["ahead_fifth"] = np.ceil(out["ahead"].rank(pct=True) * 5).astype(int)
    return out


def summary(close, added, rows):
    result = []
    for t in rows:
        d = one_date(close, added, t)
        calm, wild = d[d.past_fifth == 1], d[d.past_fifth == 5]
        result.append({
            "date": close.index[t].date(), "stocks": len(d),
            "rank_corr": d["past"].corr(d["ahead"], method="spearman"),
            "calm_stays_calm": (calm.ahead_fifth == 1).mean(),
            "calm_becomes_wild": (calm.ahead_fifth >= 4).mean(),
            "wild_stays_wild": (wild.ahead_fifth == 5).mean(),
            "calm_median_drop": calm["drop"].median(), "wild_median_drop": wild["drop"].median(),
        })
    return pd.DataFrame(result).set_index("date")


def test():
    rng = np.random.default_rng(1)
    days = pd.bdate_range("2015-01-01", periods=1100)
    sigma = np.linspace(0.005, 0.04, 100)
    made = lambda s: pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(size=(1100, 100)) * s, axis=0)), index=days, columns=[f"S{i}" for i in range(100)])
    added = pd.Series(pd.Timestamp("2000-01-01"), index=[f"S{i}" for i in range(100)])
    assert summary(made(sigma), added, [500]).rank_corr.iloc[0] > 0.95            # own volatility: rank persists
    assert abs(summary(made(0.02), added, [500]).rank_corr.iloc[0]) < 0.3         # same volatility: nothing to persist
    late = added.copy(); late["S0"] = pd.Timestamp("2018-01-01")
    assert summary(made(sigma), late, [500]).stocks.iloc[0] == 99                 # not yet in the index: left out
    changed = made(sigma); a = one_date(changed, added, 500).past.copy(); changed.iloc[501:] *= 3
    assert np.allclose(a, one_date(changed, added, 500).past)                     # the past never sees the future
    assert abs(drawdown(pd.DataFrame({"x": [10, 20, 5, 30]})).iloc[0] + 0.75) < 1e-9
    print("ok")


if __name__ == "__main__":
    if "--test" in sys.argv:
        sys.exit(test())
    added = members()
    close = prices(added.index)
    print(f"{close.shape[1]} stocks, {close.index[0].date()} to {close.index[-1].date()}")
    month_ends = [close.index.get_loc(g.index[-1]) for _, g in close.groupby([close.index.year, close.index.month])]
    rows = [t for t in month_ends if t >= WINDOW and t + WINDOW < len(close)]
    table = summary(close, added, rows)
    table.round(3).to_csv(pathlib.Path(__file__).with_name("results.csv"))
    pd.set_option("display.width", 160)
    print(f"{len(table)} month-end start dates, overlapping years")
    print(table.describe().loc[["mean", "min", "max"]].round(3).to_string())
    years = table[[d.month == 12 for d in table.index]]
    print("\nDecember starts only (years do not overlap)")
    print(years.round(2).to_string())

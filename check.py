"""Does the formula lower risk? Run it with: python check.py

It repeats the split every month from 1965 to today, with only the previous two years, and
measures what happened next. The data is the daily return of 10 US industries, from the
Kenneth R. French Data Library.
"""

import io
import zipfile
from pathlib import Path

import httpx
import numpy as np
import pandas as pd

import charts
from portfolio import PAST, YEAR, minimum_volatility

SOURCE = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
NEXT = 21  # Trading days in a month.
COST = 0.001  # 0.10% of what is bought or sold.
PERIODS = [("1965", "1979"), ("1980", "1999"), ("2000", "2012"), ("2013", "2026")]
FORMULA, EQUAL = "Minimum volatility", "Equal parts"


def load(name):
    """Download a table once and return it as decimals: 1% is 0.01."""
    path = Path("data") / name
    if not path.exists():
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(httpx.get(SOURCE + name, timeout=60).raise_for_status().content)
    with zipfile.ZipFile(path) as file:
        lines = file.read(file.namelist()[0]).decode("latin-1").splitlines()
    # The file has several tables. The first one starts with a comma and ends at a line without a date.
    start = next(number for number, line in enumerate(lines) if line.startswith(","))
    end = next(number for number in range(start + 1, len(lines))
               if not lines[number][:8].strip().isdigit())
    table = pd.read_csv(io.StringIO("\n".join(lines[start:end])), index_col=0)
    table.index = pd.to_datetime(table.index.astype(str))
    return table.rename(columns=str.strip).loc["1963-07-01":] / 100


def replay(returns, choose):
    """Return the daily result of following `choose` every month, after costs."""
    values, results = returns.to_numpy(), []
    held = np.zeros(values.shape[1])
    for day in range(PAST + 1, len(values)):
        cost = 0
        if (day - PAST - 1) % NEXT == 0:
            # The past ends one day before trading, so no decision knows the future.
            target = choose(values[day - 1 - PAST:day - 1])
            cost, held = COST * np.abs(target - held).sum(), target
        growth = held @ (1 + values[day])
        results.append((1 - cost) * growth - 1)
        held = held * (1 + values[day]) / growth  # What rises weighs more until the next month.
    return pd.Series(results, returns.index[PAST + 1:])


def summary(result, riskless):
    wealth = (1 + result).cumprod()
    volatility = result.std() * YEAR ** 0.5
    return {"growth per year": wealth.iloc[-1] ** (YEAR / len(result)) - 1,
            "volatility": volatility,
            "return per unit of risk": (result - riskless[result.index]).mean() * YEAR / volatility,
            "worst fall": (wealth / wealth.cummax() - 1).min()}


def how_often(formula, equal):
    """Count the months and the full years in which the formula had less volatility."""
    months = np.arange(len(formula)) // NEXT
    full = months < len(formula) // NEXT
    less = formula[full].groupby(months[full]).std() < equal[full].groupby(months[full]).std()
    years = formula.groupby(formula.index.year).agg(["std", "size"])
    years = years["std"][years["size"] >= 200]
    better = years < equal.groupby(equal.index.year).std()[years.index]
    return {"months with less risk": less.sum(), "months": len(less),
            "years with less risk": better.sum(), "years": len(better)}


def by_period(formula, equal):
    """Compare the volatility of both portfolios in each period."""
    table = pd.DataFrame({f"{start}-{end}": {
        FORMULA: formula[start:end].std() * YEAR ** 0.5, EQUAL: equal[start:end].std() * YEAR ** 0.5}
        for start, end in PERIODS}).T
    return table.assign(reduction=1 - table[FORMULA] / table[EQUAL])


def draw(results, periods, returns, folder):
    formula, equal = results[FORMULA], results[EQUAL]
    charts.lines(*(result.rolling(YEAR).std() * YEAR ** 0.5 * 100 for result in (formula, equal)),
                 "Risk: volatility over the previous year", folder / "risk.png")
    charts.lines(*((1 + result).cumprod() for result in (formula, equal)),
                 "Growth: value of $1 invested in 1965", folder / "growth.png", log=True)
    charts.bars(periods["reduction"], folder / "by_period.png")
    # Energy and health, with the last two years of data, as an example with only two assets.
    pair = returns[["Enrgy", "Hlth"]].tail(PAST).set_axis(["energy", "health"], axis=1)
    charts.every_split(pair, minimum_volatility(pair), folder / "every_split.png")


def main():
    returns = load("10_Industry_Portfolios_daily_CSV.zip")
    riskless = load("F-F_Research_Data_Factors_daily_CSV.zip")["RF"]
    results = {FORMULA: replay(returns, minimum_volatility),
               EQUAL: replay(returns, lambda past: np.full(past.shape[1], 1 / past.shape[1]))}
    table = pd.DataFrame({name: summary(result, riskless) for name, result in results.items()})
    often = pd.Series(how_often(results[FORMULA], results[EQUAL]))
    periods = by_period(results[FORMULA], results[EQUAL])
    folder = Path(__file__).parent / "results"
    table.round(4).to_csv(folder / "summary.csv", index_label="measure", lineterminator="\n")
    often.to_csv(folder / "how_often.csv", index_label="measure", header=["value"],
                 lineterminator="\n")
    periods.round(4).to_csv(folder / "by_period.csv", index_label="period", lineterminator="\n")
    draw(results, periods, returns, folder)
    print(table.round(4).to_string(), often.to_string(), periods.round(4).to_string(),
          sep="\n\n")


if __name__ == "__main__":
    main()

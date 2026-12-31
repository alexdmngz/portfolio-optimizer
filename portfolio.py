"""Split money between several assets with the least risk.

Run it with: python portfolio.py
Or with your own assets: python portfolio.py KO JNJ MSFT XOM
"""

import sys

import numpy as np
import pandas as pd
from scipy.optimize import minimize

YEAR = 252  # Trading days in a year of the US stock market.
PAUSE = 12  # Days without prices that are still normal. Chinese New Year can leave 11 or 12.
FEWEST = 420  # Stock markets open between 440 and 520 days in two years.
STILL = 42  # Days in a row without a change that are still accepted: two months of a stock market.
# Funds that follow nine sectors of the US stock market: technology, banks, health, energy,
# industry, basic consumption, electricity and water, other consumption, and materials.
SECTORS = ["XLK", "XLF", "XLV", "XLE", "XLI", "XLP", "XLU", "XLY", "XLB"]


def minimum_volatility(returns):
    """Return the weights with the least volatility. None is negative and they add up to 1.

    `returns` has one row for each day and one column for each asset.
    """
    covariance = np.cov(np.asarray(returns, dtype=float), rowvar=False)
    size = len(covariance)
    matrix = covariance / (np.trace(covariance) / size)  # Same solution, easier numbers.
    solution = minimize(
        lambda w: w @ matrix @ w, np.full(size, 1 / size), jac=lambda w: 2 * matrix @ w,
        method="SLSQP", bounds=[(0, 1)] * size,
        constraints={"type": "eq", "fun": lambda w: w.sum() - 1, "jac": lambda w: np.ones(size)},
        options={"maxiter": 1000, "ftol": 1e-12})
    if not solution.success:
        raise ValueError(f"no solution was found: {solution.message}")
    weights = np.maximum(solution.x, 0)
    return weights / weights.sum()


def volatility(weights, returns, year=YEAR):
    """Return how much a split went up and down, per year. `year` is the days with data in one."""
    return np.std(np.asarray(returns) @ weights, ddof=1) * year ** 0.5


def two_years(prices):
    """Return the prices of the last two years, or say which assets do not have them."""
    pause = pd.Timedelta(days=PAUSE)
    days = {name: prices[name].dropna().index for name in prices}  # The days with a price.
    old = [f"{name} ({days[name][-1].date()})" for name in prices
           if days[name][-1] < pd.Timestamp.today().normalize() - pause]
    if old:
        raise ValueError(f"these assets have no recent prices (last one): {', '.join(old)}")

    end = min(dates[-1] for dates in days.values())
    start = end - pd.DateOffset(years=2)
    short = [f"{name} ({days[name][0].date()})" for name in prices if days[name][0] > start]
    if short:
        raise ValueError("two years of prices are needed, and these assets have less (first one): "
                         f"{', '.join(short)}")

    holes = []
    for name in prices:
        recent = days[name][days[name] >= start]
        if len(recent) < FEWEST or pd.Series([start, *recent]).diff().max() > pause:
            holes.append(name)
    if holes:
        raise ValueError(f"too many prices are missing in the last two years: {', '.join(holes)}")
    return prices.loc[start:end]


def is_frozen(prices):
    """Say if a price stops for more than STILL days in a row, or changes on less than 1 in 4."""
    changes = prices.pct_change().abs() > 1e-6  # Less than 0.0001% is only rounding.
    longest = changes.groupby(changes.cumsum()).size().max() - 1  # Each change starts a group.
    return longest > STILL or changes.mean() < 0.25


def past_returns(assets):
    """Download the prices and return how much each asset moved every day for two years."""
    import yfinance

    prices = yfinance.download(assets, period="30mo", auto_adjust=True, progress=False)["Close"]
    missing = [name for name in assets if name not in prices or prices[name].isna().all()]
    if missing:
        advice = ". Check the names and the internet connection" if missing == assets else ""
        raise ValueError(f"Yahoo Finance has no prices for {', '.join(missing)}{advice}")
    prices = two_years(prices[assets])
    wrong = [name for name in assets if (prices[name] <= 0).any()]
    if wrong:
        raise ValueError(f"some prices are zero or negative: {', '.join(wrong)}")
    frozen = [name for name in assets if is_frozen(prices[name].dropna())]
    if frozen:
        raise ValueError(f"the price stops for more than {STILL} market days in a row or almost "
                         f"never changes, so the risk cannot be measured: {', '.join(frozen)}")
    return prices.dropna().pct_change().dropna()


def main(arguments):
    assets = list(dict.fromkeys(name.upper() for name in arguments)) or SECTORS
    try:
        if len(assets) < 2:
            raise ValueError("write at least two assets")
        returns = past_returns(assets)
        weights = minimum_volatility(returns)
    except ValueError as error:
        raise SystemExit(f"Error: {error}") from error
    print(f"Split with the least risk, with prices up to {returns.index[-1].date()}:\n")
    for weight, name in sorted(zip(weights, assets, strict=True), reverse=True):
        print(f"  {name:<8}{weight:7.1%}")
    equal = np.full(len(assets), 1 / len(assets))
    year = len(returns) / 2  # About 250 with stocks and 365 with only cryptocurrencies.
    print(f"\nVolatility in the last two years: {volatility(weights, returns, year):.1%} a year. "
          f"With equal parts: {volatility(equal, returns, year):.1%}.")


if __name__ == "__main__":
    main(sys.argv[1:])

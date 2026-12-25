"""Split money between several assets with the least risk.

Run it with: python portfolio.py
Or with your own assets: python portfolio.py KO JNJ MSFT XOM
"""

import sys

import numpy as np
from scipy.optimize import minimize

PAST, YEAR = 504, 252  # Trading days in two years and in one.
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


def volatility(weights, returns):
    """Return how much a split went up and down, per year."""
    return np.std(np.asarray(returns) @ weights, ddof=1) * YEAR ** 0.5


def past_returns(assets):
    """Download the prices and return how much each asset moved every day for two years."""
    import yfinance

    prices = yfinance.download(assets, period="30mo", auto_adjust=True, progress=False)["Close"]
    missing = [name for name in assets if name not in prices or prices[name].isna().all()]
    if missing:
        raise ValueError(f"Yahoo Finance has no prices for {', '.join(missing)}")
    returns = prices[assets].dropna().pct_change().dropna().tail(PAST)
    if len(returns) < PAST:
        raise ValueError(f"two years of prices are needed, and there are only {len(returns)} days "
                         "with prices for all the assets")
    return returns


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
    print(f"\nVolatility in the last two years: {volatility(weights, returns):.1%} a year. "
          f"With equal parts: {volatility(equal, returns):.1%}.")


if __name__ == "__main__":
    main(sys.argv[1:])

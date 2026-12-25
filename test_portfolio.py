"""Run with: python -m pytest. No internet is needed."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import check
import portfolio
from portfolio import PAST, minimum_volatility

DAYS = pd.bdate_range("2020-01-01", periods=700)


def market(assets=4, seed=0):
    """Invent the daily returns of some assets that move partly together."""
    rng = np.random.default_rng(seed)
    together = rng.normal(0.0003, 0.01, (len(DAYS), 1))
    alone = rng.normal(0, rng.uniform(0.005, 0.02, assets), (len(DAYS), assets))
    return pd.DataFrame(together * rng.uniform(0.3, 1.5, assets) + alone, DAYS)


def equal_parts(past):
    return np.full(past.shape[1], 1 / past.shape[1])


# The formula


def test_two_assets_by_hand():
    # Volatilities 1 and 2, and no relation: the weights are 4/5 and 1/5.
    returns = np.array([[1, 2], [1, -2], [-1, 2], [-1, -2]]) / 100
    assert minimum_volatility(returns) == pytest.approx([0.8, 0.2], abs=1e-6)


def test_volatility_by_hand():
    returns = np.array([[0.02, 0.00], [-0.02, 0.00]])
    # Half of the money moves 2%, so the whole moves 1%.
    assert portfolio.volatility([0.5, 0.5], returns) == pytest.approx(
        np.std([0.01, -0.01], ddof=1) * 252 ** 0.5)


@pytest.mark.parametrize("seed", range(20))
def test_no_other_split_has_less_risk(seed):
    returns = market(assets=8, seed=seed)
    weights = minimum_volatility(returns)
    assert weights.sum() == pytest.approx(1) and (weights >= 0).all()
    # Moving money to an asset lowers risk only if it varies with the portfolio less than the
    # portfolio itself. If there is no such asset, this is the minimum (Karush-Kuhn-Tucker).
    covariance = np.cov(returns.to_numpy(), rowvar=False)
    risk = weights @ covariance @ weights
    assert (covariance @ weights).min() >= risk * (1 - 1e-4)


# The command


def test_an_asset_without_prices_is_named(monkeypatch):
    prices = pd.DataFrame({"KO": 1.0, "NOPE": np.nan}, DAYS)
    monkeypatch.setattr("yfinance.download", lambda *_, **__: {"Close": prices})
    with pytest.raises(SystemExit, match="no prices for NOPE"):
        portfolio.main(["KO", "NOPE"])


def test_less_than_two_years_is_not_enough(monkeypatch):
    prices = (1 + market(2)).cumprod().set_axis(["KO", "JNJ"], axis=1).tail(300)
    monkeypatch.setattr("yfinance.download", lambda *_, **__: {"Close": prices})
    with pytest.raises(SystemExit, match="only 299 days"):
        portfolio.main(["KO", "JNJ"])


def test_one_asset_is_not_enough():
    with pytest.raises(SystemExit, match="at least two"):
        portfolio.main(["KO", "ko"])


def test_the_command_shows_the_split(monkeypatch, capsys):
    prices = (1 + market(2)).cumprod().set_axis(["KO", "JNJ"], axis=1)
    monkeypatch.setattr("yfinance.download", lambda *_, **__: {"Close": prices})
    portfolio.main(["ko", "jnj"])
    shown = capsys.readouterr().out.split("Volatility")[0].split()
    weights = [float(word[:-1]) for word in shown if word.endswith("%")]
    assert "KO" in shown and "JNJ" in shown and sum(weights) == pytest.approx(100, abs=0.11)


# The check with history


def test_changing_the_future_does_not_change_past_decisions():
    decisions = []

    def choose(past):
        decisions.append(minimum_volatility(past))
        return decisions[-1]

    returns = market()
    check.replay(returns, choose)
    before = decisions[:3]
    returns.iloc[PAST + 1 + 2 * check.NEXT:] *= 5
    decisions.clear()
    check.replay(returns, choose)
    assert np.allclose(before, decisions[:3])


def test_a_decision_leaves_one_day_before_trading():
    seen = []
    returns = pd.DataFrame({"day": np.arange(len(DAYS)) / 1e6}, DAYS)
    check.replay(returns, lambda past: (seen.append(past), np.ones(1))[1])
    assert len(seen[0]) == PAST
    assert seen[0][-1, 0] == pytest.approx((PAST - 1) / 1e6)  # The first trade is on day PAST + 1.


def test_results_and_costs_by_hand():
    returns = pd.DataFrame(0.0, DAYS, ["A", "B"])
    returns.iloc[PAST + 2, 0] = 0.10
    result = check.replay(returns, equal_parts)
    assert result.iloc[0] == pytest.approx(-0.001)  # The first purchase costs 0.10%.
    assert result.iloc[1] == pytest.approx(0.05)  # Half of the money rises 10%.
    # A month later A weighs 0.55/1.05 and goes back to 0.50. B does the opposite.
    assert result.iloc[check.NEXT] == pytest.approx(-0.001 * 2 * (0.55 / 1.05 - 0.5))


def test_summary_by_hand():
    result = pd.Series([0.10, -0.50, 0.20], DAYS[:3])
    summary = check.summary(result, result * 0)
    assert summary["worst fall"] == pytest.approx(-0.5)
    assert summary["growth per year"] == pytest.approx((1.1 * 0.5 * 1.2) ** (252 / 3) - 1)
    assert summary["volatility"] == pytest.approx(np.std([0.1, -0.5, 0.2], ddof=1) * 252 ** 0.5)


def test_how_often_counts_months_and_years():
    calm = pd.Series(np.tile([0.01, -0.01], 350), DAYS)
    often = check.how_often(calm, calm * 2)
    assert often == {"months with less risk": 33, "months": 33,
                     "years with less risk": 2, "years": 2}


def test_half_the_volatility_is_a_reduction_of_half():
    dates = pd.to_datetime([f"{year}-01-0{day}" for year in (1970, 1990, 2005, 2020)
                            for day in (1, 2)])
    calm = pd.Series([0.01, -0.01] * 4, dates)
    assert check.by_period(calm, calm * 2)["reduction"].tolist() == pytest.approx([0.5] * 4)


def test_every_chart_of_the_readme_is_drawn(tmp_path):
    returns = pd.DataFrame(market(10).to_numpy(), DAYS)
    returns.columns = ["Enrgy", "Hlth", *range(8)]
    results = {check.FORMULA: check.replay(returns, minimum_volatility),
               check.EQUAL: check.replay(returns, equal_parts)}
    periods = pd.DataFrame({"reduction": [0.2]}, ["2020-2022"])
    check.draw(results, periods, returns, tmp_path)
    readme = Path(__file__).with_name("README.md").read_text("utf-8")
    for chart in ("risk", "growth", "by_period", "every_split"):
        assert (tmp_path / f"{chart}.png").stat().st_size > 5_000
        assert f"results/{chart}.png" in readme

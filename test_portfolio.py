"""Run with: python -m pytest. No internet is needed."""

import io
import os
import time
import zipfile
from pathlib import Path

import httpx
import numpy as np
import pandas as pd
import pytest

import check
import portfolio
from check import PAST
from portfolio import minimum_volatility

DAYS = pd.bdate_range("2020-01-01", periods=700)
TODAY = pd.Timestamp.today().normalize()
WEEKDAYS = pd.bdate_range(TODAY - pd.DateOffset(months=30), TODAY)
EVERY_DAY = pd.date_range(TODAY - pd.DateOffset(months=30), TODAY)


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


def moving(size, days, wait=1):
    """Invent prices that rise or fall by `size`. With another `wait`, they have no relation."""
    signs = np.where(np.arange(len(days)) // wait % 2, -1, 1)
    return pd.Series(100 * np.cumprod(1 + size * signs), days)


def run(monkeypatch, capsys, prices, *names):
    """Run the command with invented prices. Return the percentages and the last line."""
    prices = pd.DataFrame(prices).sort_index(axis=1)  # Yahoo Finance orders the names.
    monkeypatch.setattr("yfinance.download", lambda *_, **__: {"Close": prices})
    portfolio.main(names or list(prices))
    *rows, last = capsys.readouterr().out.strip().splitlines()
    return {row.split()[0]: float(row.split()[1][:-1]) for row in rows if row[:2] == "  "}, last


def test_each_percentage_goes_with_its_asset(monkeypatch, capsys):
    prices = {"CALM": moving(0.01, WEEKDAYS), "WILD": moving(0.02, WEEKDAYS, wait=2)}
    for names in (["WILD", "CALM"], ["CALM", "WILD"]):
        weights, _ = run(monkeypatch, capsys, prices, *names)
        assert weights == pytest.approx({"CALM": 80, "WILD": 20}, abs=1)


def test_only_the_last_two_years_count(monkeypatch, capsys):
    size = np.where(WEEKDAYS < TODAY - pd.DateOffset(years=2), 0.05, 0.01)
    prices = {"A": moving(size, WEEKDAYS), "B": moving(0.02, WEEKDAYS, wait=2)}
    weights, _ = run(monkeypatch, capsys, prices)
    assert weights == pytest.approx({"A": 80, "B": 20}, abs=1)


def test_the_prices_include_splits_and_dividends(monkeypatch):
    adjusted = pd.DataFrame({"A": moving(0.01, WEEKDAYS), "B": moving(0.02, WEEKDAYS, wait=2)})
    raw = adjusted.copy()
    raw.loc[TODAY - pd.DateOffset(years=1):, "A"] /= 4  # One share becomes four.
    monkeypatch.setattr("yfinance.download", lambda *_, auto_adjust, **__: {
        "Close": adjusted if auto_adjust else raw})
    assert portfolio.past_returns(["A", "B"])["A"].min() == pytest.approx(-0.01)


@pytest.mark.parametrize("days, year", [(WEEKDAYS, 261), (EVERY_DAY, 365)])
def test_volatility_uses_the_days_with_prices_of_a_year(monkeypatch, capsys, days, year):
    prices = {"A": moving(0.03, days), "B": moving(0.03, days, wait=2)}
    _, last = run(monkeypatch, capsys, prices)
    expected = 3 * (year / 2) ** 0.5  # In percentage. Half in each one divides it by the root of 2.
    assert float(last.split("years: ")[1].split("%")[0]) == pytest.approx(expected, abs=0.2)


def test_the_assets_without_prices_are_named(monkeypatch, capsys):
    prices = {"KO": moving(0.01, WEEKDAYS), "NOPE": np.nan}
    with pytest.raises(SystemExit, match="no prices for NOPE$"):
        run(monkeypatch, capsys, prices)


def test_without_any_price_the_connection_is_mentioned(monkeypatch, capsys):
    empty = pd.DataFrame(columns=["JNJ", "KO"], index=pd.DatetimeIndex([]), dtype=float)
    with pytest.raises(SystemExit, match="no prices for KO, JNJ.*internet connection"):
        run(monkeypatch, capsys, empty, "KO", "JNJ")


def test_an_asset_that_stopped_trading_is_named(monkeypatch, capsys):
    last = TODAY - pd.Timedelta(days=13)
    good, stopped = moving(0.01, EVERY_DAY), moving(0.02, EVERY_DAY, wait=2)[:last]
    with pytest.raises(SystemExit, match=rf"\(last one\): GONE \({last.date()}\)$"):
        run(monkeypatch, capsys, {"KO": good, "GONE": stopped})
    with pytest.raises(SystemExit, match="ALSO .*, GONE "):
        run(monkeypatch, capsys, {"ALSO": good[:last], "GONE": stopped})
    # Twelve days without prices are normal: weekends and holidays.
    run(monkeypatch, capsys, {"KO": good, "HOLIDAY": moving(0.02, EVERY_DAY, wait=2)[:-12]})


def test_an_asset_with_less_than_two_years_is_named(monkeypatch, capsys):
    first = WEEKDAYS[200]
    prices = {"KO": moving(0.01, WEEKDAYS), "NEW": moving(0.02, WEEKDAYS[200:], wait=2)}
    with pytest.raises(SystemExit, match=rf"\(first one\): NEW \({first.date()}\)$"):
        run(monkeypatch, capsys, prices)


@pytest.mark.parametrize("lost", [slice(300, 400), slice(200, None, 4)])
def test_an_asset_with_many_missing_prices_is_named(monkeypatch, capsys, lost):
    prices = {"KO": moving(0.01, WEEKDAYS), "HOLES": moving(0.02, WEEKDAYS, wait=2)}
    prices["HOLES"].iloc[lost] = np.nan
    with pytest.raises(SystemExit, match="prices are missing.*: HOLES$"):
        run(monkeypatch, capsys, prices)


def test_prices_can_be_twelve_days_apart_but_not_thirteen(monkeypatch, capsys):
    prices = {"KO": moving(0.01, EVERY_DAY), "HOLE": moving(0.02, EVERY_DAY, wait=2)}
    prices["HOLE"].iloc[501:512] = np.nan  # From day 500 to day 512.
    run(monkeypatch, capsys, prices)
    prices["HOLE"].iloc[512] = np.nan
    with pytest.raises(SystemExit, match="prices are missing.*: HOLE$"):
        run(monkeypatch, capsys, prices)


def test_markets_with_other_calendars_can_be_mixed(monkeypatch, capsys):
    prices = {"STOCK": moving(0.01, WEEKDAYS), "CRYPTO": moving(0.03, EVERY_DAY),
              "CHINA": moving(0.02, WEEKDAYS, wait=2)}
    monday = WEEKDAYS[300] - pd.Timedelta(days=WEEKDAYS[300].weekday())
    prices["CHINA"][monday:monday + pd.Timedelta(days=6)] = np.nan  # A week of holidays.
    prices["ISRAEL"] = moving(0.02, WEEKDAYS, wait=3)
    prices["ISRAEL"].iloc[::7] = np.nan  # It opens on about 450 days in two years.
    weights, _ = run(monkeypatch, capsys, prices)
    assert sum(weights.values()) == pytest.approx(100, abs=0.2)


def test_a_frozen_price_is_not_an_asset_without_risk(monkeypatch, capsys):
    number = np.arange(len(WEEKDAYS))
    prices = {"KO": moving(0.01, WEEKDAYS), "FROZEN": pd.Series(5 + number // 20, WEEKDAYS)}
    with pytest.raises(SystemExit, match="almost never changes.*: FROZEN$"):
        run(monkeypatch, capsys, prices)
    # A calm fund, such as BIL, can repeat its price on more than half of the days.
    calm = {"KO": prices["KO"], "CALM": pd.Series(90 + number * 2 // 5 * 0.01, WEEKDAYS)}
    weights, _ = run(monkeypatch, capsys, calm)
    assert weights["CALM"] > 99


@pytest.mark.parametrize("wait, frozen", [(4, False), (5, True)])
def test_a_price_must_change_on_one_of_every_four_days(wait, frozen):
    prices = pd.Series(100 + np.arange(1, 401) // wait)
    assert portfolio.is_frozen(prices) == frozen


@pytest.mark.parametrize("first", [300, len(WEEKDAYS) - 44], ids=["in the middle", "at the end"])
def test_a_price_can_stop_for_42_days_but_not_for_43(monkeypatch, capsys, first):
    prices = {"KO": moving(0.01, WEEKDAYS), "STOPPED": moving(0.02, WEEKDAYS, wait=2)}
    prices["STOPPED"].iloc[first + 1:first + 44] = 50  # The first 50 is a change, and 42 are not.
    run(monkeypatch, capsys, prices)
    prices["STOPPED"].iloc[first] = 50
    with pytest.raises(SystemExit, match="more than 42 market days in a row.*: STOPPED$"):
        run(monkeypatch, capsys, prices)


@pytest.mark.parametrize("price", [0, -5])
def test_a_price_that_is_not_positive_is_named(monkeypatch, capsys, price):
    prices = {"KO": moving(0.01, WEEKDAYS), "WRONG": moving(0.02, WEEKDAYS, wait=2)}
    prices["WRONG"].iloc[400] = price
    with pytest.raises(SystemExit, match="zero or negative: WRONG$"):
        run(monkeypatch, capsys, prices)


def test_one_asset_is_not_enough():
    with pytest.raises(SystemExit, match="at least two"):
        portfolio.main(["KO", "ko"])


def test_names_can_be_written_in_lower_case(monkeypatch, capsys):
    prices = {"KO": moving(0.01, WEEKDAYS), "JNJ": moving(0.02, WEEKDAYS, wait=2)}
    weights, _ = run(monkeypatch, capsys, prices, "ko", "jnj")
    assert set(weights) == {"KO", "JNJ"} and sum(weights.values()) == pytest.approx(100, abs=0.11)


# The data of the check


TABLE = """Some words before the table

,A    ,B
19630701,    1.00,   -2.00
19630702,    0.50,    0.00

Another table
,A    ,B
196307,    9.00,    9.00
"""


def zipped(text):
    file = io.BytesIO()
    with zipfile.ZipFile(file, "w") as content:
        content.writestr("table.csv", text)
    return file.getvalue()


@pytest.fixture
def library(monkeypatch, tmp_path):
    """Replace the internet with `answer`, and the folder of the data with an empty one."""
    state = {"answer": zipped(TABLE), "requests": 0, "file": tmp_path / "data" / "table.zip"}

    def get(url, **_):
        state["requests"] += 1
        if state["answer"] is None:
            raise httpx.ConnectError("no network")
        return httpx.Response(200, content=state["answer"], request=httpx.Request("GET", url))

    monkeypatch.setattr(check, "DATA", tmp_path / "data")
    monkeypatch.setattr(httpx, "get", get)
    return state


def save(library, content, days=0):
    """Save a file as if it had been downloaded some days ago."""
    library["file"].parent.mkdir()
    library["file"].write_bytes(content)
    then = time.time() - days * 24 * 60 * 60
    os.utime(library["file"], (then, then))


def test_percentages_are_read_as_decimals_and_only_downloaded_once(library):
    for _ in range(2):
        table = check.load("table.zip")
        assert table.to_numpy().tolist() == [[0.01, -0.02], [0.005, 0]]
    assert list(table) == ["A", "B"] and str(table.index[0].date()) == "1963-07-01"
    assert library["requests"] == 1


def test_the_data_is_saved_next_to_the_program():
    assert check.DATA == Path(check.__file__).parent / "data"


@pytest.mark.parametrize("answer", [zipped(TABLE)[:100], b"<html>Try later</html>", None],
                         ids=["cut", "web page", "no network"])
def test_a_failed_download_is_explained_and_not_saved(library, answer):
    library["answer"] = answer
    with pytest.raises(SystemExit, match="table.zip could not be downloaded.*internet connection"):
        check.load("table.zip")
    assert not library["file"].exists()


def test_a_damaged_file_is_downloaded_again(library):
    save(library, zipped(TABLE)[:100])
    assert len(check.load("table.zip")) == 2
    assert library["file"].read_bytes() == library["answer"]


@pytest.mark.parametrize("days, requests, first", [(29, 0, 0.03), (31, 1, 0.01)])
def test_the_data_is_renewed_every_month(library, days, requests, first):
    save(library, zipped(TABLE.replace("1.00", "3.00")), days)
    assert check.load("table.zip").iloc[0, 0] == pytest.approx(first)
    assert library["requests"] == requests


@pytest.mark.parametrize("answer", [zipped(TABLE)[:100], None], ids=["cut", "no network"])
def test_old_data_is_used_if_it_cannot_be_renewed(library, capsys, answer):
    save(library, zipped(TABLE), days=31)
    library["answer"] = answer
    assert len(check.load("table.zip")) == 2
    assert "Warning: table.zip could not be renewed" in capsys.readouterr().out
    assert library["file"].read_bytes() == zipped(TABLE)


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
    summary = check.summary(result, pd.Series(0.01, DAYS))
    assert summary["worst fall"] == pytest.approx(-0.5)
    assert summary["growth per year"] == pytest.approx((1.1 * 0.5 * 1.2) ** (252 / 3) - 1)
    assert summary["volatility"] == pytest.approx(np.std([0.1, -0.5, 0.2], ddof=1) * 252 ** 0.5)
    # The average is -0.2/3 a day. Money without risk would have earned 0.01 a day.
    assert summary["return per unit of risk"] == pytest.approx(
        (-0.2 / 3 - 0.01) * 252 / summary["volatility"])


def test_how_often_counts_months_and_years():
    calm = pd.Series(np.tile([0.01, -0.01], 350), DAYS)
    often = check.how_often(calm, calm * 2)
    assert often == {"months with less risk": 33, "months": 33,
                     "years with less risk": 2, "years": 2}


def test_a_year_that_is_not_complete_does_not_count():
    days = pd.bdate_range("2020-03-02", "2022-10-28")  # 2020 and 2022 have more than 200 days.
    calm = pd.Series(np.resize([0.01, -0.01], len(days)), days)
    assert check.how_often(calm, calm * 2)["years"] == 1


def test_the_last_period_ends_with_the_data():
    days = pd.bdate_range("1965-07-01", "2031-02-10")
    calm = pd.Series(np.resize([0.01, -0.01], len(days)), days)
    assert check.by_period(calm, calm * 2).index[-1] == "2013-2031"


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

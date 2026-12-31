# Portfolio Optimizer

You have some money and several places to invest it. **How much do you put in each one to take the least
risk?** This program calculates it, and checks with 61 years of real data if the answer works.

- **It works:** 22% less risk than splitting the money in equal parts, and less risk in every one of the 60 full years.
- **It has a price:** it earns less, 9.9% a year against 11.3%.

*En español y desde cero: [EXPLICADO.md](EXPLICADO.md).*

## What it does

You write some assets, and it tells you how to split the money. This example uses funds of nine sectors
of the US market, such as technology (XLK), health (XLV) or food and other basics (XLP):

```text
$ python portfolio.py

Split with the least risk, with prices up to 2026-12-30:

  XLP       42.5%
  XLU       21.7%
  XLK       13.2%
  XLV       11.9%
  XLE        9.9%
  XLF        0.8%
  XLB        0.0%
  XLY        0.0%
  XLI        0.0%

Volatility in the last two years: 11.6% a year. With equal parts: 13.8%.
```

The last line describes the same two years that were used to calculate the split, so it is not a proof. The
proof is [below](#does-it-work), with data that the formula had not seen.

## Try it

You need Python 3.11 or later.

```bash
git clone https://github.com/alexdmngz/portfolio-optimizer.git
cd portfolio-optimizer
python -m pip install -r requirements.txt
```

| Command | What it does |
| --- | --- |
| `python portfolio.py` | Splits between the nine sectors |
| `python portfolio.py KO JNJ MSFT XOM` | Splits between the assets you write |
| `python check.py` | Repeats the check with 61 years of data, and draws all the charts of this page |
| `python -m pytest` | Runs the tests, without internet |

## How it works

**Risk** here means **volatility**: how much the value goes up and down. The program follows three steps:

1. It downloads the prices of the last two years.
2. It calculates how much each asset moved every day, and which ones moved together.
3. It looks for the split whose value would have moved the least.

Splitting lowers risk because assets do not always move together: when one falls and another rises, part of the
movement cancels out. This chart tries every split between two sectors, energy and health. Each one
alone has more risk than a good mix, and the formula finds the lowest point:

![The risk of every split between energy and health is a curve, and the formula chooses its lowest point](results/every_split.png)

With two assets, trying every split is easy. With nine, there are too many, so the program uses mathematical optimization.

<details>
<summary>The formula</summary>

$w$ is the list of weights, the part of the money in each asset. $\Sigma$ is the covariance matrix, which says
how much the assets move, alone and together. The program looks for:

$$\min_w\ w^T\Sigma w\qquad w_i\geq0,\quad \sum_i w_i=1$$

In words: the weights with the least volatility, where none is negative and they add up to 100%. This is the
minimum volatility portfolio of Markowitz (1952).

*An example by hand.* One asset moves twice as much as another, and they have no relation. The answer is
80% in the calm one and 20% in the other. It is not 100% in the calm one, because a little of the other
cancels part of its movement.

The formula does not try to guess which asset will earn more. Past returns say very little about future ones, and
equal parts are hard to beat (DeMiguel, Garlappi and Uppal, 2009).

</details>

## Does it work?

**How it is checked.** Imagine being in 1965. You look at the two years before, calculate the split and keep it for
a month. Then you do it again, until 2026. No decision uses anything that had not happened yet, and every
purchase and sale pays a cost of 0.10%. The result is compared with the simplest option: equal parts.

| | Formula | Equal parts | Better |
| --- | --- | --- | --- |
| Volatility per year | 12.1% | 15.5% | Formula |
| Worst fall | −43% | −53% | Formula |
| Growth per year | 9.9% | 11.3% | Equal parts |
| Return per unit of risk | 0.48 | 0.49 | Practically the same |

### It lowers risk

The formula had less risk in 665 of 735 months, and in all 60 full years, from 1966 to 2025. Here a month is a block
of 21 trading days, not a month of the calendar. The blue line is almost always below:

![Volatility of the formula and of equal parts, from 1966 to 2026](results/risk.png)

### It earns less

One dollar of 1965 became $329 with the formula and $718 with equal parts, without subtracting inflation. The
formula is a way to take less risk, not to earn more:

![Value of one dollar invested in 1965 with the formula and with equal parts](results/growth.png)

### Its advantage is smaller today

It still lowers risk, but about half as much as in the first years:

![The reduction of risk goes from 29% in 1965-1979 to 13% in 2013-2026](results/by_period.png)

## The files

| File | What it has |
| --- | --- |
| [portfolio.py](portfolio.py) | The formula and the command that splits the money |
| [check.py](check.py) | The check with 61 years of data |
| [charts.py](charts.py) | The charts of this page |
| [test_portfolio.py](test_portfolio.py) | The tests |
| [results/](results) | The numbers and charts that `check.py` writes |

## Tests

63 of 63 pass (31 December 2026). They check that:

- The formula gives the result calculated by hand, and in 20 invented markets no other split has less risk.
- Changing the future does not change past decisions.
- Returns, costs, volatility and falls match calculations by hand.
- Each percentage goes with its asset, and only the last two years count.
- The program names the asset instead of giving a split when its prices are too short, old, zero or negative,
  missing for many days, the same for more than 42 market days in a row, or the same on more than 3 of every 4 days.
- A failed download is explained and never saved, and damaged or old data is downloaded again.

## Limits

- The check uses 10 US industries. Single companies can behave differently.
- The past does not guarantee the future. When everything falls at the same time, it hardly helps: from 15
  February to 30 April 2020 it had only 1% less risk, and in the worst part, from 19 February to 23 March, it had
  2.5% more.
- Stock markets that open at different hours look less related than they are, because the same news reaches their
  prices on different days. A mix of them has more risk than the program shows.
- A price that stops for up to 42 market days in a row is accepted, and that asset looks calmer than it is. That is
  two months for stocks and six weeks for cryptocurrencies, which trade every day.
- It can put a lot of money in one asset: the only rule is that no weight is negative.
- Taxes are not counted. If assets are priced in several currencies, exchange rates are not either.
- Prices come from Yahoo Finance through an unofficial library, for personal use, so they are not published here.
- It never buys or sells anything. It is a study project, not investment advice.

## Sources

- Markowitz, H. (1952). Portfolio Selection. *The Journal of Finance*, 7(1), 77–91.
- DeMiguel, V., Garlappi, L. and Uppal, R. (2009). [Optimal Versus Naive Diversification](https://ideas.repec.org/a/oup/rfinst/v22y2009i5p1915-1953.html). *The Review of Financial Studies*, 22(5), 1915–1953.
- Data of the check: [Kenneth R. French Data Library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html).

[MIT licence](LICENSE).

"""Draw the charts of the README. They are made by check.py, from its results."""

import matplotlib
import numpy as np

matplotlib.use("Agg")  # Draw to files, without opening windows.
import matplotlib.pyplot as plt

BLUE, GRAY, TEXT, GRID = "#257de0", "#8a8a8a", "#404040", "#e6e6e6"


def new_chart(title, height=4):
    figure, axis = plt.subplots(figsize=(9, height), layout="constrained")
    axis.set_title(title, loc="left", color=TEXT, fontsize=12, pad=12)
    axis.spines[["top", "right", "left"]].set_visible(False)
    axis.spines["bottom"].set_color(GRID)
    axis.tick_params(colors=TEXT, length=0)
    axis.grid(axis="y", color=GRID, linewidth=0.8)
    axis.set_axisbelow(True)
    return figure, axis


def save(figure, path):
    figure.savefig(path, dpi=150)
    plt.close(figure)


def lines(formula, equal, title, path, log=False):
    """Compare the formula and equal parts over the years."""
    figure, axis = new_chart(title)
    axis.plot(equal, color=GRAY, linewidth=1.5, label="Equal parts")
    axis.plot(formula, color=BLUE, linewidth=1.5, label="Formula")
    if log:
        axis.set_yscale("log")
        axis.yaxis.set_major_formatter("${x:,.0f}")
        axis.minorticks_off()
    else:
        axis.set_ylim(0, None)
        axis.yaxis.set_major_formatter("{x:.0f}%")
    axis.legend(frameon=False, labelcolor=TEXT, loc="upper left", ncols=2)
    save(figure, path)


def bars(reduction, path):
    """Show how much less risk the formula had in each period."""
    figure, axis = new_chart("How much less risk than equal parts, by period", height=3.2)
    drawn = axis.bar(reduction.index, reduction * 100, width=0.45, color=BLUE)
    axis.bar_label(drawn, fmt="%.0f%%", padding=4, color=TEXT)
    axis.yaxis.set_major_formatter("{x:.0f}%")
    axis.margins(y=0.15)
    save(figure, path)


def every_split(returns, best, path):
    """Try every split between two assets and mark the one that the formula chooses."""
    first, second = returns.columns
    shares = np.linspace(0, 1, 101)
    risks = [(returns @ [share, 1 - share]).std() * 252 ** 0.5 * 100 for share in shares]
    chosen = (returns @ best).std() * 252 ** 0.5 * 100
    figure, axis = new_chart(f"Risk of every split between {first} and {second}")
    axis.plot(shares * 100, risks, color=GRAY, linewidth=2)
    axis.plot(best[0] * 100, chosen, "o", color=BLUE, markersize=10)
    axis.annotate(f"The formula chooses {best[0]:.0%} and {best[1]:.0%}",
                  (best[0] * 100, chosen), (0, -22), textcoords="offset points",
                  ha="center", color=TEXT)
    axis.set_ylim(0, None)
    axis.set_xlabel(f"Part of the money in {first}. The rest is in {second}", color=TEXT)
    axis.xaxis.set_major_formatter("{x:.0f}%")
    axis.yaxis.set_major_formatter("{x:.0f}%")
    save(figure, path)

"""Generates burn-down snapshots (Day 1, 3, 5, 7, 10) and a combined chart.

The numbers below are SAMPLE data for the TravelEase sprint (38 story points).
Replace ACTUAL with the real remaining points from your own Trello board before you submit.
"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "burndown")
os.makedirs(OUT, exist_ok=True)

TOTAL = 38
DAYS = list(range(0, 11))
# remaining story points at the END of each day (Day 0 = sprint planning)
ACTUAL = [38, 38, 35, 32, 27, 24, 21, 16, 14, 6, 0]
IDEAL = [round(TOTAL * (1 - d / 10), 1) for d in DAYS]
SNAPSHOTS = [1, 3, 5, 7, 10]
TEAL, ORANGE, GREY = "#0b6e8a", "#e0782b", "#8a8a8a"


def draw(upto, name, title):
    fig, ax = plt.subplots(figsize=(8, 4.6), dpi=140)
    ax.plot(DAYS, IDEAL, linestyle="--", color=GREY, linewidth=2, label="Ideal burn-down")
    xs = [d for d in DAYS if d <= upto]
    ax.plot(xs, [ACTUAL[d] for d in xs], color=TEAL, linewidth=2.8, marker="o", markersize=5, label="Actual remaining")
    for d in SNAPSHOTS:
        if d <= upto:
            ax.scatter([d], [ACTUAL[d]], s=90, color=ORANGE, zorder=5)
            ax.annotate(f"{ACTUAL[d]}", (d, ACTUAL[d]), textcoords="offset points", xytext=(0, 9),
                        ha="center", fontsize=9, fontweight="bold", color="#222")
    ax.set_xlim(0, 10.3)
    ax.set_ylim(0, TOTAL + 4)
    ax.set_xticks(DAYS)
    ax.set_xlabel("Sprint day")
    ax.set_ylabel("Story points remaining")
    ax.set_title(title, fontsize=12, fontweight="bold", loc="left")
    ax.grid(axis="y", alpha=0.25)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.legend(frameon=False, loc="upper right")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, name))
    plt.close(fig)


for d in SNAPSHOTS:
    draw(d, f"burndown_day{d:02d}.png",
         f"TravelEase Sprint 01 burn-down - Day {d}: {ACTUAL[d]} of {TOTAL} points remaining")
draw(10, "burndown_combined.png", "TravelEase Sprint 01 burn-down - full sprint (snapshots on Days 1, 3, 5, 7, 10)")
print("burn-down charts saved to", os.path.abspath(OUT))

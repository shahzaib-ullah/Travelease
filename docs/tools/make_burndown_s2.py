"""Sprint 02 burn-down snapshots (Day 1,3,5,7,10) and a sample Trello board picture.
The ACTUAL list is SAMPLE data. Replace it with the real remaining story points from YOUR Trello board
(sum of points of cards not yet in Done at the end of each day), then run:  python docs/tools/make_burndown_s2.py"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "burndown_s2")
os.makedirs(OUT, exist_ok=True)
TOTAL = 76
DAYS = list(range(0, 11))
ACTUAL = [76, 76, 70, 61, 55, 47, 41, 30, 21, 9, 0]   # SAMPLE - replace with real numbers
IDEAL = [round(TOTAL * (1 - d / 10), 1) for d in DAYS]
SNAP = [1, 3, 5, 7, 10]
TEAL, ORANGE, GREY = "#0b6e8a", "#e0782b", "#8a8a8a"


def draw(upto, name, title):
    fig, ax = plt.subplots(figsize=(8, 4.6), dpi=140)
    ax.plot(DAYS, IDEAL, "--", color=GREY, lw=2, label="Ideal burn-down")
    xs = [d for d in DAYS if d <= upto]
    ax.plot(xs, [ACTUAL[d] for d in xs], color=TEAL, lw=2.8, marker="o", ms=5, label="Actual remaining")
    for d in SNAP:
        if d <= upto:
            ax.scatter([d], [ACTUAL[d]], s=90, color=ORANGE, zorder=5)
            ax.annotate(str(ACTUAL[d]), (d, ACTUAL[d]), textcoords="offset points", xytext=(0, 9), ha="center", fontsize=9, fontweight="bold")
    ax.set_xlim(0, 10.3); ax.set_ylim(0, TOTAL + 6); ax.set_xticks(DAYS)
    ax.set_xlabel("Sprint day"); ax.set_ylabel("Story points remaining")
    ax.set_title(title, fontsize=12, fontweight="bold", loc="left"); ax.grid(axis="y", alpha=.25)
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    ax.legend(frameon=False)
    fig.text(0.99, 0.01, "SAMPLE DATA - replace with your real numbers", ha="right", fontsize=7, color="#b00020")
    fig.tight_layout(); fig.savefig(os.path.join(OUT, name)); plt.close(fig)


for d in SNAP:
    draw(d, "burndown_day%02d.png" % d, "TravelEase Sprint 02 burn-down - Day %d" % d)
draw(10, "burndown_combined.png", "TravelEase Sprint 02 burn-down - full sprint")


def board(name, title, cols):
    fig, ax = plt.subplots(figsize=(10, 4.8), dpi=120); ax.axis("off"); ax.set_xlim(0, 100); ax.set_ylim(0, 50)
    ax.text(1, 47, title, fontsize=12, fontweight="bold")
    for i, (h, cards) in enumerate(cols):
        x = 1 + i * 19.8
        ax.add_patch(plt.Rectangle((x, 2), 18.6, 41, fc="#ebecf0", ec="#c4c9cc"))
        ax.text(x + 1, 40.5, h, fontsize=9, fontweight="bold")
        for j, c in enumerate(cards[:7]):
            ax.add_patch(plt.Rectangle((x + .8, 35 - j * 5), 17, 4, fc="white", ec="#c4c9cc"))
            ax.text(x + 1.4, 36.4 - j * 5, c, fontsize=6.5)
    fig.text(0.99, 0.01, "SAMPLE LAYOUT - replace with a real screenshot of your own Trello board", ha="right", fontsize=7, color="#b00020")
    fig.savefig(os.path.join(OUT, name)); plt.close(fig)


S = ["US-11 Payment (8)", "US-12 Emails (3)", "US-13 Wishlist (3)", "US-14 Reviews (5)", "US-15 Prov. bookings (5)", "US-16 Block users (5)", "US-17 Coupons (5)",
     "US-18 Refund (5)", "US-19 Dashboard (8)", "US-20 Password reset (3)", "US-21 Coupon CRUD (5)", "US-22 Payments view (3)", "US-23 User CRUD (5)", "US-24 Profile (3)",
     "US-25 Prov. reviews (2)", "US-26 Earnings (3)", "US-27 Edit review (3)", "US-28 Mod. reviews (2)"]
board("trello_start.png", "Sprint 02 board - START (Day 1)", [("Product Backlog", ["(Sprint 01: all Done)"]), ("Sprint Backlog", S[:7]), ("To-Do", S[:6]), ("In Progress", []), ("Done", [])])
board("trello_mid.png", "Sprint 02 board - MID (Day 5)", [("Product Backlog", ["(nothing left)"]), ("Sprint Backlog", S[12:]), ("To-Do", S[7:12]), ("In Progress", S[5:7]), ("Done", S[:5])])
board("trello_end.png", "Sprint 02 board - END (Day 10)", [("Product Backlog", []), ("Sprint Backlog", []), ("To-Do", []), ("In Progress", []), ("Done", S[:7])])
print("saved", OUT)

"""Build the README figures from results recorded in notebooks/pd_model.ipynb.

The figures use the numbers the notebook printed on its last run, so they can
be rebuilt without the 1.1 GB source file or the PostgreSQL database.

    python scripts/make_figures.py
"""
from pathlib import Path

import matplotlib.pyplot as plt

OUT = Path(__file__).resolve().parent.parent / "figures"
OUT.mkdir(exist_ok=True)

BLUE, ORANGE, RED = "#257de0", "#f47230", "#ec4647"
TEXT, MUTED, GRID = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 11,
    "text.color": TEXT,
    "axes.labelcolor": MUTED,
    "axes.edgecolor": GRID,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})


def title(ax, main, sub):
    ax.set_title(main, loc="left", fontsize=14, fontweight="bold", pad=26)
    ax.text(0, 1.02, sub, transform=ax.transAxes, fontsize=10.5, color=MUTED)


def save(fig, name):
    fig.savefig(OUT / name, dpi=200, bbox_inches="tight")
    plt.close(fig)


# 1. Coefficients of the main model (no grade / int_rate), notebook section 9
coefs = {
    "Annual income": -0.261030, "Purpose: wedding": -0.032653,
    "Employment years": -0.007139, "Purpose: credit card": 0.039645,
    "Delinquencies (2 yrs)": 0.052594, "Home: none": 0.057011,
    "Income verified": 0.075330, "Loan amount": 0.080897,
    "Home: own": 0.149105, "Purpose: major purchase": 0.152201,
    "Income source verified": 0.157715, "Debt-to-income": 0.170691,
    "Purpose: debt consolidation": 0.239924, "Purpose: home improvement": 0.283995,
    "Purpose: renewable energy": 0.304758, "Home: rent": 0.332701,
    "Employment length missing": 0.360649, "Purpose: house": 0.381223,
    "Term (months)": 0.412083, "Purpose: vacation": 0.425281,
    "Home: other": 0.429917, "Purpose: other": 0.437915,
    "Purpose: medical": 0.442301, "Purpose: moving": 0.531153,
    "Purpose: educational": 0.645236, "Purpose: small business": 0.938591,
}
names, vals = list(coefs), list(coefs.values())
fig, ax = plt.subplots(figsize=(9, 8.5))
ax.barh(names, vals, color=[RED if v > 0 else BLUE for v in vals], height=0.7)
ax.axvline(0, color=MUTED, lw=1)
ax.grid(axis="x", color=GRID, lw=0.8)
ax.set_axisbelow(True)
ax.tick_params(axis="y", length=0)
ax.set_xlabel("Logistic regression coefficient (log-odds; numeric features standardised)")
ax.text(0.9, 17, "raises default risk →", color=RED, fontsize=10.5, ha="right")
ax.text(-0.02, 2.6, "← lowers risk", color=BLUE, fontsize=10.5, ha="right")
title(ax, "What drives default, without Lending Club's own grade",
      "Main PD model, trained on 2007–2014 loans · reference levels: car loan, mortgage, not verified")
save(fig, "coefficients.png")


# 2. Cut-off trade-off on the 2015 test set, notebook section 8
cutoffs = [0.10, 0.15, 0.20, 0.25, 0.30, 0.40, 0.50]
missed = [8389, 20300, 33453, 44699, 53669, 67736, 74337]
rejected = [190224, 120941, 71660, 41467, 24126, 6003, 561]
fig, ax = plt.subplots(figsize=(9, 5))
ax.plot(cutoffs, [m / 1000 for m in missed], color=RED, lw=2, marker="o", ms=6)
ax.plot(cutoffs, [r / 1000 for r in rejected], color=BLUE, lw=2, marker="o", ms=6)
ax.text(0.505, missed[-1] / 1000, " Defaults approved\n (missed)", color=TEXT, va="center", fontsize=10)
ax.text(0.505, rejected[-1] / 1000 + 6, " Good loans\n rejected", color=TEXT, va="center", fontsize=10)
ax.axvspan(0.095, 0.255, color="#f2f2f2", zorder=0)
ax.text(0.175, 207, "cost-minimising cut-offs\nunder the three cost scenarios", ha="center",
        fontsize=9.5, color=MUTED)
ax.set_xlim(0.08, 0.6)
ax.set_ylim(-5, 228)
ax.set_xticks(cutoffs)
ax.set_xlabel("PD cut-off (reject if predicted PD ≥ cut-off)")
ax.set_ylabel("Loans (thousands)")
ax.grid(axis="y", color=GRID, lw=0.8)
ax.set_axisbelow(True)
title(ax, "Every cut-off trades missed defaults for lost good customers",
      "Out-of-time test set: 373,408 loans issued in 2015")
save(fig, "cutoff_tradeoff.png")


# 3. Verification coefficient as controls are added, notebook section 6
stages = ["Verification\nonly", "+ grade", "All features"]
verified = [0.456351, 0.146264, -0.052872]
source = [0.452732, 0.240733, 0.098916]
x = range(len(stages))
w = 0.36
fig, ax = plt.subplots(figsize=(8, 4.8))
b1 = ax.bar([i - w / 2 - 0.01 for i in x], verified, w, color=BLUE, label="Verified")
b2 = ax.bar([i + w / 2 + 0.01 for i in x], source, w, color=ORANGE, label="Source verified")
for bars in (b1, b2):
    for b in bars:
        v = b.get_height()
        ax.text(b.get_x() + b.get_width() / 2, v + (0.012 if v >= 0 else -0.035),
                f"{v:+.2f}", ha="center", fontsize=10, color=TEXT)
ax.axhline(0, color=MUTED, lw=1)
ax.set_xticks(list(x), stages)
ax.tick_params(axis="x", length=0)
ax.set_ylabel("Coefficient vs. not verified")
ax.set_ylim(-0.12, 0.55)
ax.grid(axis="y", color=GRID, lw=0.8)
ax.set_axisbelow(True)
ax.legend(frameon=False, loc="upper right")
title(ax, "Verified borrowers look riskier, until you control for grade",
      "Lending Club verified riskier applicants more often; verification itself adds little")
save(fig, "verification_confounding.png")

print("Wrote figures to", OUT)

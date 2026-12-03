# Olist e-commerce analysis
# Mert Bahri Bekar
#
# Data: Brazilian E-Commerce Public Dataset by Olist (Kaggle)
# Put the CSV files in data/ and run:  python analysis.py

# %% Imports and settings
import sqlite3
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib import font_manager
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats

DATA = Path("data")
IMG = Path("images")
OUT = Path("outputs")
IMG.mkdir(exist_ok=True)
OUT.mkdir(exist_ok=True)

NAVY = "#1f3b57"
CORAL = "#e07a5f"
GREY = "#8a8f98"
SOURCE = "Source: Olist via Kaggle  ·  Analysis: Mert Bahri Bekar"

installed = {f.name for f in font_manager.fontManager.ttflist}
FONT = next((f for f in ["Segoe UI", "Inter", "Helvetica", "Arial"] if f in installed), "DejaVu Sans")

plt.rcParams.update({
    "font.family": FONT,
    "font.size": 10,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.edgecolor": "#b5b5b5",
    "axes.labelcolor": "#444444",
    "axes.labelsize": 10,
    "axes.titlesize": 14,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "axes.titlepad": 26,
    "axes.grid": True,
    "axes.grid.axis": "y",
    "axes.axisbelow": True,
    "grid.color": "#e6e6e6",
    "xtick.color": "#555555",
    "ytick.color": "#555555",
    "figure.dpi": 150,
    "savefig.bbox": "tight",
})


def subtitle(ax, text):
    ax.text(0, 1.025, text, transform=ax.transAxes, fontsize=9.5, color="#555555")


def footer(fig):
    fig.text(0.99, -0.02, SOURCE, ha="right", fontsize=8, color=GREY)


# %% Load the CSV files into an in-memory SQLite database
files = {
    "customers": "olist_customers_dataset.csv",
    "orders": "olist_orders_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "payments": "olist_order_payments_dataset.csv",
    "reviews": "olist_order_reviews_dataset.csv",
    "products": "olist_products_dataset.csv",
    "category_names": "product_category_name_translation.csv",
}

con = sqlite3.connect(":memory:")
for table, file in files.items():
    pd.read_csv(DATA / file, encoding="utf-8-sig").to_sql(table, con, index=False)


def q(sql):
    return pd.read_sql_query(sql, con)


print(q("SELECT order_status, COUNT(*) AS n FROM orders GROUP BY 1 ORDER BY n DESC"))

# Only delivered orders. 2016 and Sep-Oct 2018 have very few orders, so the
# analysis covers Jan 2017 - Aug 2018.
con.executescript("""
CREATE VIEW delivered AS
SELECT *
FROM orders
WHERE order_status = 'delivered'
  AND order_delivered_customer_date IS NOT NULL
  AND order_purchase_timestamp >= '2017-01-01'
  AND order_purchase_timestamp <  '2018-09-01';

CREATE VIEW sales AS
SELECT d.order_id,
       c.customer_unique_id,
       c.customer_state,
       STRFTIME('%Y-%m', d.order_purchase_timestamp) AS month,
       DATE(d.order_purchase_timestamp)              AS day,
       COALESCE(t.product_category_name_english, p.product_category_name, 'unknown') AS category,
       i.price,
       i.freight_value
FROM delivered d
JOIN order_items i     ON i.order_id = d.order_id
JOIN customers c       ON c.customer_id = d.customer_id
LEFT JOIN products p   ON p.product_id = i.product_id
LEFT JOIN category_names t ON t.product_category_name = p.product_category_name;
""")

# %% Headline numbers
kpi = q("""
SELECT COUNT(DISTINCT order_id)                        AS orders,
       COUNT(DISTINCT customer_unique_id)              AS customers,
       ROUND(SUM(price), 0)                            AS revenue,
       ROUND(SUM(price) / COUNT(DISTINCT order_id), 2) AS avg_order_value
FROM sales
""")
print(kpi)

# %% Monthly revenue
monthly = q("""
SELECT month,
       COUNT(DISTINCT order_id) AS orders,
       SUM(price)               AS revenue
FROM sales
GROUP BY month
ORDER BY month
""")
monthly["month"] = pd.to_datetime(monthly["month"])
monthly["aov"] = monthly["revenue"] / monthly["orders"]
print(monthly.round({"revenue": 1, "aov": 1}))

daily = q("SELECT day, COUNT(DISTINCT order_id) AS orders FROM sales GROUP BY day")
print("Busiest day:", daily.loc[daily["orders"].idxmax()].to_dict(), "| mean per day:", round(daily["orders"].mean()))

fig, ax = plt.subplots(figsize=(10, 4.8))
ax.plot(monthly["month"], monthly["revenue"] / 1000, color=NAVY, lw=2.2, marker="o", ms=4)
peak = monthly.loc[monthly["revenue"].idxmax()]
ax.annotate("Nov 2017\n(Black Friday month)", xy=(peak["month"], peak["revenue"] / 1000),
            xytext=(-110, -10), textcoords="offset points", fontsize=9, color=CORAL,
            arrowprops=dict(arrowstyle="-", color=CORAL, lw=1))
ax.set_ylim(0, 1100)
ax.set_xlabel("Month of purchase")
ax.set_ylabel("Revenue (R$ thousands)")
ax.set_title("Revenue grew about 8x in 2017, then levelled off")
subtitle(ax, "Product revenue from delivered orders, excluding freight")
footer(fig)
fig.savefig(IMG / "1_monthly_revenue.png")
plt.close(fig)

# %% Categories: ABC / Pareto
cat = q("""
SELECT category, SUM(price) AS revenue, COUNT(DISTINCT order_id) AS orders
FROM sales
GROUP BY category
ORDER BY revenue DESC
""")
cat["share"] = cat["revenue"] / cat["revenue"].sum() * 100
cat["cum_share"] = cat["share"].cumsum()
cat["abc"] = np.where(cat["cum_share"] - cat["share"] < 80, "A",
             np.where(cat["cum_share"] - cat["share"] < 95, "B", "C"))
print(cat.head(10).round(2))
print(cat["abc"].value_counts())

n_a = (cat["abc"] == "A").sum()
rank = np.arange(1, len(cat) + 1)

fig, ax = plt.subplots(figsize=(10, 4.8))
ax.plot(rank, cat["cum_share"], color=NAVY, lw=2.2)
ax.fill_between(rank, cat["cum_share"], where=rank <= n_a, color=NAVY, alpha=0.12, step=None)
ax.axhline(80, color=CORAL, lw=1, ls="--")
ax.axvline(n_a, color=CORAL, lw=1, ls="--")
ax.text(n_a + 1.5, 40, f"{n_a} of {len(cat)} categories\n= 80% of revenue", color=CORAL, fontsize=10)
top5 = ", ".join(cat["category"].head(5).str.replace("_", " "))
ax.text(len(cat), 8, f"Top 5 alone = {cat['cum_share'][4]:.0f}% of revenue:\n{top5}",
        ha="right", fontsize=8.5, color="#555555")
ax.set_xlim(0, len(cat) + 1)
ax.set_ylim(0, 102)
ax.yaxis.set_major_formatter(mtick.PercentFormatter())
ax.set_xlabel("Product categories, ranked by revenue")
ax.set_ylabel("Cumulative share of revenue")
ax.set_title("A small group of categories carries the business")
subtitle(ax, "Pareto curve of revenue across all product categories")
footer(fig)
fig.savefig(IMG / "2_category_pareto.png")
plt.close(fig)

# %% Delivery vs. review score (one row per delivered order with a review)
orders = q("""
WITH items AS (
    SELECT order_id, SUM(price) AS order_value, COUNT(*) AS n_items
    FROM order_items GROUP BY order_id
),
rev AS (
    SELECT order_id, AVG(review_score) AS score
    FROM reviews GROUP BY order_id
)
SELECT d.order_id,
       c.customer_state AS state,
       STRFTIME('%Y', d.order_purchase_timestamp) AS year,
       i.order_value,
       i.n_items,
       JULIANDAY(d.order_delivered_customer_date) - JULIANDAY(d.order_purchase_timestamp) AS delivery_days,
       JULIANDAY(DATE(d.order_delivered_customer_date))
         - JULIANDAY(DATE(d.order_estimated_delivery_date)) AS days_vs_promise,
       r.score
FROM delivered d
JOIN customers c ON c.customer_id = d.customer_id
JOIN items i     ON i.order_id = d.order_id
LEFT JOIN rev r  ON r.order_id = d.order_id
""")
orders["late"] = (orders["days_vs_promise"] > 0).astype(int)
orders["group"] = pd.cut(orders["days_vs_promise"], [-np.inf, -7, -1, 0, 7, np.inf],
                         labels=["7+ days early", "1-6 days early", "On the day", "1-7 days late", "8+ days late"])

reviewed = orders.dropna(subset=["score"]).copy()
reviewed["bad"] = (reviewed["score"] <= 2).astype(int)

by_group = reviewed.groupby("group", observed=True)["score"].agg(["count", "mean", "std"])
by_group["ci"] = 1.96 * by_group["std"] / np.sqrt(by_group["count"])
by_group["bad_pct"] = reviewed.groupby("group", observed=True)["bad"].mean() * 100
print(by_group.round(3))

fig, ax = plt.subplots(figsize=(10, 4.8))
x = np.arange(len(by_group))
colors = [NAVY] * 3 + [CORAL] * 2
ax.errorbar(x, by_group["mean"], yerr=by_group["ci"], fmt="none", ecolor="#555555", capsize=4, lw=1)
ax.scatter(x, by_group["mean"], s=90, color=colors, zorder=3)
for xi, (m, n) in enumerate(zip(by_group["mean"], by_group["count"])):
    ax.text(xi + 0.12, m, f"{m:.2f}", va="center", fontsize=10, fontweight="bold")
    ax.text(xi, 1.12, f"n = {n:,}", ha="center", fontsize=8, color=GREY)
ax.set_xticks(x, by_group.index)
ax.set_ylim(1, 5)
ax.set_xlim(-0.5, len(x) - 0.5)
ax.set_xlabel("Actual delivery compared with the date promised at checkout")
ax.set_ylabel("Average review score (1-5)")
ax.set_title("Reviews hold up until an order is late, then collapse")
subtitle(ax, "Mean review score with 95% confidence interval (intervals are narrow because n is large)")
footer(fig)
fig.savefig(IMG / "3_delivery_vs_review.png")
plt.close(fig)

# %% Delivery by state
state = (orders.groupby("state")
         .agg(orders=("order_id", "count"), delivery_days=("delivery_days", "mean"), late_pct=("late", "mean"))
         .sort_values("orders", ascending=False))
state["late_pct"] *= 100
state_rev = q("SELECT customer_state AS state, SUM(price) AS revenue FROM sales GROUP BY 1").set_index("state")
state["revenue_share"] = state_rev["revenue"] / state_rev["revenue"].sum() * 100
top10 = state.head(10)
print(top10.round(1))

fig, ax = plt.subplots(figsize=(10, 5.2))
ax.grid(axis="x")
ax.scatter(top10["delivery_days"], top10["late_pct"], s=top10["orders"] / 40,
           color=NAVY, alpha=0.75, edgecolor="white", lw=1)
for st, row in top10.iterrows():
    radius = np.sqrt(row["orders"] / 40 / np.pi)
    ax.annotate(st, (row["delivery_days"], row["late_pct"]), xytext=(radius + 4, 0), textcoords="offset points",
                ha="left", va="center", fontsize=9, color="#333333", fontweight="bold")
ax.set_xlim(6, 21)
ax.set_ylim(0, 15)
ax.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
ax.set_xlabel("Average delivery time (days from purchase)")
ax.set_ylabel("Orders delivered after the promised date")
ax.set_title("Late deliveries cluster in Rio, Bahia and Espirito Santo")
subtitle(ax, "10 states with the most orders. Bubble size = number of orders")
footer(fig)
fig.savefig(IMG / "4_states.png")
plt.close(fig)

# %% Repeat customers and payment methods
repeat = q("""
SELECT CASE WHEN n = 1 THEN '1 order' WHEN n = 2 THEN '2 orders' ELSE '3+ orders' END AS customer_group,
       COUNT(*)            AS customers,
       ROUND(AVG(spent), 2) AS avg_spent
FROM (SELECT customer_unique_id, COUNT(DISTINCT order_id) AS n, SUM(price) AS spent
      FROM sales GROUP BY customer_unique_id)
GROUP BY customer_group
""")
repeat["pct"] = (repeat["customers"] / repeat["customers"].sum() * 100).round(2)
print(repeat)

payments = q("""
SELECT payment_type,
       COUNT(DISTINCT order_id)           AS orders,
       ROUND(AVG(payment_installments), 1) AS avg_installments
FROM payments
WHERE order_id IN (SELECT order_id FROM delivered) AND payment_type <> 'not_defined'
GROUP BY payment_type
ORDER BY orders DESC
""")
print(payments)

# %% Hypothesis tests
# With ~95k orders almost everything is "significant", so effect sizes matter more than p-values.
results = []

late_scores = reviewed.loc[reviewed["late"] == 1, "score"]
ontime_scores = reviewed.loc[reviewed["late"] == 0, "score"]
u, p = stats.mannwhitneyu(late_scores, ontime_scores)
r_rb = 2 * u / (len(late_scores) * len(ontime_scores)) - 1   # rank-biserial, negative = late scores lower
results.append(["Late vs on-time review score", "Mann-Whitney U",
                f"{late_scores.mean():.2f} vs {ontime_scores.mean():.2f}", p, f"rank-biserial r = {r_rb:.2f}"])

groups = [g["score"] for _, g in reviewed.groupby("group", observed=True)]
h, p = stats.kruskal(*groups)
eps2 = (h - len(groups) + 1) / (len(reviewed) - len(groups))
results.append(["Score across the 5 delivery groups", "Kruskal-Wallis",
                "medians " + ", ".join(str(int(g.median())) for g in groups), p, f"epsilon^2 = {eps2:.3f}"])

rho, p = stats.spearmanr(reviewed["days_vs_promise"], reviewed["score"])
results.append(["Days vs promise and score", "Spearman", f"rho = {rho:.2f}", p, f"rho = {rho:.2f}"])

table = pd.crosstab(reviewed["late"], reviewed["bad"])
chi2, p, dof, _ = stats.chi2_contingency(table, correction=False)
odds = stats.contingency.odds_ratio(table.loc[[1, 0], [1, 0]].to_numpy())
ci = odds.confidence_interval()
bad_late, bad_ontime = reviewed.groupby("late")["bad"].mean()[[1, 0]] * 100
results.append(["1-2 star reviews, late vs on time", "Chi-square",
                f"{bad_late:.1f}% vs {bad_ontime:.1f}%", p,
                f"OR = {odds.statistic:.1f} ({ci.low:.1f}-{ci.high:.1f})"])

big = orders[orders["state"].isin(top10.index)]
table = pd.crosstab(big["state"], big["late"])
chi2, p, dof, _ = stats.chi2_contingency(table)
cramers_v = np.sqrt(chi2 / (table.to_numpy().sum() * (min(table.shape) - 1)))
results.append(["Late rate across top 10 states", "Chi-square",
                f"{top10['late_pct'].min():.1f}% to {top10['late_pct'].max():.1f}%", p, f"Cramer's V = {cramers_v:.2f}"])

rj = orders.loc[orders["state"] == "RJ", "late"]
sp = orders.loc[orders["state"] == "SP", "late"]
diff = rj.mean() - sp.mean()
pooled = (rj.sum() + sp.sum()) / (len(rj) + len(sp))
z = diff / np.sqrt(pooled * (1 - pooled) * (1 / len(rj) + 1 / len(sp)))
se = np.sqrt(rj.mean() * (1 - rj.mean()) / len(rj) + sp.mean() * (1 - sp.mean()) / len(sp))
results.append(["Late rate, Rio vs Sao Paulo", "Two-proportion z-test",
                f"{rj.mean():.1%} vs {sp.mean():.1%}", 2 * stats.norm.sf(abs(z)),
                f"diff = {diff:.1%} ({diff - 1.96 * se:.1%} to {diff + 1.96 * se:.1%})"])

v17 = np.log(orders.loc[orders["year"] == "2017", "order_value"])
v18 = np.log(orders.loc[orders["year"] == "2018", "order_value"])
t, p = stats.ttest_ind(v18, v17, equal_var=False)
d = (v18.mean() - v17.mean()) / np.sqrt((v17.var() + v18.var()) / 2)
results.append(["Order value, 2017 vs 2018", "Welch t-test (log)",
                f"median R$ {np.exp(v17.median()):.0f} vs {np.exp(v18.median()):.0f}", p, f"Cohen's d = {d:.2f}"])

tests = pd.DataFrame(results, columns=["question", "test", "result", "p_value", "effect_size"])
tests["p_value"] = tests["p_value"].map(lambda v: "< 0.001" if v < 0.001 else f"{v:.3f}")
print(tests.to_string(index=False))
tests.to_csv(OUT / "hypothesis_tests.csv", index=False)

# %% Logistic regression: what predicts a 1-2 star review?
X = pd.DataFrame({
    "late": reviewed["late"],
    "delivery_weeks": reviewed["delivery_days"] / 7,
    "multi_item": (reviewed["n_items"] > 1).astype(int),
    "log_order_value": np.log(reviewed["order_value"]),
})
logit = sm.Logit(reviewed["bad"], sm.add_constant(X)).fit(disp=False)
ci = logit.conf_int()
or_table = pd.DataFrame({
    "odds_ratio": np.exp(logit.params),
    "ci_low": np.exp(ci[0]),
    "ci_high": np.exp(ci[1]),
    "p_value": logit.pvalues,
}).round(3)
print(or_table)
or_table.to_csv(OUT / "logistic_regression.csv")

# %% Order-level table for a Tableau dashboard
orders.to_csv(OUT / "orders_for_tableau.csv", index=False)

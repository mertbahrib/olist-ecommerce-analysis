# Olist e-commerce analysis

Analysis of ~96k delivered orders from Olist, a Brazilian marketplace (Jan 2017 – Aug 2018). I wanted to see where the revenue comes from and what actually drives bad reviews.

Everything is in `analysis.py`: SQL (SQLite) for the data prep and aggregations, pandas/scipy/statsmodels for the tests, matplotlib for the charts.

## Revenue

![](images/1_monthly_revenue.png)

R$ 13.2M from 96,203 orders and 93,096 customers. Revenue grew about 8x during 2017 and then stayed between R$ 830k and 980k a month. Black Friday (24 Nov 2017) was the busiest day by far: 1,147 orders against an average of 160.

The growth came from order volume, not basket size. Median order value was R$ 85 in 2017 and R$ 88 in 2018 (Welch t-test on log order value, p = 0.209, d = 0.01).

## Categories

![](images/2_category_pareto.png)

18 of 74 categories make up 80% of revenue, and the top five alone make up 40%.

## Delivery and reviews

![](images/3_delivery_vs_review.png)

This was the clearest result. As long as an order arrives on or before the promised date, the average score stays around 4–4.3. Once it is late, it falls to 2.7, and to 1.7 when it is more than a week late.

| Delivery vs. promise | Orders | Mean score | 1–2 stars |
|---|---:|---:|---:|
| 7+ days early | 75,487 | 4.31 | 8.9% |
| 1–6 days early | 12,415 | 4.18 | 10.5% |
| On the day | 1,280 | 4.04 | 12.3% |
| 1–7 days late | 3,599 | 2.72 | 49.4% |
| 8+ days late | 2,779 | 1.70 | 79.2% |

Also, 79% of orders arrive at least a week early, so the delivery promises look quite conservative.

Logistic regression for a 1–2 star review (n = 95,560):

| | Odds ratio | 95% CI | p |
|---|---:|---:|---:|
| Late | 8.67 | 8.02 – 9.36 | < 0.001 |
| Delivery time (per week) | 1.29 | 1.27 – 1.32 | < 0.001 |
| More than one item in the order | 3.76 | 3.56 – 3.97 | < 0.001 |
| log(order value) | 1.04 | 1.02 – 1.06 | 0.001 |

Being late matters even after controlling for total delivery time. I didn't expect the multi-item effect; my guess is that items from different sellers arrive separately, which would be worth checking in the review texts.

## States

![](images/4_states.png)

São Paulo is 38% of revenue and has the shortest delivery time (8.7 days). Rio (12.1%), Bahia (12.2%) and Espírito Santo (10.7%) have the highest late rates among the 10 biggest states.

## Tests

The sample is large, so p-values are tiny for almost everything. I looked at effect sizes to judge what matters.

| Question | Test | Result | p | Effect size |
|---|---|---|---:|---|
| Late vs on-time score | Mann-Whitney U | 2.27 vs 4.29 | < 0.001 | rank-biserial r = −0.64 |
| Score across the 5 delivery groups | Kruskal-Wallis | medians 5, 5, 5, 3, 1 | < 0.001 | ε² = 0.105 |
| Days vs. promise and score | Spearman | ρ = −0.18 | < 0.001 | |
| 1–2 stars, late vs on time | Chi-square | 62.4% vs 9.2% | < 0.001 | OR = 16.3 (15.4 – 17.3) |
| Late rate across top 10 states | Chi-square | 4.1% – 12.2% | < 0.001 | Cramér's V = 0.12 |
| Late rate, Rio vs São Paulo | Two-proportion z | 12.1% vs 4.5% | < 0.001 | +7.6 pp (7.0 – 8.3) |
| Order value, 2017 vs 2018 | Welch t (log) | median R$ 85 vs 88 | 0.209 | d = 0.01 |

The Spearman correlation is weak because most orders are early and score about the same; the drop only shows up once an order is late, which is why the grouped comparison and the regression are more informative here.

## Other notes

- 97% of customers ordered only once. Those who came back spent 1.8–3.1x more.
- Credit card is used in 77% of orders (3.5 instalments on average), boleto in 20%.

## Takeaways

- Late delivery is the main driver of bad reviews, so fixing it in Rio, Bahia and Espírito Santo would probably help ratings the most.
- Multi-item orders need a closer look.
- Delivery promises could be shorter, but carefully, since an order that misses the promise costs a lot.
- Retention is very low; even a small improvement would add up.

This is observational data, so these are associations, not causal effects. Late orders may also differ in things the data doesn't show, like the seller or the carrier.

## Run it

Download the [Olist dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), put the CSV files in `data/`, then:

```
pip install -r requirements.txt
python analysis.py
```

Charts go to `images/`, test results and an order-level table for Tableau go to `outputs/`.

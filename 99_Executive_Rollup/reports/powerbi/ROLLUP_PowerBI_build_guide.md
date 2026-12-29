# ROLLUP Power BI build guide

`ROLLUP_Power_BI_Dashboard.pbix` is an EMPTY PLACEHOLDER - open Power BI Desktop, build the pages below from the CSV files in `data/`, and save the dashboard over the placeholder.

## Star schema
- Fact: `ROLLUP_criteria.csv` (one row per documented threshold: threshold, observed, status)
- Fact: `ROLLUP_kpis.csv` (indicator, value, note) - the same values as every other format
- Dimensions / detail: the other `ROLLUP_*.csv` tables, one per report table
- `ROLLUP_same_truth.csv` - the feed's SHA-256; show it in a card on every page

## Pages
1. Overview - KPI cards, verdict, criteria met (card) and a criteria table with a status slicer.
2. Detail - one page per table with its bar chart.


Same truth - feed SHA-256 69660659def2462196a6409d91387b58d7093a48aec8627cf32f1c0d4b9cd6ce

## SMART recommendations page
Load `ROLLUP_smart_recommendations.csv`. Table visual: id, priority, title, deadline, owner; slicers on priority and owner; a card per recommendation showing specific, measurable, achievable, relevant and time_bound. Conditional formatting on priority: High red, Medium amber, Low blue.

## Data source - show it on every page
1. **Footer on every page** - add a text box at the bottom of each page with:
   > Data: Kaggle mlg-ulb/creditcardfraud (Machine Learning Group, ULB) - 284,807 anonymised European card transactions, September 2013. Public research data, not any institution's live transactions.
2. **About the data** - on the Overview page add a text box titled *About the data* with:
   > All figures come from the FraudShield notebooks' saved results, computed on the public Kaggle card-fraud dataset. Scores are decision support for a fraud analyst, not final decisions. Anything not computed is labelled ASSUMPTION.
3. **Data page** - load `ROLLUP_data_source.csv` (table visual: item, detail) and `ROLLUP_sector_coverage.csv` (table + bar chart of company-years by sector).

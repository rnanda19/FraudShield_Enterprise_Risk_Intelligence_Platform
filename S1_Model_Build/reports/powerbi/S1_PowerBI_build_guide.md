# S1 Power BI build guide

`S1_Power_BI_Dashboard.pbix` is an EMPTY PLACEHOLDER - open Power BI Desktop, build the pages below from the CSV files in `data/`, and save the dashboard over the placeholder.

## Star schema
- Fact: `S1_criteria.csv` (one row per documented threshold: threshold, observed, status)
- Fact: `S1_kpis.csv` (indicator, value, note) - the same values as every other format
- Dimensions / detail: the other `S1_*.csv` tables, one per report table
- `S1_same_truth.csv` - the feed's SHA-256; show it in a card on every page

## Pages
1. Overview - KPI cards, verdict, criteria met (card) and a criteria table with a status slicer.
2. Detail - one page per table with its bar chart.


Same truth - feed SHA-256 02554992c032095be21f7b64dd92ae03b47be4f258994d7ff5848efa05bd4f68

## Data source - show it on every page
1. **Footer on every page** - add a text box at the bottom of each page with:
   > Data: Kaggle mlg-ulb/creditcardfraud (Machine Learning Group, ULB) - 284,807 anonymised European card transactions, September 2013. Public research data, not any institution's live transactions.
2. **About the data** - on the Overview page add a text box titled *About the data* with:
   > All figures come from the FraudShield notebooks' saved results, computed on the public Kaggle card-fraud dataset. Scores are decision support for a fraud analyst, not final decisions. Anything not computed is labelled ASSUMPTION.
3. **Data page** - load `S1_data_source.csv` (table visual: item, detail) and `S1_sector_coverage.csv` (table + bar chart of company-years by sector).

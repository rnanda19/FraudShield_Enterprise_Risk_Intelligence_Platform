# S3 Power BI build guide

`S3_Power_BI_Dashboard.pbix` is an EMPTY PLACEHOLDER - open Power BI Desktop, build the pages below from the CSV files in `data/`, and save the dashboard over the placeholder.

## Star schema
- Fact: `S3_criteria.csv` (one row per documented threshold: threshold, observed, status)
- Fact: `S3_kpis.csv` (indicator, value, note) - the same values as every other format
- Dimensions / detail: the other `S3_*.csv` tables, one per report table
- `S3_same_truth.csv` - the feed's SHA-256; show it in a card on every page

## Pages
1. Overview - KPI cards, verdict, criteria met (card) and a criteria table with a status slicer.
2. Detail - one page per table with its bar chart.


Same truth - feed SHA-256 eefde2c66b45ca336191cbc2387c92b64445568c97cf333ef03f482810d2544a

## Data source - show it on every page
1. **Footer on every page** - add a text box at the bottom of each page with:
   > Data: Kaggle mlg-ulb/creditcardfraud (Machine Learning Group, ULB) - 284,807 anonymised European card transactions, September 2013. Public research data, not any institution's live transactions.
2. **About the data** - on the Overview page add a text box titled *About the data* with:
   > All figures come from the FraudShield notebooks' saved results, computed on the public Kaggle card-fraud dataset. Scores are decision support for a fraud analyst, not final decisions. Anything not computed is labelled ASSUMPTION.
3. **Data page** - load `S3_data_source.csv` (table visual: item, detail) and `S3_sector_coverage.csv` (table + bar chart of company-years by sector).

# creditcard.csv is not committed

The raw dataset (98 MB) stays out of git: GitHub blocks files over 100 MB, and the data has its own licence.

1. Download it from Kaggle: [`mlg-ulb/creditcardfraud`](https://www.kaggle.com/datasets/mlg-ulb/creditcardfraud)
   (Machine Learning Group, Université Libre de Bruxelles).
2. Put `creditcard.csv` in this folder (`data/raw/creditcard.csv`), or point the notebooks at it with the
   `FRAUDSHIELD_DATA` environment variable.
3. Check it: exactly **284,807 rows, 492 frauds (0.172749%), 31 columns**. Notebook 01 stops with a clear message if
   the file is missing or different.

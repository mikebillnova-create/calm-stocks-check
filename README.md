# Do calm stocks stay calm?

Rank the S&P 500 stocks by how much their price moved over the past 252 trading days. Then rank the same stocks by how much they moved over the next 252, and compare.

Starting at the end of each year from 2011 to 2024:

| | Average of the 14 starts | Start at the end of 2019 |
|---|---|---|
| Calmest fifth, still in the calmest fifth a year later | 62% | 29% |
| Calmest fifth, now in the wildest two fifths | 5% | 23% |
| Wildest fifth, still in the wildest fifth a year later | 64% | 40% |
| Median largest drop in the year ahead, calmest fifth | -16% | -37% |
| Median largest drop in the year ahead, wildest fifth | -27% | -45% |

`results.csv` has 179 starts, one on the last trading day of each month from January 2011 to November 2025. Those years overlap, so they are not 179 separate tests. The average rank correlation between the past and the next 252 trading days is 0.75.

The ranking was weakest before the crash of March 2020. The twelve starts in which the fewest calm stocks stayed calm run from March 2019 to February 2020. The year after each of those starts includes the crash.

## Run it

```
pip install pandas scipy lxml requests
python calm.py --test   # checks the maths on made-up prices, no download
python calm.py          # downloads the prices once, then prints the tables
```

The test checks that stocks with a fixed volatility keep their rank, that identical stocks do not, that a stock is left out before it joined the index, and that the past ranking never uses a future price.

## How it is measured

- Volatility is the standard deviation of daily log returns, times the square root of 252.
- The rank correlation is Spearman's, which needs scipy.
- The largest drop is the deepest fall from a high to a later low within the year ahead.
- A stock counts from the day it joined the index. That leaves 279 stocks at the end of 2011 and 461 at the end of 2024.
- Prices come from Yahoo Finance and are adjusted for splits and dividends. The list of members and the dates they joined come from Wikipedia. Neither is in this repository: the script downloads them, so a later run can give slightly different numbers.

## Limit

Only stocks that are in the index today are counted. The ones that went bankrupt, were taken over or were dropped are missing, so a test with every past member could give different numbers.

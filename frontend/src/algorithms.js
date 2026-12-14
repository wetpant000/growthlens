// Plain-language explanations of how each number in GrowthLens is calculated, shown in the ⓘ tips.

export const ALGO = {
  health:
    'Nine rule-based checks, each scored 0–10, using 2 years of daily prices, company ratios from Yahoo Finance and news sentiment. ' +
    'The score is their average × 10. Checks without data are skipped. ' +
    'How it’s tested: a 9-year backtest of the six price checks across 48 large stocks found higher scores did not lead to better next-month returns, so read it as today’s condition, not a forecast.',
  prediction:
    'A LightGBM gradient-boosting model trained on about 10 years of daily data from 48 large NSE stocks. It reads 17 inputs: ' +
    'returns over 1–60 days, distance from moving averages, RSI, MACD, volatility, volume, Nifty’s trend and India VIX. ' +
    'It was tested on the most recent 12 months, which it never saw while training. The reasons are SHAP values: how much each input ' +
    'pushed this prediction. The price range comes from two quantile models (10th and 90th percentile). ' +
    'How it’s tested: accuracy and AUC on the held-out year against an “always up” baseline, and how often the 80% range actually held.',
  technicals:
    'RSI (14 days), MACD (12, 26, 9), 20/50/200-day simple moving averages and 30-day annualised volatility, all calculated from daily closing prices.',
  news:
    'Headlines from Google News for the last 14 days. FinBERT, a language model trained on financial text, labels each one positive, ' +
    'negative or neutral. Each story is matched to the first trading session after it was published, and the stock’s move that ' +
    'session is compared with Nifty 50’s. The summary is written from those numbers by fixed rules, not by a chatbot. A move on the ' +
    'same day as a story shows they happened together, not that the story caused it. ' +
    'How it will be tested: FinBERT’s labels will be compared with ~300 hand-labelled Indian headlines.',
  movers:
    'Gainers and Losers: the largest % change today among 88 large NSE stocks. Volume shockers: today’s traded volume divided by ' +
    'its 20-day average. Biggest moves: the largest change in either direction. ' +
    'How it will be tested: spot checks against NSE’s published top gainers and losers.',
  flows:
    'Net = value of shares bought − value sold in the cash market, in ₹ crore, as published by NSE for the latest trading day.',
  why:
    'Beta (from about 120 days of daily returns) says how much this stock usually moves with Nifty 50. ' +
    'Market part = beta × Nifty’s move today. Sector part = the sector index’s move minus Nifty’s. ' +
    'Company part = what is left. If the company part is bigger than 1.5× the stock’s usual daily swing, the move is flagged ' +
    'as unusual, and recent news is shown as a possible reason.',
  risk:
    'Seven warning signs often seen before pump-and-dump schemes, checked from public data: a volume spike (3× the 20-day average), ' +
    'a spike with no news, a run-up over 40% in a month, repeated near-circuit days, price far above the 200-day average, losses, ' +
    'and a small market cap. 0 signs = Low, 1–2 = Medium, 3 or more = High. A flag is a reason to look closer, not proof of wrongdoing.',
  macro:
    'Typical textbook links between global prices and Indian sectors, for example costlier crude hurts oil marketing companies, ' +
    'paint makers and airlines. Each group’s figure is the average change of its stocks today, and “as expected” means it moved ' +
    'the usual way. Moves under 0.3% in crude or the rupee are treated as too small to matter.',
  trackRecord:
    'Every 5-day forecast shown in the app is saved with its date, direction, probability and range. Once 5 trading days ' +
    'have passed, the real closing price decides whether the direction was right and whether the price stayed inside the 80% range. ' +
    'The “always up” figure is how often simply guessing “up” would have been right on the same forecasts.',
  marketNews:
    'Google News headlines from the last 2 days for each topic, labelled positive, negative or neutral by FinBERT, a language ' +
    'model trained on financial text.',
  automation:
    'Jobs that run on the server by themselves: price and volume alerts are checked every minute, past predictions are graded ' +
    'every hour and market data is refreshed every 5 minutes so pages open fast. “Update now” runs them all once.',
  performance:
    'Each bar runs from the low to the high of the period. The marker shows where today’s price sits in that range.',
}

// One explanation per Stock Health Score check
export const CHECKS = {
  Trend: 'Compares the price with its 50-day and 200-day simple moving averages (average closing price over the last 50 and 200 trading days).',
  'Momentum (RSI)': 'Relative Strength Index over 14 days (Wilder’s method): average gains vs average losses on a 0–100 scale. Above 70 is overbought, below 30 oversold.',
  MACD: 'The 12-day exponential average minus the 26-day one (MACD line), compared with its own 9-day average (signal line). Above the signal means momentum is improving.',
  Risk: 'Volatility of daily returns over 30 days, annualised (× √252 trading days), compared with Nifty 50’s volatility.',
  Volume: 'Average volume of the last 5 days ÷ the last 50 days, read together with the price direction over those 5 days.',
  'Relative strength': 'The stock’s return over about 3 months (63 trading days) minus Nifty 50’s return over the same period.',
  Valuation: 'Trailing P/E (price ÷ the last 12 months’ earnings per share) placed in rough bands. Sector comparison is not included yet.',
  'Financial health': 'Up to four pass/fail tests from Yahoo Finance data: ROE above 15%, debt below equity, earnings growing, profitable. Inspired by the Piotroski F-score.',
  'News sentiment': 'The average FinBERT score of the last 14 days’ headlines, from −1 (negative) to +1 (positive), mapped onto 0–10.',
}

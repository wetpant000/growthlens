# GrowthLens

Explainable insights for Indian stocks on NSE and BSE: a website and an Android app.
Educational and informational only, not investment advice.

- **Website:** https://growthlens-phi.vercel.app
- **Android app:** [download the latest APK](https://github.com/wetpant000/growthlens/releases/latest) (Android 7.0+)

```
backend/    Python FastAPI server: market data, Health Score, predictions, news, login
frontend/   React website; the same code becomes the Android app through Capacitor
test.py     early weekly Reliance chart experiment
```

## Features

**Market (home)**
- Every market index (Nifty 50, Sensex, Nifty Bank, India VIX, sector indices) with live intraday sparklines; tap one for its chart and member companies
- Gold, silver, Brent crude and USD/INR, with a rough rupee price per 10 g for gold and silver
- Popular stocks, top movers (gainers, losers, volume shockers, biggest moves) and sectors
- **Macro ripple**: how today's crude oil and rupee moves usually affect Indian sectors (oil marketing companies, paints, airlines, IT, pharma), and whether they did today
- FII/DII institutional flows with a buy/sell breakdown
- **Automation** card: background jobs (alerts every minute, prediction grading every hour, market data refresh every 5 minutes), their last run, and an "Update now" button

**Stock page**
- Live price, line and candle charts (1D to 5Y), performance ranges, fundamentals, company profile
- **Why did it move today?**: splits today's move into market (beta × Nifty), sector and company-specific parts, flags unusual moves and shows company news from the last 48 hours
- Latest news with FinBERT sentiment and a rule-based summary of how the news lined up with the price
- Technical insights (RSI, MACD, moving averages, volatility)
- Stock Health Score: nine explained checks, 0–100
- 5-day outlook: LightGBM direction probability, 80% price range and SHAP reasons
- **Unusual activity check**: seven pump-and-dump warning signs (volume spike, spike without news, sharp run-up, near-circuit days, far above the 200-day average, losses, small company)
- Price, volume and Health Score alerts; watchlist

**Other pages**
- **Compare**: 2–4 stocks side by side, a one-year chart rebased to 100, key ratios, Health Score and outlook
- **Predictions track record**: every forecast the app shows is saved and graded after 5 trading days, compared with always guessing "up"
- **Market news**: market, economy & RBI, global and IPO headlines from the last 2 days, with an overall sentiment bar
- **How we test**: how every algorithm is evaluated, with the measured results
- Accounts (email + password, Google sign-in, emailed login codes), notifications, weekly report card, light and dark mode

Every number has an ⓘ tip explaining how it is calculated. GrowthLens never says buy or sell.

## Run it on your computer

**1. Backend** (first time: `python3 -m venv backend/.venv && backend/.venv/bin/pip install -r backend/requirements.txt`)

```
cd backend
.venv/bin/python train_model.py          # once, and again whenever you want to retrain (a few minutes)
.venv/bin/uvicorn app.main:app --reload --port 8000
```

API docs: http://localhost:8000/docs. The first start downloads the FinBERT news model (~440 MB).

**2. Website** (first time: `cd frontend && npm install`)

```
cd frontend
npm run dev
```

Open http://localhost:5173.

## Deploy (free): Render + Neon

The backend runs on Render's free plan and stores accounts in a free Neon Postgres database.
`render.yaml` describes the service; `backend/Dockerfile.render` is a light build without FinBERT,
because the free plan has 512 MB of RAM (it uses about 210 MB). News is then shown without
positive/negative labels and the Health Score skips its news check.

1. Create a free Postgres database on neon.tech and copy its connection string.
2. On render.com: **New → Blueprint**, connect this GitHub repository, and paste the Neon string as
   `DATABASE_URL` when asked. Render builds the API and gives it an address such as `https://growthlens-api.onrender.com`.
3. Build the Android app against that address (see below).

The free plan sleeps after 15 minutes without visitors; the next request takes about a minute to wake it,
and background jobs (alerts, forecast grading) pause while it sleeps.
`backend/Dockerfile` is the full build with FinBERT for any Docker host with about 1 GB of free RAM.

Settings the backend reads: `DATABASE_URL`, `GROWTHLENS_SECRET` (signs login tokens),
`CORS_ORIGINS` (deployed website addresses, comma-separated), `GROWTHLENS_FINBERT=0` (switch FinBERT off),
`GOOGLE_CLIENT_ID` and `SMTP_*` (below).

## Optional setup: Google sign-in and emailed login codes

Both are switched off until you set these environment variables before starting the backend.

**Sign in with Google**
1. Go to Google Cloud Console → APIs & Services → Credentials → Create credentials → OAuth client ID.
2. Application type: *Web application*. Under *Authorized JavaScript origins*, add `http://localhost:5173`
   (and your real website address later).
3. Copy the Client ID and start the backend with it:
   `GOOGLE_CLIENT_ID=xxxx.apps.googleusercontent.com .venv/bin/uvicorn app.main:app --port 8000`
   The "Continue with Google" button appears on the login page automatically.

**Emailed login codes**
On your own computer without these settings, codes are printed in the backend console (for testing only).
On a deployed server without them, the "Email me a code" option is hidden.
On Render's free plan (which blocks SMTP), use Brevo: create a free account at brevo.com, verify your sender email
under Senders, create an API key under SMTP & API, and set `BREVO_API_KEY` and `EMAIL_FROM` in Render's Environment.
Elsewhere you can use SMTP instead.
For Gmail, create an *app password* (Google Account → Security → 2-Step Verification → App passwords), then set:
`SMTP_HOST=smtp.gmail.com SMTP_PORT=587 SMTP_USER=you@gmail.com SMTP_PASSWORD=<app password>`

Never commit these values to Git.

## Installable app (PWA)
`npm run build` produces an installable app: Chrome and Edge show an "Install app" button
(Account page / desktop sidebar). The service worker only runs in the production build (`npm run preview`
or a real deployment), not in `npm run dev`.

## Android app

The Android project is in `frontend/android`. Building it needs Android Studio (which brings the Android SDK).

1. A phone can't reach `localhost` on your computer. Build the app against the deployed backend
   (or, for a same-Wi-Fi demo, your computer's IP with the backend started using `--host 0.0.0.0`):
   `VITE_API_URL=https://growthlens-api.onrender.com npm run build`
2. `npx cap sync android` copies the built website into the Android project.
3. Build the APK with Java 21: `cd android && JAVA_HOME=/usr/lib/jvm/java-21-openjdk-amd64 ./gradlew assembleDebug`.
   The APK is `android/app/build/outputs/apk/debug/app-debug.apk` and installs on Android 7.0 or newer
   (allow "Install unknown apps" on the phone). Or `npx cap open android` and press Run in Android Studio.

## Data sources (all free)

| Data | Source | Notes |
|---|---|---|
| Prices, charts, company ratios | Yahoo Finance via `yfinance` | During market hours may lag the exchange by up to ~15 minutes |
| Company list for search | NSE's public equity list (EQUITY_L.csv) | Refreshed daily, cached in `backend/data/` |
| FII/DII flows | NSE website | Shown as unavailable if NSE blocks the request |
| News (company and market) | Google News RSS | Sentiment by FinBERT, running locally |
| Gold, silver, crude oil, USD/INR | Yahoo Finance | International prices in US dollars |

## The prediction model, honestly

`train_model.py` trains LightGBM on ~10 years of 48 large NSE stocks and tests it on the most recent 12 months
(1 Dec 2025 to 30 Nov 2026, 11,808 rows), which it never saw during training. Latest run (7 Dec 2026):

- Direction (up/down in 5 trading days): **47.9% accuracy, the same as always guessing "up"** (AUC 0.46).
  In other words, no real edge yet; the app says so next to every prediction.
- 80% price range: contained the real outcome **81.1%** of the time, so the range is well calibrated.

On top of this back-test, the **Predictions** page keeps a live track record: every forecast shown in the app
is stored in the `prediction_log` table and graded against the real closing price 5 trading days later.

Ideas to improve it: predict return relative to Nifty instead of raw direction, rank stocks against each other,
and add news sentiment and delivery % as features.

## Known limits

- Market open/closed status ignores exchange holidays.
- Valuation uses a rough P/E band; sector comparison is not built yet.
- BSE prices use the NSE symbol with Yahoo's `.BO` suffix, which covers most but not all BSE companies.
- The database is SQLite (one file, `backend/growthlens.db`); switch `DATABASE_URL` to PostgreSQL for deployment.
- Emailed login codes need SMTP settings (see above); without them, codes are only printed in the backend console.
- The macro ripple uses typical textbook relationships; many other things move these stocks on any day.
- Gold and silver rupee prices are rough conversions and leave out Indian import duty and GST.

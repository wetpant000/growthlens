# GrowthLens

Explainable insights for Indian stocks on NSE and BSE: a website and an Android app.
Educational and informational only, not investment advice.

```
backend/    Python FastAPI server: market data, Health Score, predictions, news, login
frontend/   React website; the same code becomes the Android app through Capacitor
test.py     early weekly Reliance chart experiment
```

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
Without these settings, codes are printed in the backend console (for testing only).
For Gmail, create an *app password* (Google Account → Security → 2-Step Verification → App passwords), then set:
`SMTP_HOST=smtp.gmail.com SMTP_PORT=587 SMTP_USER=you@gmail.com SMTP_PASSWORD=<app password>`

Never commit these values to Git.

## Installable app (PWA)
`npm run build` produces an installable app: Chrome and Edge show an "Install GrowthLens app" button
(Account page / desktop header). The service worker only runs in the production build (`npm run preview`
or a real deployment), not in `npm run dev`.

## Android app

The Android project is in `frontend/android`. Building it needs Android Studio (which brings the Android SDK).

1. A phone can't reach `localhost` on your computer. Find your computer's Wi-Fi IP address (for example `192.168.1.20`),
   start the backend with `--host 0.0.0.0`, and build the app with that address:
   `VITE_API_URL=http://192.168.1.20:8000 npm run build`
2. `npx cap sync android` copies the built website into the Android project.
3. `npx cap open android` opens Android Studio; press Run to install on a phone or emulator.

## Data sources (all free)

| Data | Source | Notes |
|---|---|---|
| Prices, charts, company ratios | Yahoo Finance via `yfinance` | During market hours may lag the exchange by up to ~15 minutes |
| Company list for search | NSE's public equity list (EQUITY_L.csv) | Refreshed daily, cached in `backend/data/` |
| FII/DII flows | NSE website | Shown as unavailable if NSE blocks the request |
| News | Google News RSS | Sentiment by FinBERT, running locally |

## The prediction model, honestly

`train_model.py` trains LightGBM on ~10 years of 47 large NSE stocks and tests it on the most recent 12 months,
which it never saw during training. Results from the first run (30 Nov 2026):

- Direction (up/down in 5 trading days): **48.6% accuracy vs 48.4% for always guessing "up"** (AUC 0.49).
  In other words, no real edge yet; the app says so next to every prediction.
- 80% price range: contained the real outcome **81.6%** of the time, so the range is well calibrated.

Ideas to improve it: predict return relative to Nifty instead of raw direction, rank stocks against each other,
and add news sentiment and delivery % as features.

## Known limits

- Market open/closed status ignores exchange holidays.
- Valuation uses a rough P/E band; sector comparison is not built yet.
- BSE prices use the NSE symbol with Yahoo's `.BO` suffix, which covers most but not all BSE companies.
- The database is SQLite (one file, `backend/growthlens.db`); switch `DATABASE_URL` to PostgreSQL for deployment.
- Email OTP is not built yet (it needs an email account to send from).

# Elo Board

Tabs: **Results** · NFL · NBA · NCAAF · NCAAB · NHL · **Bet Log**

| Sport | Rating source | Prediction |
|---|---|---|
| NFL | nfelo "Value" (pts vs. avg) | spread = rating diff + 1.5 home (0 neutral) |
| NBA | ESPN BPI | spread = BPI diff + 2.0 home |
| NCAAF | Sagarin PREDICTOR | spread = rating diff + Sagarin's posted home advantage |
| NCAAB | Barttorvik AdjEM × game tempo | spread = efficiency diff × avg tempo / 100 + 3.0 home |
| NHL | MoneyPuck power score | win % via log5 + home-ice bump → moneyline |

- Lines come from ESPN's free odds feed (its sportsbook partner) and refresh every 15 minutes.
- **Gold:** the model's cover or win probability beats the price's break-even by 3% or more.
- **⚠ Injury flag:** the market is far from the model, so the line probably knows about news the ratings don't. Flagged games are never bet, and ESPN's injury list for both teams is shown. The thresholds are NFL 5 pts, NBA 6, NCAAF 10, NCAAB 7, NHL 15% win probability.
- **Locks:** at 9:00 ET, flat 1u per bet, never changed afterward.
  - NBA, NCAAB and NHL lock that day's games.
  - NFL locks the whole week on Tuesday.
  - NCAAF locks the week at the first 9am run.
- **CLV:** the last line before tip-off is the closing line. CLV is the closing price's win probability for our side, adjusted to our number if the line moved, minus our locked price's break-even.
- **Backup ratings:** if Barttorvik or Sagarin can't be reached, or a team can't be matched, that game falls back to ESPN's college BPI/FPI.

## Setup

No API key is needed.

1. Create a public GitHub repo named `elo-board`. Upload `elo/`, `docs/`, `.github/`, `requirements.txt` and `README.md`. Skip the `data` folder.
2. Settings → Actions → General → Workflow permissions → **Read and write**.
3. Settings → Pages → Deploy from a branch → **main** / **/docs**.
4. Add `elo-board` to the fine-grained token that your cron job uses (Actions: Read and write).
5. On cron-job.org, duplicate the Prop Board job and change `prop-board` to `elo-board` in the URL.
6. Actions → update → Run workflow. The site is at `https://<you>.github.io/elo-board/`.

## Settings

All settings are in `elo/config.py`: the gold cutoff, home-field values, injury-flag gaps and lock days.

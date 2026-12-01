"""Elo Board settings."""
import os

EDGE_THRESHOLD = 0.03      # gold = model win/cover probability minus price break-even >= 3%
LOCK_HOUR = 9              # 9:00 ET
SLATE_ROLLOVER_HOUR = 6    # before 6am ET the board shows last night's slate
RATINGS_REFRESH_HOUR = 7   # ratings re-pulled once a day at the first run after 7am ET
MIN_ODDS, MAX_ODDS = -300, 300
UNIT = 1.0

# Per sport:
#   hfa       = home edge in points (spread sports) / home logit bump (NHL); 0 at neutral sites
#   sigma     = SD of final margin vs. prediction, used to turn a point edge into a cover probability
#   flag      = model vs. market gap (points, or win-prob for NHL) that suggests injury/news -> no bet
#   lock      = "daily" (that day's games) or "weekly" (whole ESPN week, first run >= 9am on allowed days)
SPORTS = {
    "nfl":   {"label": "NFL",   "path": "football/nfl", "kind": "spread", "hfa": 1.5, "sigma": 13.5,
              "flag": 5.0, "lock": "weekly", "lock_days": [1, 2, 3, 4, 5, 6], "groups": None,
              "source": "nfelo"},
    "nba":   {"label": "NBA",   "path": "basketball/nba", "kind": "spread", "hfa": 2.0, "sigma": 12.0,
              "flag": 6.0, "lock": "daily", "groups": None, "source": "ESPN BPI"},
    "ncaaf": {"label": "NCAAF", "path": "football/college-football", "kind": "spread", "hfa": 2.5,
              "sigma": 15.0, "flag": 10.0, "lock": "weekly", "lock_days": [0, 1, 2, 3, 4, 5, 6],
              "groups": 80, "source": "Sagarin"},
    "ncaab": {"label": "NCAAB", "path": "basketball/mens-college-basketball", "kind": "spread",
              "hfa": 3.0, "sigma": 10.5, "flag": 7.0, "lock": "daily", "groups": 50,
              "source": "Barttorvik"},
    "nhl":   {"label": "NHL",   "path": "hockey/nhl", "kind": "ml", "hfa": 0.17, "flag": 0.15,
              "lock": "daily", "groups": None, "source": "MoneyPuck"},
}
ORDER = ["nfl", "nba", "ncaaf", "ncaab", "nhl"]
INJURY_LEAGUES = {"nfl", "nba", "nhl"}  # ESPN publishes league-wide injury reports for these

# Key-player filter: at lock, skip a bet if one of OUR side's key players (ESPN team stat leaders)
# is listed with one of these statuses - the ratings don't know, the market does.
KEY_PLAYER_FILTER = True
KEY_STATUSES = ("out", "doubtful", "questionable", "day-to-day", "injured reserve")

# Bets removed from results (kept in the lock files for the record)
VOID_BETS = {
    "nba|401910066": "SA -13.5 @ MIL (Nov 30) - Wembanyama late scratch; the key-player filter would have skipped it",
}

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
DOCS = os.path.join(ROOT, "docs")

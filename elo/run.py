"""Entry point - run every 15 minutes."""
import os
import sys
import traceback
from datetime import datetime, timedelta

from . import bets, config as C, espn, ratings, site
from .model import predict, value
from .util import load, now_et, save, to_et, ymd

STATE = os.path.join(C.DATA, "state.json")


def log(*a):
    print(f"[{now_et().strftime('%H:%M:%S')}]", *a, flush=True)


def slate_date(now):
    return ymd(now - timedelta(days=1)) if now.hour < C.SLATE_ROLLOVER_HOUR else ymd(now)


def board_rows(sport, games, R, inj):
    rows = []
    for g in games:
        pred = predict(sport, g, R)
        val = value(sport, g, pred)
        row = {k: g[k] for k in ("id", "start_et", "state", "completed", "detail", "neutral", "home", "away", "odds")}
        row.update({k: v for k, v in pred.items()})
        row.update(val)
        if g["state"] != "pre":
            row["gold"] = False  # value only matters before the game starts
        if val.get("flag"):
            row["injuries"] = {side: [espn.fmt_injury(p) for p in inj.get(g[side]["display"], [])]
                               for side in ("away", "home")}
        # key players (team stat leaders) not certain to play
        key = {}
        for side in ("away", "home"):
            leaders = set(g[side].get("leaders") or [])
            key[side] = [espn.fmt_injury(p) for p in inj.get(g[side]["display"], []) if p["name"] in leaders]
        row["key_injuries"] = key
        if C.KEY_PLAYER_FILTER and row.get("best") and key.get(row["best"]) and row["gold"]:
            row["gold"] = False
            row["key_skip"] = True
        rows.append(row)
    rows.sort(key=lambda r: (r["start_et"] or "", r["id"]))
    return rows


def lock_key(sport, sb, slate, now):
    cfg = C.SPORTS[sport]
    if now.hour < C.LOCK_HOUR:
        return None
    if cfg["lock"] == "daily":
        return slate if slate == ymd(now) else None
    if sb.get("week") is None or now.weekday() not in cfg["lock_days"]:
        return None
    return f"{sb.get('season')}-{sb.get('season_type')}-w{sb.get('week')}"


def main():
    now = now_et()
    slate = slate_date(now)
    state = load(STATE, {})
    boards, meta = {}, {}
    sb_cache = {}

    def games_on(sport, date):
        key = (sport, date)
        if key not in sb_cache:
            sb_cache[key] = {g["id"]: g for g in espn.scoreboard(sport, date=date)["games"]}
        return sb_cache[key]

    for sport in C.ORDER:
        cfg = C.SPORTS[sport]
        R = ratings.refresh(sport, now) if ratings.needs_refresh(sport, now) else load(ratings.path(sport))
        sb = espn.scoreboard(sport, date=slate) if cfg["lock"] == "daily" else espn.scoreboard(sport)
        inj = espn.injuries(sport)
        rows = board_rows(sport, sb["games"], R, inj)
        boards[sport] = rows
        meta[sport] = {"ratings_source": (R or {}).get("source"), "ratings_date": (R or {}).get("date"),
                       "week": sb.get("week"), "games": len(rows), "gold": sum(r["gold"] for r in rows),
                       "flags": sum(bool(r.get("flag")) for r in rows)}
        key = lock_key(sport, sb, slate, now)
        if key and not os.path.exists(bets.lock_path(sport, key)) and rows:
            locked = bets.write_lock(sport, key, rows, now)
            log(f"{sport}: locked {len(locked)} bets ({key})")
        meta[sport]["lock_key"] = key

        # closing lines + grading for every lock of this sport that isn't finished
        bets.rescore_closes(sport)
        sb_ids = {g["id"]: g for g in sb["games"]}
        grades = load(os.path.join(bets.GRADES, f"{sport}.json"), {})
        open_bets = [b for b in bets.all_bets() if b["sport"] == sport and b["id"] not in grades]
        lookup = dict(sb_ids)
        for b in open_bets:
            if str(b["game"]) not in lookup:
                st = to_et(b["start_et"])
                if st and st > now + timedelta(hours=1):
                    continue
                lookup.update(games_on(sport, b["date"]))
        if open_bets:
            bets.update_closes(sport, open_bets, lookup)
            bets.grade(sport, open_bets, lookup)
        log(f"{sport}: {len(rows)} games, {meta[sport]['gold']} gold, {meta[sport]['flags']} flagged"
            f" ({meta[sport]['ratings_source']})")

    # lock-time annotation for the board
    for sport in C.ORDER:
        locked = {b["game"]: b for b in bets.all_bets() if b["sport"] == sport}
        grades = load(os.path.join(bets.GRADES, f"{sport}.json"), {})
        for r in boards[sport]:
            b = locked.get(r["id"])
            if b:
                r["lock"] = {"side": b["side"], "line": b["line"], "price": b["price"],
                             "result": grades.get(b["id"], {}).get("result", "pending")}
    state["last_run"] = now.isoformat()
    save(STATE, state)
    site.build(now, slate, boards, meta)
    log("done")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        sys.exit(1)

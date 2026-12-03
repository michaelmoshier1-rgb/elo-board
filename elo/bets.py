"""Locks (write-once), closing lines + CLV, grading (write-once)."""
import glob
import os

from . import config as C
from .util import am_to_dec, am_to_prob, load, norm_cdf, norm_ppf, now_et, save, to_et

LOCKS = os.path.join(C.DATA, "locks")
CLOSES = os.path.join(C.DATA, "closes")
GRADES = os.path.join(C.DATA, "grades")


def lock_path(sport, key):
    return os.path.join(LOCKS, sport, f"{key}.json")


def write_lock(sport, key, rows, now):
    path = lock_path(sport, key)
    if os.path.exists(path):
        return load(path)["bets"]
    bets = []
    for r in rows:
        if not r["gold"] or r["state"] != "pre":
            continue
        st = to_et(r["start_et"])
        if st and st <= now:
            continue
        s = r["sides"][r["best"]]
        team = r["home"] if r["best"] == "home" else r["away"]
        opp = r["away"] if r["best"] == "home" else r["home"]
        bets.append({
            "id": f"{sport}|{r['id']}", "sport": sport, "lock_key": key, "game": r["id"],
            "date": to_et(r["start_et"]).strftime("%Y-%m-%d"), "start_et": r["start_et"],
            "matchup": f"{r['away']['abbr']} @ {r['home']['abbr']}", "side": r["best"],
            "team": team["abbr"], "team_name": team["display"], "opp": opp["abbr"],
            "kind": C.SPORTS[sport]["kind"], "line": s["line"], "price": s["price"],
            "p_model": round(s["p"], 4), "edge": round(s["edge"], 4),
            "model_line": r.get("model_line_home") if r["best"] == "home" else
            (-r["model_line_home"] if r.get("model_line_home") is not None else None),
            "units": C.UNIT, "locked_at": now.isoformat(),
        })
    save(path, {"sport": sport, "key": key, "locked_at": now.isoformat(), "bets": bets})
    return bets


def all_bets():
    out = []
    for path in sorted(glob.glob(os.path.join(LOCKS, "*", "*.json"))):
        out.extend((load(path) or {}).get("bets", []))
    return out


def _side_odds(bet, odds):
    s, o = bet["side"], ("away" if bet["side"] == "home" else "home")
    if bet["kind"] == "ml":
        return None, odds.get(f"ml_{s}"), odds.get(f"ml_{o}")
    return odds.get(f"sp_{s}"), odds.get(f"sp_{s}_price") or -110, odds.get(f"sp_{o}_price") or -110


CLV_VERSION = 2   # v2: closing probability is no-vig (fair), so an unchanged line shows the vig we paid


def clv(bet, close):
    line_c, pc, po = close["line"], close["price"], close["other"]
    if pc is None or po is None:
        return None
    a, b_ = am_to_prob(pc), am_to_prob(po)
    q = a / (a + b_)     # closing no-vig (fair) probability of our side
    move = None
    if bet["kind"] == "spread":
        if line_c is None:
            return None
        sig = C.SPORTS[bet["sport"]]["sigma"]
        move = bet["line"] - line_c                     # + = we got a better number than the close
        q = norm_cdf(norm_ppf(q) + move / sig)            # close probability moved onto our number
    be = am_to_prob(bet["price"])
    return {"q_close": round(q, 4), "clv": round(q - be, 4), "line_move": move,
            "clv_ev": round(q * (am_to_dec(bet["price"]) - 1) - (1 - q), 4), "clv_v": CLV_VERSION}


def rescore_closes(sport):
    """One-time pass over every stored close (graded bets too): recompute CLV on the current basis."""
    path = os.path.join(CLOSES, f"{sport}.json")
    closes = load(path, {})
    by_id = {b["id"]: b for b in all_bets() if b["sport"] == sport}
    changed = False
    for bid, cur in closes.items():
        if cur.get("clv_v") == CLV_VERSION or bid not in by_id:
            continue
        c = clv(by_id[bid], cur)
        if c:
            closes[bid] = dict(cur, **c)
            changed = True
    if changed:
        save(path, closes)


def update_closes(sport, bets, games_by_id):
    path = os.path.join(CLOSES, f"{sport}.json")
    closes = load(path, {})
    changed = False
    for b in bets:
        cur = closes.get(b["id"])
        if cur and cur.get("final"):
            if cur.get("clv_v") != CLV_VERSION:       # one-time: re-score old closes on the no-vig basis
                c = clv(b, cur)
                if c:
                    closes[b["id"]] = dict(cur, **c)
                    changed = True
            continue
        g = games_by_id.get(str(b["game"]))
        if not g:
            continue
        if g["state"] != "pre" and cur:
            # game has started: the last pre-game snapshot (<= 15 min before start) is the close
            closes[b["id"]] = dict(cur, final=True)
            changed = True
            continue
        if not g.get("odds"):
            continue
        line, price, other = _side_odds(b, g["odds"])
        if price is None:
            continue
        rec = {"line": line, "price": price, "other": other, "final": g["state"] != "pre"}
        c = clv(b, rec)
        if c:
            rec.update(c)
        if rec != cur:
            closes[b["id"]] = rec
            changed = True
    if changed:
        save(path, closes)
    return closes


def grade(sport, bets, games_by_id):
    path = os.path.join(GRADES, f"{sport}.json")
    grades = load(path, {})
    changed = False
    for b in bets:
        if b["id"] in grades:
            continue
        g = games_by_id.get(str(b["game"]))
        if not g or not g["completed"]:
            continue
        hs, as_ = g["home"]["score"], g["away"]["score"]
        if hs is None or as_ is None:
            continue
        diff = (hs - as_) if b["side"] == "home" else (as_ - hs)
        if b["kind"] == "ml":
            res = "win" if diff > 0 else "loss"
        else:
            m = diff + b["line"]
            res = "push" if m == 0 else ("win" if m > 0 else "loss")
        profit = {"win": round(b["units"] * (am_to_dec(b["price"]) - 1), 4), "loss": -b["units"], "push": 0.0}[res]
        grades[b["id"]] = {"result": res, "profit": profit,
                           "final": f"{g['away']['abbr']} {int(as_)} - {g['home']['abbr']} {int(hs)}",
                           "graded_at": now_et().isoformat(timespec="minutes")}
        changed = True
    if changed:
        save(path, grades)
    return grades

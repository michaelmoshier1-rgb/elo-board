"""Ratings -> predicted spread / win probability -> value vs. the market."""
from . import config as C
from .util import am_to_dec, am_to_prob, devig, inv_logit, logit, norm_cdf, prob_to_am


def _rating(sport, tid, R):
    """Returns (value, tempo, source_key) for a team id."""
    if tid in R.get("ratings", {}):
        return R["ratings"][tid], R.get("tempo", {}).get(tid), "primary"
    if tid in R.get("fallback", {}):
        return R["fallback"][tid], None, "fallback"
    return None, None, None


def predict(sport, g, R):
    cfg = C.SPORTS[sport]
    h, a = g["home"]["id"], g["away"]["id"]
    rh, th, sh = _rating(sport, h, R or {})
    ra, ta, sa = _rating(sport, a, R or {})
    out = {"rating_home": rh, "rating_away": ra, "model": None}
    if rh is None or ra is None:
        out["note"] = "No rating for " + (g["home"]["abbr"] if rh is None else g["away"]["abbr"])
        return out
    if sh != sa:  # one team only in the fallback set: use the fallback for both if possible
        fb = R.get("fallback", {})
        if h in fb and a in fb:
            rh, ra, th, ta, sh = fb[h], fb[a], None, None, "fallback"
        else:
            out["note"] = "Ratings on different scales"
            return out
    out["rating_home"], out["rating_away"] = rh, ra
    out["rating_src"] = R.get("source") if sh == "primary" else "ESPN fallback"
    if cfg["kind"] == "ml":
        p = rh * (1 - ra) / (rh * (1 - ra) + ra * (1 - rh))          # log5: chance home beats away, neutral
        p_home = p if g["neutral"] else inv_logit(logit(p) + cfg["hfa"])
        out.update(model="ml", p_home=p_home, model_ml_home=prob_to_am(p_home), model_ml_away=prob_to_am(1 - p_home))
        return out
    if sport == "ncaab" and sh == "primary" and th and ta:
        diff = (rh - ra) * (th + ta) / 200.0                          # AdjEM per 100 poss -> points at game tempo
    else:
        diff = rh - ra
    hfa = 0.0 if g["neutral"] else (R.get("hfa") if sport == "ncaaf" and sh == "primary" and R.get("hfa")
                                    else cfg["hfa"])
    margin = diff + hfa
    out.update(model="spread", margin=margin, model_line_home=round(-margin, 1), hfa_used=hfa)
    return out


def value(sport, g, pred):
    """Adds market comparison, edges, injury flag and gold to a prediction."""
    cfg = C.SPORTS[sport]
    o = g.get("odds") or {}
    res = {"sides": {}, "gold": False, "flag": False, "best": None}
    if not pred.get("model"):
        return res
    if cfg["kind"] == "ml":
        mh, ma = o.get("ml_home"), o.get("ml_away")
        if mh is None or ma is None:
            return res
        q_home, _ = devig(am_to_prob(mh), am_to_prob(ma))
        res["market_p_home"] = q_home
        res["gap"] = pred["p_home"] - q_home
        res["flag"] = abs(res["gap"]) > cfg["flag"]
        for side, price, p in (("home", mh, pred["p_home"]), ("away", ma, 1 - pred["p_home"])):
            be = am_to_prob(price)
            res["sides"][side] = {"price": price, "line": None, "p": p, "be": be, "edge": p - be,
                                  "ev": p * (am_to_dec(price) - 1) - (1 - p)}
    else:
        sh = o.get("sp_home")
        if sh is None:
            return res
        sig = cfg["sigma"]
        p_home = norm_cdf((pred["margin"] + sh) / sig)
        res["gap"] = pred["margin"] + sh   # points the model disagrees with the market (home perspective)
        res["flag"] = abs(res["gap"]) > cfg["flag"]
        for side, line, price, p in (("home", sh, o.get("sp_home_price") or -110, p_home),
                                     ("away", -sh, o.get("sp_away_price") or -110, 1 - p_home)):
            be = am_to_prob(price)
            res["sides"][side] = {"price": price, "line": line, "p": p, "be": be, "edge": p - be,
                                  "ev": p * (am_to_dec(price) - 1) - (1 - p)}
    best = max(res["sides"], key=lambda s: res["sides"][s]["edge"])
    b = res["sides"][best]
    res["best"] = best
    res["gold"] = (b["edge"] >= C.EDGE_THRESHOLD and C.MIN_ODDS <= b["price"] <= C.MAX_ODDS
                   and not res["flag"])
    return res

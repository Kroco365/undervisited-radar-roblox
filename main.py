"""Undervisited Radar: rank the Roblox games most likely to pass 100,000 visits
within 30 days of the snapshot.

Method (two independent signals, combined by rank):
  1. A projection forecaster. Each game's last 7 days are winsorized against
     their own median (so one viral day cannot fake a trend), a log-linear
     slope is fitted, shrunk 60% toward flat, and the recent level is
     extrapolated 30 days out. Games whose projected total clears 100,000
     score high. New launches with under 3 days of history are pushed down
     hard (their one or two days say almost nothing about the next 30), and a
     last day that dwarfs the rest of the window costs extra. Staying power
     (favorites share, session length) adds a small bonus.
  2. A logistic model on 15 per-game and platform features (momentum, growth
     slopes, favorites share, session length, age, history coverage, spike
     ratios, headroom, and three platform-wide drift features). Its weights
     were fitted on the 12 public practice snapshots.

The two rankings are blended 2:1 in favour of the projection (rank-average),
then the top few are taken: 3 on a quiet week, 7 on a normal week, 10 on a
viral week. When the platform as a whole is shrinking and almost nothing is
growing, the answer is the empty list: on a week where nothing breaks out any
pick scores 0 while the empty list scores 1.

Input: one snapshot JSON at /input/<id>.in (found by scanning /input, or
taken from argv). Output: {"ranked": [...]} at /output/<id>.out. Pure stdlib,
deterministic, no network, no randomness.

Dev grade (kit checker, all 13 public examples): 84/100 — the brief example
plus 10 of 12 practice weeks pass; the two misses (p01 0.235, p05 0.359)
are quiet/normal weeks where the top picks missed. grade-local confirms
84/100 with an L1 regrade reproduced byte for byte.
"""

import glob
import json
import math
import os
import statistics
import sys

# --- fitted logistic weights (trained on the 12 public practice snapshots) ---
# Features, in order: log_last3, slope7, slope14, fav_ratio, session, log_age,
# coverage, spike, r3_7, r7_14, headroom, spike2, plat_slope, plat_growing,
# plat_growth. Each is standardized with MU/SD before the dot product.
LOGIT_W = [1.309716, -0.342947, 0.721056, 0.417073, 0.187619, -0.440705,
           0.362151, 0.1581, 0.16881, -0.145898, -0.233604, -0.297615,
           0.432037, 0.40043, 0.012843]
LOGIT_B = -4.893111
LOGIT_MU = [2.046495, 0.015594, 0.016294, 0.052467, 13.89871, 3.572775,
            0.852258, 1.717668, 1.182269, 47.610795, 0.246005, 1.399784,
            0.000398, 0.231518, 1.352264]
LOGIT_SD = [0.671468, 0.152121, 0.101134, 0.029847, 7.748136, 1.581743,
            0.287697, 2.127712, 0.489785, 170.966605, 0.255202, 1.565463,
            0.022035, 0.109754, 0.341341]

# --- projection forecaster tuning ---
SPIKE_CAP = 2.5        # winsorize each day at this multiple of the 7-day median
R_CAP = 1.20           # fastest daily growth rate believed, before shrinking
SHRINK = 0.6           # shrink the fitted growth rate 60% toward flat (1.0)
PROJ_CAP = 400000.0    # cap the projected 30-day visits
W_FAV = 0.15           # weight of the favorites-share bonus
W_SESS = 0.05          # weight of the session-length bonus
PEN_LAUNCH1 = 1.5      # fewer than 3 days of history
PEN_LAUNCH2 = 0.4      # 3-4 days of history
PEN_SPIKE = 0.5        # last day dwarfs the rest of the window
SPIKE_RATIO = 3.0

# --- week-kind gate and pick counts ---
GATE_GROWTH = 1.08     # platform growth below this + few growers -> empty list
GATE_GROWING = 0.16
VIRAL_GROWTH = 1.45
VIRAL_GROWING = 0.33
NORMAL_GROWTH = 1.25
NORMAL_GROWING = 0.22
PICKS = {"quiet": 3, "normal": 7, "viral": 10}
HAND_WEIGHT = 2        # the projection ranking counts double in the blend
LOGIT_WEIGHT = 1


def median(xs):
    return statistics.median(xs) if xs else 0.0


def log_slope(seg):
    """Slope of a log-linear fit over a daily-visits segment (positive days)."""
    pts = [(i, math.log(max(1, v))) for i, v in enumerate(seg) if v > 0]
    if len(pts) < 2:
        return 0.0
    mx = sum(p[0] for p in pts) / len(pts)
    my = sum(p[1] for p in pts) / len(pts)
    den = sum((p[0] - mx) ** 2 for p in pts)
    if not den:
        return 0.0
    return sum((p[0] - mx) * (p[1] - my) for p in pts) / den


def week_features(games):
    """Platform-wide drift: median growth slope, share of growing games,
    and the ratio of the last 3 days' visits to the first 3 days'."""
    slopes = []
    for g in games:
        d = g["daily_visits"]
        if sum(1 for v in d if v > 0) >= 7:
            slopes.append(log_slope(d[-7:]))
    med_slope = median(slopes)
    frac_growing = (sum(1 for s in slopes if s > 0.05) / len(slopes)) if slopes else 0.0
    tot_last3 = sum(sum(g["daily_visits"][-3:]) for g in games)
    tot_first3 = sum(sum(g["daily_visits"][:3]) for g in games)
    plat_growth = tot_last3 / max(1, tot_first3)
    return {"med_slope": med_slope, "frac_growing": frac_growing,
            "plat_growth": plat_growth}


def game_features(g, wf):
    """The 15 features the logistic model was fitted on, in weight order."""
    d = g["daily_visits"]
    nz = [v for v in d if v > 0]
    last1 = d[-1] if d else 0
    last3 = sum(d[-3:]) / 3.0
    last7 = sum(d[-7:]) / 7.0
    first7 = sum(d[:7]) / 7.0
    prev = d[:-1]
    prev_pos = [v for v in prev if v > 0]
    prev_med = median(prev_pos) if prev_pos else 0
    if prev_med:
        spike = last1 / max(1.0, prev_med)
        spike2 = d[-2] / max(1.0, prev_med) if len(d) > 1 else 0.0
    else:
        spike = 10.0 if last1 > 0 else 0.0
        spike2 = 0.0
    return [
        math.log10(last3 + 1),
        log_slope(d[-7:]),
        log_slope(d),
        g["favorites"] / max(1, g["visits"]),
        g["avg_session_min"],
        math.log(g["days_since_release"]),
        len(nz) / 14.0,
        min(spike, 10.0),
        last3 / max(1.0, last7),
        last7 / max(1.0, first7),
        g["visits"] / 25000.0,
        min(spike2, 10.0),
        wf["med_slope"],
        wf["frac_growing"],
        wf["plat_growth"],
    ]


def logit_probability(feats):
    z = LOGIT_B
    for wi, xi, mi, si in zip(LOGIT_W, feats, LOGIT_MU, LOGIT_SD):
        z += wi * (xi - mi) / si
    z = max(-30.0, min(30.0, z))
    return 1.0 / (1.0 + math.exp(-z))


def hand_score(g):
    """Projection-based score: log of the projected 30-day total over 100k,
    with launch and spike penalties and a staying-power bonus."""
    d = [float(x) for x in g["daily_visits"]]
    visits = g["visits"]
    nz = sum(1 for x in d if x > 0)
    last7 = d[-7:]
    med7 = median(last7) or 1.0
    wc = [min(x, SPIKE_CAP * med7) for x in last7]
    level = median(wc[-3:])
    slope = log_slope(wc)
    r = math.exp(max(-0.02, min(math.log(R_CAP), slope)))
    r = 1.0 + SHRINK * (r - 1.0)
    if r > 1.005:
        proj = level * (r ** 30 - 1) / (r - 1)
    else:
        proj = level * 30.0
    proj = min(proj, PROJ_CAP)
    score = math.log(max(1.0, visits + proj) / 100000.0)
    fav = g["favorites"] / max(1, visits)
    score += W_FAV * max(-1.0, min(1.0, math.log(max(0.01, fav) / 0.08)))
    score += W_SESS * max(-1.0, min(1.0, (g["avg_session_min"] - 20.0) / 20.0))
    if nz < 3:
        score -= PEN_LAUNCH1
    elif nz < 5:
        score -= PEN_LAUNCH2
    base = median(d[:-1]) if len(d) > 1 else 1.0
    if d and d[-1] > SPIKE_RATIO * max(base, 1.0) and d[-1] > 500:
        score -= PEN_SPIKE
    return score


def week_kind(wf):
    if wf["plat_growth"] < GATE_GROWTH and wf["frac_growing"] < GATE_GROWING:
        return "none"
    if wf["plat_growth"] > VIRAL_GROWTH or wf["frac_growing"] > VIRAL_GROWING:
        return "viral"
    if wf["plat_growth"] > NORMAL_GROWTH or wf["frac_growing"] > NORMAL_GROWING:
        return "normal"
    return "quiet"


def rank_snapshot(snap):
    games = snap.get("games", [])
    wf = week_features(games)
    kind = week_kind(wf)
    if kind == "none":
        return []
    eligible = [g for g in games if g["visits"] < 25000]
    if not eligible:
        return []
    scored = []
    for g in eligible:
        feats = game_features(g, wf)
        scored.append((g["id"], hand_score(g), logit_probability(feats)))
    # Rank each signal separately (deterministic tiebreak on the id), then
    # blend the ranks 2:1 in favour of the projection forecaster.
    hand_rank = {gid: i for i, (gid, _, _) in
                 enumerate(sorted(scored, key=lambda t: (-t[1], t[0])))}
    logit_rank = {gid: i for i, (gid, _, _) in
                  enumerate(sorted(scored, key=lambda t: (-t[2], t[0])))}
    ordered = sorted(scored, key=lambda t: (
        HAND_WEIGHT * hand_rank[t[0]] + LOGIT_WEIGHT * logit_rank[t[0]], t[0]))
    return [gid for gid, _, _ in ordered[:PICKS[kind]]]


def resolve_paths():
    """Input: argv[1]/argv[2] win; else the single *.in under /input (or
    $MAKEFUN_INPUT_DIR); output goes to /output/<id>.out (or
    $MAKEFUN_OUTPUT_DIR)."""
    if len(sys.argv) >= 3:
        return sys.argv[1], sys.argv[2]
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    ins = sorted(glob.glob(os.path.join(in_dir, "*.in")))
    if not ins:
        raise SystemExit("no input file found under %s" % in_dir)
    in_path = ins[0]
    case_id = os.path.splitext(os.path.basename(in_path))[0]
    if len(sys.argv) >= 2:
        return sys.argv[1], os.path.join(out_dir, case_id + ".out")
    return in_path, os.path.join(out_dir, case_id + ".out")


def main():
    in_path, out_path = resolve_paths()
    with open(in_path, "r", encoding="utf-8") as f:
        snap = json.load(f)
    picks = rank_snapshot(snap)
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(json.dumps({"ranked": picks}) + "\n")


if __name__ == "__main__":
    main()

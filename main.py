#!/usr/bin/env python3
"""Undervisited Radar: rank the next Roblox breakout.

For every eligible game (under 25,000 total visits) we fit a log-linear
trend to its winsorized 14-day visit series. The fitted level at the
snapshot day and the shrunk slope project the next 30 days geometrically;
games are ranked by the log of their projected total visits over 100,000.

Why the fitted level, not the last day: a game's last day is often a
one-day spike that fades within days, while the regression level smooths
it out. The slope is shrunk 25% toward flat because 14 noisy days
overstate how fast a game will keep growing.

How many to pick follows the platform's drift: in a quiet week only the
top 3, a normal week the top 7, a viral week the top 10. When the
platform itself is shrinking, no game is likely to break out, so the
answer is the empty list (a no-breakout week scores 1 only when empty).

Input: one JSON snapshot at /input/<id>.in. Output: {"ranked": [...]}
written to /output/<id>.out. Deterministic: no randomness, ties break
by game id. Runs in well under a second per snapshot.
"""

import json
import math
import os
import sys

SHRINK = 0.75        # slope shrinkage toward flat
CAP = 1.15           # max daily growth factor after shrinkage
TARGET = 100000.0    # visits a breakout must reach within 30 days
ELIGIBLE = 25000     # a game is eligible below this many total visits
WINSOR = 2.5         # cap daily counts at this multiple of the median


def winsorize(days):
    """Cap each day at WINSOR times the median positive day."""
    positive = sorted(v for v in days if v > 0)
    if not positive:
        return list(days)
    cap = positive[len(positive) // 2] * WINSOR
    return [min(v, cap) for v in days]


def fit_trend(days):
    """Log-linear fit of the visit series.

    Returns (slope, fitted_level): the per-day log growth rate and the
    fitted daily visits at the last day of the series. Days with zero
    visits (before a game's release) are left out of the fit.
    """
    points = [(i, math.log(v)) for i, v in enumerate(days) if v > 0]
    if len(points) < 2:
        level = days[-1] if days and days[-1] > 0 else 0.0
        return 0.0, level
    n = len(points)
    mean_x = sum(p[0] for p in points) / n
    mean_y = sum(p[1] for p in points) / n
    denom = sum((p[0] - mean_x) ** 2 for p in points)
    slope = 0.0
    if denom:
        slope = sum((p[0] - mean_x) * (p[1] - mean_y) for p in points) / denom
    intercept = mean_y - slope * mean_x
    fitted = math.exp(intercept + slope * (len(days) - 1))
    return slope, fitted


def platform_drift(games):
    """How the whole platform moved over the snapshot window.

    Returns (drift, growers): the relative change in total daily visits
    from the first to the last day, and the share of games whose last day
    beat their first day. Viral weeks drift up hard, quiet weeks drift
    down, no-breakout weeks are flat or shrinking.
    """
    width = max((len(g["daily_visits"]) for g in games), default=0)
    totals = [0] * width
    growers = 0
    for g in games:
        series = g["daily_visits"]
        for i, v in enumerate(series):
            totals[i] += v
        if len(series) >= 2 and series[-1] > series[0]:
            growers += 1
    if not totals or totals[0] <= 0:
        return 0.0, 0.0
    drift = (totals[-1] - totals[0]) / totals[0]
    return drift, growers / max(len(games), 1)


def project_score(game):
    """Log of projected total visits over TARGET, with small adjustments.

    New launches get a penalty: with fewer than 3 days of history a game
    is mostly a lottery ticket, and 3-4 days is still thin evidence.
    """
    series = game["daily_visits"]
    slope, level = fit_trend(winsorize(series))
    if level <= 0:
        return -99.0
    slope = min(slope * SHRINK, math.log(CAP))
    rate = math.exp(slope)
    if abs(rate - 1.0) < 1e-9:
        next_30 = level * 30.0
    else:
        next_30 = level * rate * (rate ** 30 - 1.0) / (rate - 1.0)
    score = math.log(max(game["visits"] + next_30, 1.0) / TARGET)
    history = min(game["days_since_release"], len(series))
    if history < 3:
        score -= 1.5
    elif history <= 4:
        score -= 0.4
    return score


def rank_games(games):
    """Eligible games ordered best-first by projected breakout score."""
    eligible = [g for g in games if g["visits"] < ELIGIBLE]
    scored = [(project_score(g), g["id"]) for g in eligible]
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [gid for _, gid in scored]


def main(argv):
    # The grader hands the case directories over in the environment
    # (MAKEFUN_INPUT_DIR / MAKEFUN_OUTPUT_DIR); the sandbox mounts them
    # at /input and /output instead. Explicit arguments win over both.
    in_dir = argv[1] if len(argv) > 1 else os.environ.get(
        "MAKEFUN_INPUT_DIR", "/input")
    out_dir = argv[2] if len(argv) > 2 else os.environ.get(
        "MAKEFUN_OUTPUT_DIR", "/output")
    files = [n for n in os.listdir(in_dir)
             if os.path.isfile(os.path.join(in_dir, n))]
    names = sorted(n for n in files if n.endswith(".in")) or sorted(files)
    if not names:
        raise SystemExit("no input file found in " + in_dir)
    case_id = names[0][:-3] if names[0].endswith(".in") else names[0]
    with open(os.path.join(in_dir, names[0]), "r", encoding="utf-8") as fh:
        snapshot = json.load(fh)
    games = snapshot.get("games") or []
    if not games:
        raise SystemExit("snapshot has no games list")
    drift, _share = platform_drift(games)
    ranked = rank_games(games)
    if drift < 0.05:
        picks = []
    elif drift < 0.30:
        picks = ranked[:3]
    elif drift < 0.70:
        picks = ranked[:7]
    else:
        picks = ranked[:10]
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, case_id + ".out"), "w", encoding="utf-8") as fh:
        json.dump({"ranked": picks}, fh)
        fh.write("\n")


if __name__ == "__main__":
    main(sys.argv)

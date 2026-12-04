"""Undervisited Radar: rank the Roblox games most likely to break out.

For each eligible game (under 25,000 total visits) we project its visits 30
days ahead from the 14 days before the snapshot, then rank by how far the
projection clears the 100,000 breakout line. The projection is deliberately
conservative: only the days since a game launched are fitted (days before
release are zeros, not data), one-day spikes are winsorized away, the fitted
trend is shrunk toward flat, and daily growth is capped. Games are picked
according to the kind of week the platform is having, read off the drift of
its established games: a shrinking platform means a week where nothing breaks
out, so the answer is the empty list.

Usage: the grader runs one case at a time. The snapshot is the single *.in
file in the input directory (argv paths win as `main.py <in> <out>`, then
MAKEFUN_INPUT_DIR / MAKEFUN_OUTPUT_DIR, then /input and /output). The answer
is written as JSON to the matching *.out file in the output directory.
"""

import json
import math
import os
import sys

# --- tunables (fitted on the 12 public practice snapshots) ---
SHRINK = 0.75        # trend slope kept after shrinking toward flat
GROWTH_CAP = 1.15    # max daily growth factor in the projection
WINSOR = 2.5         # winsorize daily visits at this multiple of the median
PEN_LAUNCH = -2.0    # score penalty: fewer than 3 days of history
PEN_YOUNG = -1.2     # score penalty: 3-4 days of history
EMPTY_DRIFT = -0.115  # established-games drift below which nothing breaks out
VIRAL_DRIFT = 0.15   # platform drift above which the week is viral
NORMAL_DRIFT = 0.02  # platform drift above which the week is normal
W_FAV = 0.8          # weight of the favorites-share signal
W_SESS = 0.5         # weight of the session-length signal
CLIP = 0.5           # clip for the log-ratio staying-power signals
BONUS_HIST = 7       # only games this old get the staying-power bonus


def project(game):
    """Project a game's total visits 30 days after the snapshot.

    Returns (projected_total, days_of_history, fitted_level, slope).
    """
    daily = game["daily_visits"]
    first = 0
    while first < len(daily) and daily[first] == 0:
        first += 1
    seg = daily[first:]
    hist = len(seg)
    if hist == 0:
        return float(game["visits"]), 0, 0.0, 0.0
    ordered = sorted(seg)
    median = ordered[len(ordered) // 2]
    cap = WINSOR * median if median > 0 else 0
    vals = [min(v, cap) if cap > 0 else v for v in seg]
    xs = list(range(hist))
    ys = [math.log(v + 1.0) for v in vals]
    mx = sum(xs) / hist
    my = sum(ys) / hist
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    slope = sxy / sxx if sxx > 0 else 0.0
    level = math.exp(my + slope * (hist - 1 - mx)) - 1.0
    level = max(level, 0.0)
    growth = math.exp(slope * SHRINK)
    growth = min(max(growth, 0.2), GROWTH_CAP)
    # Geometric sum of the next 30 days, starting from the fitted level:
    # a game that is flat today stays flat, one that is growing compounds.
    future = 0.0
    today = level
    for _ in range(30):
        today *= growth
        future += today
    return game["visits"] + future, hist, level, slope


def platform(games):
    """Read the kind of week off the platform drift.

    Returns (drift, established_drift): median log growth (second week over
    first week) across all games with a full 14 days, and the same restricted
    to established games (25,000+ visits), whose drift separates quiet weeks
    from weeks where nothing breaks out.
    """
    all_growth = []
    est_growth = []
    for game in games:
        daily = game["daily_visits"]
        if len(daily) < 14:
            continue
        early = sum(daily[:7]) + 1
        late = sum(daily[7:]) + 1
        value = math.log(late / early)
        all_growth.append(value)
        if game["visits"] >= 25000:
            est_growth.append(value)
    if not all_growth:
        return 0.0, 0.0
    all_growth.sort()
    drift = all_growth[len(all_growth) // 2]
    est_growth.sort()
    est = est_growth[len(est_growth) // 2] if est_growth else 0.0
    return drift, est


def rank(snapshot):
    games = snapshot["games"]
    eligible = [g for g in games if g["visits"] < 25000]
    if not eligible:
        return []
    drift, est_drift = platform(games)
    if est_drift < EMPTY_DRIFT:
        return []  # shrinking platform: a week where nothing breaks out
    if drift > VIRAL_DRIFT:
        picks = 10
    elif drift > NORMAL_DRIFT:
        picks = 7
    else:
        picks = 3
    favs = sorted(g["favorites"] / max(g["visits"], 1) for g in eligible)
    sessions = sorted(g["avg_session_min"] for g in eligible)
    med_fav = favs[len(favs) // 2] if favs else 1.0
    med_sess = sessions[len(sessions) // 2] if sessions else 1.0
    scored = []
    for game in eligible:
        projected, hist, _level, _slope = project(game)
        score = math.log(max(projected, 1.0) / 100000.0)
        if hist < 3:
            score += PEN_LAUNCH
        elif hist <= 4:
            score += PEN_YOUNG
        if hist >= BONUS_HIST:
            # Staying power shows in favorites share and session length.
            fav_ratio = math.log(
                max(game["favorites"] / max(game["visits"], 1), 1e-4) / med_fav
            ) if med_fav > 0 else 0.0
            sess_ratio = math.log(
                max(game["avg_session_min"], 0.1) / med_sess
            ) if med_sess > 0 else 0.0
            score += W_FAV * max(-CLIP, min(CLIP, fav_ratio))
            score += W_SESS * max(-CLIP, min(CLIP, sess_ratio))
        scored.append((score, game["id"]))
    scored.sort(reverse=True)
    return [gid for _score, gid in scored[:picks]]


def find_case():
    """Locate the single *.in file for this run and its output path."""
    if len(sys.argv) >= 3:
        return sys.argv[1], sys.argv[2]
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    names = sorted(n for n in os.listdir(in_dir) if n.endswith(".in"))
    if not names:
        raise SystemExit("no .in file in " + in_dir)
    stem = names[0][:-3]
    return os.path.join(in_dir, names[0]), os.path.join(out_dir, stem + ".out")


def main():
    in_path, out_path = find_case()
    with open(in_path, encoding="utf-8") as fh:
        snapshot = json.load(fh)
    answer = {"ranked": rank(snapshot)}
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(answer, fh)
        fh.write("\n")


if __name__ == "__main__":
    main()

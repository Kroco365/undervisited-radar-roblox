# Undervisited Radar

[![Undervisited Radar](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![Rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Kroco365/undervisited-radar-roblox/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![Reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Kroco365/undervisited-radar-roblox/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

Entry for the make.fun bounty **Undervisited Radar: Rank the Next Roblox
Breakout**. Given one snapshot of Roblox games, it ranks the eligible games
(under 25,000 total visits) most likely to pass 100,000 visits within the
next 30 days.

## How it works

For each eligible game we fit a log-linear trend to its winsorized 14-day
visit series. The fitted level at the snapshot day and the shrunk slope
project the next 30 days geometrically, and games are ranked by the log of
their projected total visits over 100,000.

Three details matter:

- **Fitted level, not the last day.** A game's last day is often a one-day
  spike that fades within days; the regression level smooths it out.
- **Shrunk slope.** Fourteen noisy days overstate how fast a game will keep
  growing, so the slope is shrunk 25% toward flat and capped at 1.15x/day.
- **Week-sized lists.** How many games to pick follows the platform's own
  drift: top 3 in a quiet week, top 7 in a normal week, top 10 in a viral
  week. When the platform is shrinking, the answer is the empty list — a
  no-breakout week scores 1 only when empty.

New launches get a small penalty: with under 3 days of history a game is
mostly a lottery ticket.

## Running it

```sh
python3 main.py            # reads /input/<id>.in, writes /output/<id>.out
python3 main.py in/ out/   # same, with explicit directories
```

Pure standard library, deterministic, about 40 ms per snapshot.

## Files

- `main.py` — the whole entry: trend fit, 30-day projection, ranking.
- `LICENSE` — MIT.
- `.makefun/owner.json` — the payout wallet this entry belongs to.

## Dev grade

92/100 on the 13 public examples (11 of 13 passed): the brief example and
every practice week except p01, a quiet week whose second breakout is a
3-day-old launch with a declining series — nothing in its snapshot predicts
its 36x takeoff.

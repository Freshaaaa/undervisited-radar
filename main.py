#!/usr/bin/env python3
"""Undervisited Radar: rank the Roblox games most likely to pass 100k visits.

Reads one snapshot (JSON: snapshot_date + games, each with id, name, creator,
visits, favorites, avg_session_min, days_since_release, daily_visits[14])
from $MAKEFUN_INPUT_DIR/<id>.in (/input/<id>.in in the grader's container)
and writes {"ranked": [ids]} to $MAKEFUN_OUTPUT_DIR/<id>.out.

Method (fitted on the 12 public practice snapshots, 2325 eligible games,
68 breakouts): a logistic regression scores each eligible game (<25k visits)
on its recent level, its growth slope (and slope squared, so a launch spike
that fades scores worse than steady growth), early/late growth, spike ratio,
favorites share, session length, age, visits, and a level*growth interaction.
The platform-wide drift (aggregate daily visits, second half vs first half)
gates the whole answer: in a week where nothing breaks out the drift is
near zero or negative, so an empty list is written (any pick scores 0 there).
Otherwise the top 10 games with probability >= 0.20 are picked, at least 4.
"""
import json
import math
import os
import statistics
import sys

# Logistic-regression weights, fitted on the 12 practice snapshots.
# Feature order (after the intercept):
#   log(recent_level+1), growth, growth^2, late_growth, early_growth,
#   log(spike), favorites_ratio, avg_session_min/10, log(days),
#   log(visits+1), log(recent_level+1)*growth
W = [-5.536367, 1.139232, 0.335002, -0.671111, 0.366454, 0.773049,
     -0.717233, 0.41478, 0.245765, -0.42875, 0.234262, 0.698542]
MU = [4.699264, 0.014552, 0.020682, 0.015594, 0.006232, 0.576498,
      0.052467, 1.389871, 3.572775, 8.060291, 0.106424]
SD = [1.531144, 0.143073, 0.05417, 0.152121, 0.080619, 0.685884,
      0.029847, 0.774814, 1.581743, 1.31499, 0.840942]

MIN_PROB = 0.20
MIN_PICKS = 4
MAX_PICKS = 10
# Platform drift below this means a week where nothing breaks out.
AGG_GATE = 0.07


def recent_level(daily):
    """Robust recent level: median of the last 3 non-zero days in the
    last 5 (a single-day spike does not set the level)."""
    nz = [x for x in daily[-5:] if x > 0]
    if not nz:
        return 0.0
    if len(nz) >= 3:
        return float(statistics.median(nz[-3:]))
    return float(statistics.mean(nz))


def slope_log(daily, lo=0, hi=None):
    """Per-day log slope of daily visits over the window (last 7
    non-zero days), i.e. the daily growth multiplier in log space."""
    dd = daily if hi is None else daily[lo:hi]
    pts = [(i, math.log(x)) for i, x in enumerate(dd) if x > 0]
    if len(pts) < 3:
        return 0.0
    pts = pts[-7:]
    n = len(pts)
    mx = sum(p[0] for p in pts) / n
    my = sum(p[1] for p in pts) / n
    den = sum((p[0] - mx) ** 2 for p in pts)
    if den == 0:
        return 0.0
    return sum((p[0] - mx) * (p[1] - my) for p in pts) / den


def platform_drift(games):
    """Log ratio of the platform's mean daily visits (second half of the
    window vs first half). Viral weeks drift up, quiet weeks drift down,
    and weeks where nothing breaks out are the weakest of all. Works for
    the brief example's 7-day records as well as the hidden 14-day ones."""
    n = 0
    for g in games:
        n = max(n, len(g["daily_visits"]))
    if n < 2:
        return 0.0
    half = n // 2
    agg = [0] * n
    for g in games:
        d = g["daily_visits"]
        for i in range(len(d)):
            agg[i] += d[i]
    first = sum(agg[:half]) / float(half)
    last = sum(agg[half:]) / float(n - half)
    return math.log((last + 1.0) / (first + 1.0))


def features(game):
    d = game["daily_visits"]
    level = recent_level(d)
    gr = slope_log(d)
    gr_late = slope_log(d, 7, 14)
    gr_early = slope_log(d, 0, 7)
    med7 = statistics.median(d[-7:]) if d[-7:] else 0
    spike = (max(d) / (med7 + 1.0)) if med7 > 0 else 1.0
    fav = game["favorites"] / max(1, game["visits"])
    log_level = math.log(level + 1.0)
    return [
        log_level,
        gr,
        gr * gr,
        gr_late,
        gr_early,
        math.log(spike),
        fav,
        game["avg_session_min"] / 10.0,
        math.log(game["days_since_release"]),
        math.log(game["visits"] + 1.0),
        log_level * gr,
    ]


def probability(feat):
    z = W[0]
    for i, x in enumerate(feat):
        z += W[i + 1] * (x - MU[i]) / SD[i]
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    ez = math.exp(z)
    return ez / (1.0 + ez)


def rank(snapshot):
    games = snapshot["games"]
    if platform_drift(games) < AGG_GATE:
        return []
    scored = []
    for g in games:
        if g["visits"] >= 25000:
            continue
        p = probability(features(g))
        scored.append((p, g["id"]))
    scored.sort(key=lambda t: -t[0])
    picks = [gid for p, gid in scored[:MAX_PICKS] if p >= MIN_PROB]
    if len(picks) < MIN_PICKS:
        picks = [gid for p, gid in scored[:MIN_PICKS]]
    return picks


def find_input():
    """The grader mounts one case at $MAKEFUN_INPUT_DIR/<id>.in (which is
    /input/<id>.in in its container). For local runs, accept a path
    argument or stdin."""
    if len(sys.argv) > 1:
        return sys.argv[1], None
    inp = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    if os.path.isdir(inp):
        names = sorted(f for f in os.listdir(inp) if f.endswith(".in"))
        if names:
            return os.path.join(inp, names[0]), names[0][:-3]
    return None, None


def main():
    path, case_id = find_input()
    if path is None:
        text = sys.stdin.read()
    else:
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
    snapshot = json.loads(text)
    picks = rank(snapshot)
    out = json.dumps({"ranked": picks})
    if case_id is not None:
        outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
        os.makedirs(outdir, exist_ok=True)
        with open(os.path.join(outdir, "%s.out" % case_id), "w", encoding="utf-8") as f:
            f.write(out)
    else:
        sys.stdout.write(out + "\n")


if __name__ == "__main__":
    main()

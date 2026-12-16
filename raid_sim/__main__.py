"""CLI: oh-raid {check,simulate,evaluate} PROFILE ...   (or python -m raid_sim ...)"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import evaluate, plot, report
from .combat import simulate
from .compile import bag_view_cooldowns, compile_profile
from .damage import ScriptedRolls, SeededRolls
from .data import load_hp_curve, load_profile
from .mechanics import Mechanics


def _overrides(pairs: list[str]) -> dict[str, object]:
    out: dict[str, object] = {}
    for p in pairs:
        k, _, v = p.partition("=")
        try:
            out[k] = json.loads(v)
        except json.JSONDecodeError:
            out[k] = v                  # bare strings: --set spell_rule=round_robin
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="oh-raid", description="Clan Raid combat simulator")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, text in (("check", "validate a profile and list what is not modelled"),
                       ("simulate", "plot many runs of a fight: band, average, luck bounds"),
                       ("evaluate", "damage distribution over many fights")):
        sp = sub.add_parser(name, help=text)
        sp.add_argument("profile", type=Path, help="profile file, e.g. profiles/sigma.toml")
        sp.add_argument("--set", action="append", default=[], metavar="KEY=VALUE",
                        help="override a mechanics rule, e.g. --set burn_tick_ms=500")
        sp.add_argument("--fight", type=Path, help="observation file whose player_hp_curve drives HP-conditional effects")
        if name != "check":
            sp.add_argument("--duration", type=float, default=15.0, help="seconds (default 15)")
            sp.add_argument("--seed", type=int, default=0)
            sp.add_argument("--enemy-hp", type=float, help="enemy max HP: enables enemy-HP conditions, fight ends on death")
            sp.add_argument("--boss", action="store_true", help="with --enemy-hp: the enemy does not die (raid boss)")
        if name == "simulate":
            sp.add_argument("--runs", type=int, default=50, help="fights to draw the band from (default 50)")
            sp.add_argument("--trace", action="store_true", help="print every event of the run closest to the average")
            sp.add_argument("--table", action="store_true", help="also print the per-item table and the mechanics in effect")
            sp.add_argument("-o", "--out", type=Path, help="figure path (default: <profile>-seed<N>.png)")
        if name == "evaluate":
            sp.add_argument("--samples", type=int, default=10_000)
            sp.add_argument("--exact-budget", type=int, default=50_000)
    a = ap.parse_args(argv)
    try:
        profile = load_profile(a.profile)
        c = compile_profile(profile, Mechanics(**_overrides(a.set)), load_hp_curve(a.fight) if a.fight else ())
    except (OSError, ValueError, TypeError, KeyError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if a.cmd == "check":
        print(f"{profile.name}: ok, {len(c.items)} items, supply "
              f"{sum(p.item.supply or 0 for p in profile.items)}/{profile.supply}, "
              f"cooldown speed {' -> '.join(f'{v:.2f}x from {t / 1000:g}s' for t, v in c.haste_curve)}")
        print("computed bag tooltips, compare with the game:")
        for it, cd in zip(c.items, bag_view_cooldowns(c)):
            if it.damage:
                print(f"  {it.uid}  {report.human(it.damage):>8}  {'-' if cd is None else f'{cd / 1000:.1f}s':>5}  "
                      f"{it.accuracy:.0%}  {it.crit_chance:.0%}"
                      + (f"   skill {report.human(it.skill_damage)} / {it.skill_cooldown_ms / 1000:g}s" if it.skill_damage else ""))
        print(report.caveats(c))
        return 0
    ms = round(a.duration * 1000)
    if a.cmd == "simulate":
        def run_one(rolls: object) -> object:
            return simulate(c, ms, rolls, a.enemy_hp, None, not a.boss, record=True)  # type: ignore[arg-type]
        runs = [run_one(SeededRolls(a.seed + k)) for k in range(a.runs)]
        worst, best = (run_one(ScriptedRolls((), default=v)) for v in (False, True))
        out = a.out or Path(f"{a.profile.stem}-seed{a.seed}.png")
        rep = plot.fight(runs, worst, best, out, a.seed)  # type: ignore[arg-type]
        totals = sorted(r.total() for r in runs)  # type: ignore[attr-defined]
        h = report.human
        print(f"{profile.name}: {a.runs} runs of {a.duration:g}s: min {h(totals[0])}, average "
              f"{h(sum(totals) / len(totals))}, max {h(totals[-1])}")
        print(f"  luck bounds: worst {h(worst.total())}, best {h(best.total())}")  # type: ignore[attr-defined]
        print(f"figure: {out}")
        if a.trace or a.table:
            trace: list[str] = []
            r = simulate(c, ms, SeededRolls(a.seed + rep), a.enemy_hp, trace, not a.boss)
            print(f"\nrun closest to the average: seed {a.seed + rep}")
            if a.trace:
                print("\n".join(trace) + "\n")
            if a.table:
                print(report.breakdown(r))
                print(report.caveats(c))
        if not a.table:
            print("\n".join(f"warning: {w}" for w in c.warnings))
        return 0
    lo, hi = evaluate.witnesses(c, ms, a.enemy_hp, not a.boss)
    print(report.mc(evaluate.monte_carlo(c, ms, a.samples, a.seed, a.enemy_hp, not a.boss)))
    print(report.exact(evaluate.exact(c, ms, a.exact_budget, a.enemy_hp, not a.boss), a.exact_budget))
    print(f"reachable witnesses (not proven extrema): all rolls fail {report.human(lo.total())}, "
          f"all rolls succeed {report.human(hi.total())}")
    print(report.caveats(c))
    return 0


def run() -> int:
    """Entry point: main(), minus the traceback when the output is piped into something like head."""
    try:
        return main()
    except BrokenPipeError:
        sys.stderr.close()
        return 0


if __name__ == "__main__":
    raise SystemExit(run())

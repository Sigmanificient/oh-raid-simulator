"""CLI: python -m raid_sim {validate,simulate,evaluate} --build FILE ..."""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

from . import evaluate, report
from .combat import simulate
from .compile import compile_build
from .damage import SeededRolls
from .data import load_build


def _overrides(pairs: list[str]) -> dict[str, object]:
    out: dict[str, object] = {}
    for p in pairs:
        k, _, v = p.partition("=")
        try:
            out[k] = json.loads(v)
        except json.JSONDecodeError:
            out[k] = v
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="raid_sim")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("validate", "simulate", "evaluate"):
        sp = sub.add_parser(name)
        sp.add_argument("--build", type=Path, required=True)
        sp.add_argument("--set", action="append", default=[], metavar="KEY=VALUE",
                        help="override a Mechanics field, e.g. --set burn_tick_ms=500")
        if name != "validate":
            sp.add_argument("--duration", type=float, default=15.0, help="seconds")
            sp.add_argument("--seed", type=int, default=0)
            sp.add_argument("--enemy-hp", type=float, default=None, help="regular-encounter mode: stop on enemy death")
        if name == "simulate":
            sp.add_argument("--trace", action="store_true")
        if name == "evaluate":
            sp.add_argument("--samples", type=int, default=10_000)
            sp.add_argument("--exact-budget", type=int, default=50_000)
    a = ap.parse_args(argv)
    try:
        build = load_build(a.build)
        c = compile_build(build, replace(build.mechanics, **_overrides(a.set)))
    except (ValueError, TypeError, KeyError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if a.cmd == "validate":
        print(f"{build.name}: ok, {len(c.items)} items")
        print(report.caveats(c))
        return 0
    ms = round(a.duration * 1000)
    if a.cmd == "simulate":
        trace: list[str] | None = [] if a.trace else None
        r = simulate(c, ms, SeededRolls(a.seed), a.enemy_hp, trace)
        if trace:
            print("\n".join(trace) + "\n")
        print(report.breakdown(r))
        print(report.caveats(c))
        return 0
    lo, hi = evaluate.witnesses(c, ms, a.enemy_hp)
    print(report.mc(evaluate.monte_carlo(c, ms, a.samples, a.seed, a.enemy_hp)))
    print(report.exact(evaluate.exact(c, ms, a.exact_budget, a.enemy_hp), a.exact_budget))
    print(f"reachable witnesses (not proven extrema): all rolls fail {report.human(lo.total())}, "
          f"all rolls succeed {report.human(hi.total())}")
    print(report.caveats(c))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

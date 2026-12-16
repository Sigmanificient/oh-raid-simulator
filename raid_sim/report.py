"""Plain-text reports."""
from __future__ import annotations

from dataclasses import fields

from .combat import Result
from .compile import Compiled
from .mechanics import STATUS, Mechanics
from .evaluate import Exact, McStats


def human(v: float) -> str:
    for unit, s in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(v) >= unit:
            return f"{v / unit:.2f}{s}"
    return f"{v:.0f}"


def summary(r: Result) -> str:
    """Three lines: the total, where it came from, and the three biggest sources."""
    burn = sum(r.burn.damage) if r.burn_known else None
    per = {uid: r.direct[i] + (r.burn.damage[i] if r.burn_known else 0.0) for i, uid in enumerate(r.uids)}
    top = sorted(per.items(), key=lambda kv: -kv[1])[:3]
    return (f"{r.name}: {human(r.total())} in {r.end_ms / 1000:.2f}s (ended by {r.ended_by})\n"
            f"  direct {human(sum(r.direct))}, burn {'unknown' if burn is None else human(burn)}, "
            f"{r.burn.stacks:g} burn stacks at the end\n"
            f"  top sources: " + ", ".join(f"{u} {human(v)}" for u, v in top))


def breakdown(r: Result) -> str:
    b = r.burn
    head = f"{'source':<22}{'atk':>4}{'hit':>4}{'crit':>5}{'skill':>6}{'direct':>10}{'burn+':>8}{'ev':>4}{'act':>5}{'stack-units':>12}{'burn dmg':>10}"
    lines = [f"{r.name}: {r.end_ms / 1000:.2f}s of {r.duration_ms / 1000:.2f}s, ended by {r.ended_by}", head, "-" * len(head)]
    rows = list(enumerate(r.uids)) + [(len(r.uids), "(burn tick)")]
    for i, uid in rows:
        tick = i == len(r.uids)
        if tick and not b.activations[i]:
            continue
        bd = human(b.damage[i]) if r.burn_known else ("?" if b.activations[i] else "-")
        lines.append(
            f"{uid:<22}"
            + (f"{'':>29}" if tick else f"{r.attacks[i]:>4}{r.hits[i]:>4}{r.crits[i]:>5}{r.skill_casts[i]:>6}{human(r.direct[i]):>10}")
            + f"{b.inflicted[i]:>8g}{b.inflict_events[i]:>4}{b.activations[i]:>5}{b.stack_units[i]:>12g}{bd:>10}")
    lines.append("-" * len(head))
    lines.append(f"direct damage: {human(sum(r.direct))}   burn stacks at end: {b.stacks:g}   "
                 f"burn inflicted: {sum(b.inflicted):g}   burn activations: {sum(b.activations)}")
    if r.burn_known:
        lines.append(f"burn damage: {human(sum(b.damage))}   total: {human(r.total())}  (estimate, see warnings)")
    else:
        lines.append("burn damage: UNKNOWN (no formula set). The figure above is NOT a total damage prediction.")
    return "\n".join(lines)


def caveats(c: Compiled) -> str:
    default = Mechanics()
    out = [f"warning: {w}" for w in c.warnings]
    out.append("mechanics in effect (status in brackets, evidence in docs/UNKNOWNS.md):")
    for f in fields(Mechanics):
        v = getattr(c.mech, f.name)
        mark = "" if v == getattr(default, f.name) else "  <- overridden"
        out.append(f"  {f.name} = {v!r}  [{STATUS[f.name]}]{mark}")
    return "\n".join(out)


def mc(s: McStats) -> str:
    p = "  ".join(f"p{k}={human(v)}" for k, v in s.percentiles.items())
    return (f"Monte Carlo, {s.samples} samples: mean {human(s.mean)} +- {human(1.96 * s.stderr)} (95% CI of the mean), "
            f"stdev {human(s.stdev)}\n  {p}\n  sampled min {human(s.minimum)}, sampled max {human(s.maximum)} "
            f"(sampled extrema are not global bounds)")


def exact(e: Exact | None, budget: int) -> str:
    if e is None:
        return f"exact enumeration: not established (more than {budget} roll sequences)"
    return (f"exact enumeration over {e.leaves} roll sequences: min {human(e.minimum)}, max {human(e.maximum)}, "
            f"mean {human(e.mean)}")

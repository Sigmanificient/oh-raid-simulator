"""One fight as a figure: cumulative damage, burn stacks, and when each item acted."""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from .combat import Result
from .report import human


def fight(r: Result, out: Path, title: str = "") -> None:
    # Imported here so the engine and the tests do not need matplotlib.
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter

    if r.events is None:
        raise ValueError("the fight was simulated without record=True")
    end = r.end_ms / 1000
    ev = r.events
    t = [0.0]
    direct = [0.0]
    burn = [0.0]
    stacks_t = [0.0]
    stacks = [0.0]
    for ms, _, kind, dmg, st in ev:
        s = ms / 1000
        if dmg:
            t.append(s)
            direct.append(direct[-1] + (0.0 if kind.startswith("burn") else dmg))
            burn.append(burn[-1] + (dmg if kind.startswith("burn") else 0.0))
        if st != stacks[-1]:
            stacks_t.append(s)
            stacks.append(st)
    t.append(end)
    direct.append(direct[-1])
    burn.append(burn[-1])
    stacks_t.append(end)
    stacks.append(stacks[-1])
    total = [d + b for d, b in zip(direct, burn)]

    lanes = list(r.uids)
    fig, (ax_d, ax_s, ax_e) = plt.subplots(
        3, 1, figsize=(11, 9), sharex=True,
        gridspec_kw={"height_ratios": [3, 1.3, 0.35 * len(lanes) + 0.6]})

    ax_d.step(t, total, where="post", color="black", lw=1.8, label=f"total {human(total[-1])}")
    ax_d.step(t, burn, where="post", color="tab:orange", lw=1.3, label=f"burn {human(burn[-1])}")
    ax_d.step(t, direct, where="post", color="tab:blue", lw=1.3, label=f"direct {human(direct[-1])}")
    ax_d.yaxis.set_major_formatter(FuncFormatter(lambda v, _: human(v)))
    ax_d.set_ylabel("cumulative damage")
    ax_d.legend(loc="upper left")
    if not r.burn_known:
        ax_d.text(0.5, 0.5, "burn damage unknown: totals are direct damage only", transform=ax_d.transAxes,
                  ha="center", color="red")

    ax_s.step(stacks_t, stacks, where="post", color="tab:red")
    ax_s.set_ylabel("burn stacks")

    style = {
        "hit": ("|", "tab:blue", 9), "crit": ("|", "tab:purple", 14), "miss": ("x", "0.6", 5),
        "skill": ("*", "tab:blue", 11), "skill_crit": ("*", "tab:purple", 14), "skill_miss": ("x", "0.6", 7),
        "burn": (".", "tab:orange", 5), "burn_crit": ("o", "tab:red", 5), "inflict": ("^", "tab:green", 4),
    }
    pts: dict[str, list[tuple[float, int]]] = defaultdict(list)
    for ms, uid, kind, _, _ in ev:
        if uid in lanes:
            # Offset kinds vertically inside a lane so marks at the same instant stay visible.
            dy = {"inflict": 0.28, "burn": -0.28, "burn_crit": -0.28}.get(kind, 0.0)
            pts[kind].append((ms / 1000, lanes.index(uid) + dy))
    for kind, (marker, color, size) in style.items():
        if pts[kind]:
            xs, ys = zip(*pts[kind])
            ax_e.scatter(xs, ys, marker=marker, c=color, s=size * 4, label=kind, linewidths=1.2)
    ax_e.set_yticks(range(len(lanes)), lanes)
    ax_e.set_ylim(len(lanes) - 0.5, -0.5)
    ax_e.set_xlabel("time (s)")
    ax_e.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=9, fontsize=8, frameon=False)

    merged: dict[int, list[str]] = defaultdict(list)
    for ms, label in r.marks:
        merged[ms].append(label)
    for ms, labels in sorted(merged.items()):
        for ax in (ax_d, ax_s, ax_e):
            ax.axvline(ms / 1000, color="0.4", ls="--", lw=0.8)
        ax_d.annotate("\n".join(labels), (ms / 1000, 1.0), xycoords=("data", "axes fraction"),
                      xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=8, color="0.3")

    # Skill casts, on the total curve: a cast and its burn activations land at the same instant.
    for ms, uid, kind, _, _ in ev:
        if kind in ("skill", "skill_crit", "skill_miss"):
            x = ms / 1000
            y = max((v for tt, v in zip(t, total) if tt <= x), default=0.0)
            ax_d.plot([x], [y], marker="*", ms=12, color="tab:purple" if kind == "skill_crit" else "0.6" if kind == "skill_miss" else "tab:blue",
                      zorder=5)
            ax_d.annotate(f"{uid} skill" + (" miss" if kind == "skill_miss" else ""), (x, y), xytext=(-4, 6),
                          textcoords="offset points", ha="right", fontsize=8)

    for ax in (ax_d, ax_s, ax_e):
        ax.set_xlim(0, end)
        ax.grid(axis="x", alpha=0.3)
    ax_d.set_title(title or f"{r.name}: {human(r.total())} in {end:.2f}s (ended by {r.ended_by})", pad=34)
    fig.tight_layout()
    fig.savefig(out, dpi=130)
    plt.close(fig)

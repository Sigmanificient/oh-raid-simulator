"""One fight as a figure: cumulative damage, burn stacks, and when each item acted.

Styled after github:Sigmanificient/raid-tracker (scripts/charts.py): same dark palette, rcParams,
header and end-of-line labels, so the two sets of charts sit together.
"""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from .combat import Result

# Dark-mode steps of raid-tracker's validated palette (surface #191919).
SURF, GRID = "#191919", "#333333"
TEXT, TEXT2 = "#efefef", "#9c9c9c"
BLUE, ORANGE, AQUA, YELLOW, MAGENTA = "#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b"
CRIT, MUTED = "#dc3c3d", "#5a5a5a"
FONTS = ["Noto Sans CJK JP", "DejaVu Sans"]     # raid-tracker's font, else matplotlib's default

UNIT = {"K": 1e3, "M": 1e6, "B": 1e9, "T": 1e12}


def fmt(v: float, digits: int = 3) -> str:
    for u in "TBMK":
        if abs(v) >= UNIT[u]:
            return f"{float(f'{v / UNIT[u]:.{digits}g}'):g}{u}"
    return f"{v:.0f}"


def _style(plt) -> None:  # type: ignore[no-untyped-def]
    from matplotlib import font_manager
    installed = {f.name for f in font_manager.fontManager.ttflist}
    plt.rcParams.update({
        "font.family": [f for f in FONTS if f in installed] or ["sans-serif"], "font.size": 10,
        "text.color": TEXT, "axes.labelcolor": TEXT2, "axes.edgecolor": GRID, "xtick.color": TEXT2,
        "ytick.color": TEXT2, "figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF,
        "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
        "grid.linewidth": 0.6, "axes.axisbelow": True, "axes.titlesize": 12, "axes.titleweight": "bold",
        "axes.titlelocation": "left",
    })


def _header(fig, title: str, sub: str, y: float = 0.985) -> None:  # type: ignore[no-untyped-def]
    fig.text(0.012, y, title, fontsize=17, fontweight="bold", va="top")
    fig.text(0.012, y - 0.9 / fig.get_figheight() * 0.36, sub, fontsize=10, color=TEXT2, va="top")


def _end_label(ax, x: float, y: float, text: str, bold: bool = False) -> None:  # type: ignore[no-untyped-def]
    ax.annotate(text, (x, y), xytext=(8, 0), textcoords="offset points", va="center", fontsize=10,
                fontweight="bold" if bold else "normal", bbox=dict(fc=SURF, ec="none", pad=1.5), zorder=5,
                annotation_clip=False)


def fight(r: Result, out: Path, subtitle: str = "") -> None:
    # Imported here so the engine, evaluate and the tests do not need matplotlib.
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter

    if r.events is None:
        raise ValueError("the fight was simulated without record=True")
    _style(plt)
    end = r.end_ms / 1000
    ev = r.events

    # Cumulative series, one point per damage instance.
    t, direct, burn = [0.0], [0.0], [0.0]
    st_t, st = [0.0], [0.0]
    for ms, _, kind, dmg, stacks in ev:
        s = ms / 1000
        if dmg:
            is_burn = kind.startswith("burn")
            t.append(s)
            direct.append(direct[-1] + (0.0 if is_burn else dmg))
            burn.append(burn[-1] + (dmg if is_burn else 0.0))
        if stacks != st[-1]:
            st_t.append(s)
            st.append(stacks)
    t.append(end); direct.append(direct[-1]); burn.append(burn[-1])
    st_t.append(end); st.append(st[-1])
    total = [d + b for d, b in zip(direct, burn)]

    lanes = list(r.uids)
    height = 10.5 + 0.18 * len(lanes)
    fig, axs = plt.subplots(3, 1, figsize=(13, height), sharex=True,
                            gridspec_kw={"height_ratios": [3, 1.2, 0.3 * len(lanes) + 0.4], "hspace": 0.3,
                                         "top": 1 - 1.05 / height, "left": 0.07, "right": 0.9, "bottom": 0.05})
    _header(fig, f"{r.name} | simulated fight",
            subtitle or f"{end:g} s, ended by {r.ended_by.replace('_', ' ')}. One roll sequence: rerun with "
                        "another --seed, or use evaluate for the distribution. Not validated against the raid.")

    # ---------------------------------------------------------------- damage
    ax = axs[0]
    ax.step(t, burn, where="post", color=ORANGE, lw=2)
    ax.step(t, direct, where="post", color=AQUA, lw=2)
    ax.step(t, total, where="post", color=BLUE, lw=2.4, zorder=3)
    lab = [(total[-1], f"total  {fmt(total[-1])}", True), (burn[-1], f"burn  {fmt(burn[-1])}", False),
           (direct[-1], f"direct  {fmt(direct[-1])}", False)]
    # Keep end labels apart when total and burn finish close together.
    top = max(total) or 1.0
    placed: list[float] = []
    for v, text, bold in sorted(lab, reverse=True):
        y = v
        for p in placed:
            if abs(p - y) < 0.06 * top:
                y = p - 0.06 * top
        placed.append(y)
        _end_label(ax, end, y, text, bold)
    if not r.burn_known:
        ax.text(0.5, 0.5, "burn damage unknown: the total is direct damage only", transform=ax.transAxes,
                ha="center", color=CRIT, fontsize=11)
    for ms, uid, kind, _, _ in ev:
        if kind.startswith("skill"):
            x = ms / 1000
            y = max((v for tt, v in zip(t, total) if tt < x), default=0.0)
            miss = kind == "skill_miss"
            ax.plot([x], [y], marker="o", ms=6.5, color=MUTED if miss else BLUE, mec=SURF, mew=1.2, zorder=4)
            ax.annotate(f"{uid} skill{' (miss)' if miss else ''}", (x, y), xytext=(-6, 7), textcoords="offset points",
                        ha="right", fontsize=9, color=TEXT2 if miss else TEXT, bbox=dict(fc=SURF, ec="none", pad=1))
    ax.set_ylim(0, top * 1.12)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: fmt(v) if v else "0"))
    ax.set_title("Cumulative damage")

    # ---------------------------------------------------------------- burn stacks
    ax = axs[1]
    ax.step(st_t, st, where="post", color=YELLOW, lw=2)
    _end_label(ax, end, st[-1], f"{st[-1]:g}")
    ax.set_ylim(0, max(st) * 1.2 or 1)
    ax.set_title("Burn stacks on the enemy")

    # ---------------------------------------------------------------- item lanes
    ax = axs[2]
    style = {  # kind: (label, marker, colour, size, lane offset)
        "hit": ("hit", "o", BLUE, 22, 0.0), "crit": ("crit", "o", ORANGE, 46, 0.0),
        "miss": ("miss", "x", MUTED, 22, 0.0),
        "skill": ("skill", "D", BLUE, 34, 0.0), "skill_crit": ("skill crit", "D", ORANGE, 46, 0.0),
        "skill_miss": ("skill miss", "D", MUTED, 30, 0.0),
        "inflict": ("burn inflicted", "^", AQUA, 16, -0.27),
        "burn": ("burn proc", "o", YELLOW, 12, 0.27), "burn_crit": ("burn crit", "o", CRIT, 26, 0.27),
    }
    pts: dict[str, list[tuple[float, float]]] = defaultdict(list)
    for ms, uid, kind, _, _ in ev:
        if uid in lanes:
            pts[kind].append((ms / 1000, lanes.index(uid) + style[kind][4]))
    for kind, (label, marker, colour, size, _) in style.items():
        if pts[kind]:
            xs, ys = zip(*pts[kind])
            ax.scatter(xs, ys, marker=marker, c=colour, s=size, label=label, linewidths=1.3 if marker == "x" else 0.6,
                       edgecolors=SURF if marker != "x" else None, zorder=3)
    ax.set_yticks(range(len(lanes)), lanes, color=TEXT)
    ax.set_ylim(len(lanes) - 0.5, -0.5)
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="y", visible=False)
    ax.set_title("What each item did")
    ax.legend(loc="lower left", bbox_to_anchor=(0.18, 0.99), ncols=len(style), frameon=False, fontsize=8.5,
              handletextpad=0.2, columnspacing=1.0)

    # ---------------------------------------------------------------- condition marks
    merged: dict[int, list[str]] = defaultdict(list)
    for ms, label in r.marks:
        merged[ms].append(label)
    for ms, labels in sorted(merged.items()):
        for a in axs:
            a.axvline(ms / 1000, color=TEXT2, lw=1, ls=(0, (4, 3)), zorder=1)
        axs[0].text(ms / 1000 + 0.08, top * 1.1, "\n".join(labels), fontsize=8.5, color=TEXT2, va="top")

    for a in axs:
        a.set_xlim(0, end)
        a.grid(axis="x", visible=False)
        a.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}s"))
    fig.savefig(out, dpi=160)
    plt.close(fig)

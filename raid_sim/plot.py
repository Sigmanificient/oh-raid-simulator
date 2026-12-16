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


def _curve(r: Result, grid: list[int], field: str) -> list[float]:
    """Sample a recorded run on a time grid: cumulative damage ("total") or burn stacks ("stacks")."""
    assert r.events is not None
    out, acc, k, ev = [], 0.0, 0, r.events
    for g in grid:
        while k < len(ev) and ev[k][0] <= g:
            acc = acc + ev[k][3] if field == "total" else ev[k][4]
            k += 1
        out.append(acc)
    return out


def fight(runs: list[Result], worst: Result, best: Result, out: Path, seed: int = 0) -> int:
    """Plot many runs of one fight as a band, with the two luck bounds and one run's item lanes.

    Returns the index in `runs` of the run drawn in the lanes (the one whose total is closest to the average).
    """
    # Imported here so the engine, evaluate and the tests do not need matplotlib.
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter

    every = [*runs, worst, best]
    if any(r.events is None for r in every):
        raise ValueError("every fight must be simulated with record=True")
    _style(plt)
    end_ms = max(r.end_ms for r in every)
    end = end_ms / 1000
    grid = list(range(0, end_ms + 1, 10))
    x = [g / 1000 for g in grid]
    totals = [_curve(r, grid, "total") for r in runs]
    stacks = [_curve(r, grid, "stacks") for r in runs]
    lo = [min(col) for col in zip(*totals)]
    hi = [max(col) for col in zip(*totals)]
    avg = [sum(col) / len(col) for col in zip(*totals)]
    best_c, worst_c = _curve(best, grid, "total"), _curve(worst, grid, "total")
    mean_total = avg[-1]
    rep = min(range(len(runs)), key=lambda i: abs(runs[i].total() - mean_total))
    r = runs[rep]

    lanes = list(r.uids)
    height = 10.5 + 0.18 * len(lanes)
    fig, axs = plt.subplots(3, 1, figsize=(13, height), sharex=True,
                            gridspec_kw={"height_ratios": [3, 1.2, 0.3 * len(lanes) + 0.4], "hspace": 0.3,
                                         "top": 1 - 1.05 / height, "left": 0.07, "right": 0.88, "bottom": 0.05})
    _header(fig, f"{r.name} | simulated fight",
            f"{len(runs)} runs of {end:g} s (seeds {seed} to {seed + len(runs) - 1}). Luck bounds: every roll "
            "succeeds / fails (reachable outcomes; the best one is not proven to be the maximum). "
            "Not validated against the raid.")

    # ---------------------------------------------------------------- damage
    ax = axs[0]
    ax.set_yscale("log")
    floor = max(min(v for v in avg if v > 0) if any(avg) else 1.0, 1e6)
    ax.fill_between(x, lo, hi, color=BLUE, alpha=0.22, lw=0, step="post")
    ax.step(x, hi, where="post", color=BLUE, lw=0.8, alpha=0.7)
    ax.step(x, lo, where="post", color=BLUE, lw=0.8, alpha=0.7)
    ax.step(x, avg, where="post", color=BLUE, lw=2.4, zorder=3)
    ax.step(x, best_c, where="post", color=ORANGE, lw=1.6, ls=(0, (5, 3)))
    labels = [(best_c[-1], f"best luck  {fmt(best_c[-1])}", False), (hi[-1], f"max  {fmt(hi[-1])}", False),
              (avg[-1], f"average  {fmt(avg[-1])}", True), (lo[-1], f"min  {fmt(lo[-1])}", False)]
    # On a log axis, keep end labels at least a fifth of a decade apart.
    placed: list[float] = []
    for v, text, bold in sorted(labels, reverse=True):
        y = max(v, floor)
        for p in placed:
            if y > p / 10 ** 0.2:
                y = p / 10 ** 0.2
        placed.append(y)
        _end_label(ax, end, y, text, bold)
    w = worst.total()
    ax.text(0.99, 0.04, f"worst luck: {fmt(w)}" + (" (every attack misses, no burn is ever inflicted)" if w == 0 else ""),
            transform=ax.transAxes, fontsize=9, color=TEXT2, ha="right")
    if w > 0:
        ax.step(x, worst_c, where="post", color=MUTED, lw=1.6, ls=(0, (5, 3)))
    if not r.burn_known:
        ax.text(0.5, 0.5, "burn damage unknown: totals are direct damage only", transform=ax.transAxes,
                ha="center", color=CRIT, fontsize=11)
    ax.set_ylim(floor, max(best_c[-1], hi[-1]) * 1.6)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: fmt(v)))
    ax.set_title("Cumulative damage (log scale): average, and the min-max band of the runs")

    # ---------------------------------------------------------------- burn stacks
    ax = axs[1]
    s_lo = [min(col) for col in zip(*stacks)]
    s_hi = [max(col) for col in zip(*stacks)]
    s_avg = [sum(col) / len(col) for col in zip(*stacks)]
    ax.fill_between(x, s_lo, s_hi, color=YELLOW, alpha=0.22, lw=0, step="post")
    ax.step(x, s_avg, where="post", color=YELLOW, lw=2)
    _end_label(ax, end, s_avg[-1], f"average  {s_avg[-1]:.0f}")
    ax.set_ylim(0, max(s_hi) * 1.2 or 1)
    ax.set_title("Burn stacks on the enemy")

    # ---------------------------------------------------------------- item lanes (one run)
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
    for ms, uid, kind, _, _ in r.events or ():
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
    ax.set_title(f"What each item did, in the run closest to the average (seed {seed + rep}, {fmt(r.total())})")
    ax.legend(loc="lower left", bbox_to_anchor=(0.0, 1.07), ncols=len(style), frameon=False, fontsize=8.5,
              handletextpad=0.2, columnspacing=1.0)

    # ---------------------------------------------------------------- condition marks (that run)
    merged: dict[int, list[str]] = defaultdict(list)
    for ms, label in r.marks:
        merged[ms].append(label)
    for ms, labels_ in sorted(merged.items()):
        for a in axs:
            a.axvline(ms / 1000, color=TEXT2, lw=1, ls=(0, (4, 3)), zorder=1)
        axs[0].annotate("\n".join(labels_), (ms / 1000, 1.0), xycoords=("data", "axes fraction"), xytext=(4, -3),
                        textcoords="offset points", fontsize=8.5, color=TEXT2, va="top")

    for a in axs:
        a.set_xlim(0, end)
        a.grid(axis="x", visible=False)
        a.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}s"))
    fig.savefig(out, dpi=160)
    plt.close(fig)
    return rep

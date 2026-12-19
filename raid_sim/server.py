"""HTTP API and web page for the simulator.

Run: oh-raid-web [--host H] [--port P]     (or: uvicorn raid_sim.server:app)

Environment:
  OH_ASSETS_DIR   folder holding the official Fan Kit ("Assets/..."); sprites are served from it when present.
  OH_PROFILES_DIR folder of bundled profiles (*.toml), imported into the database once at start.
  OH_DB           SQLite file holding the player profiles (default ./oh-raid.sqlite3).
"""
from __future__ import annotations

import difflib
import os
import re
import statistics
import time
import tomllib
from dataclasses import fields
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import plot
from .combat import simulate
from .compile import bag_view_cooldowns, compile_profile
from .damage import SeededRolls
from .data import GRADES, load_game, parse_profile
from .mechanics import STATUS, Mechanics
from .store import Store, slug

WEB_DIR = Path(__file__).parent / "web_dist"
ASSETS_DIR = Path(os.environ.get("OH_ASSETS_DIR", "assets"))
PROFILES_DIR = Path(os.environ.get("OH_PROFILES_DIR", Path(__file__).parent.parent / "profiles"))
MAX_RUNS = 200

STORE = Store(os.environ.get("OH_DB", "oh-raid.sqlite3"))
STORE.import_bundled(PROFILES_DIR)      # only files never imported before

GAME = load_game()

# Rule sets offered on the page. "fitted" is not a measured rule: see docs/UNKNOWNS.md, section 0.
RULESETS: dict[str, dict[str, Any]] = {
    # Burn tooltip as written: 50% per landed hit and per Gloves of Plague infliction. An upper bound.
    "tooltip": {},
    # Measured from the result screen's Weapon DMG / Burn DMG split (chapter fights of 2026-12-17, raid of
    # 2026-12-19): 0.26 per landed hit of any weapon, rings included (about 64 procs for 248 hits); 0.13 per
    # Gloves of Plague infliction and per Primal Flame reaction (raid: 5 procs for 38, about 6 for 48).
    "measured": {"burn_proc_chance": 0.26, "infliction_proc_chance": 0.13, "reaction_procs_burn": True},
    # Two numbers tuned on the raid means before that measurement; kept for comparison.
    "best_fit": {"burn_proc_chance": 0.22, "infliction_proc_chance": 0.15, "hit_infliction_procs_burn": True},
}

# Fan Kit file names are the game's internal names; these are the ones that differ from the item ids
# (checked by eye against in-game screenshots). Gear is named by colour in the kit ("ingame..." keys, the sprites
# drawn in the bag); artifacts by their exclusive weapon or by the debuff they boost.
SPRITE_ALIASES = {
    "item": {
        "assault_spear": "assultspear", "gladius": "sharpgladius", "lithinum": "lightinum", "warrior_flesh": "flesh",
        "big_spike": "spike", "steel_spike": "spike2", "wooden_shield": "woodshield", "steel_shield": "plateshield",
        "large_hp_potion": "betterpotion", "whetstone": "grindstone", "fairy": "pixie", "broom": "broomstick",
        "pile_of_coins": "goldstack", "reroll_sale_card": "rerollcard", "red_rose": "rose", "red_rose_rapier": "roserapier",
        "absorbing_necklace": "amulet", "lithinum_greatshield": "lightinumshield",
        "bloody_crown": "bloodcrown", "red_dust": "encoragepowder", "fighters_helmet": "warriorhelmet",
        "combat_hammer": "warriorhammer", "serrated_sword": "crushedsword", "blood_demon_stone": "darklight",
        "blood_demon_sword": "darksword", "blood_frenzy": "greatbloodaxe", "miracle_sword": "legendsword",
        "primal_flame": "ingameweaponsredsword", "garnet_ring": "ingameringaredring", "archmages_ring": "ingameringsredring",
        "gloves_of_plague": "ingamepouchspurplepouch", "infernal_shield": "ingameclothsredshield",
        "celestial_shield": "ingameclothsblueshield",       # by colour, not seen in a screenshot
        "lightning_gloves": "ingamepouchsbrownpouch",       # by colour, not seen in a screenshot
    },
    "pet": {"seiren": "siren", "white_wolf_captain": "whitealphawolf"},
    "hero": {"darkan": "warrior501", "rebecca": "warrior402"},
    "artifact": {
        "flameheart": "gearsredsword", "belladonnas_tear": "gearsgreenbow", "shattered_skyshard": "gearspurplehammer",
        "spine_of_hatred": "gearsbluespear", "lifespring": "gearsgreenstaff",                # by exclusive weapon
        "ember_crown": "normaldamageenhanceburn", "thunderfist": "normaldamageenhancestunned",
        "spiny_chestplate": "normaldamageenhancespike", "tainted_goblet": "normaldamageenhancepoison",
        "sword_of_decision": "normaldamageenhanceattack", "silverplume": "normalcritdamageenhanceattack",
    },
    "aura": {"aura_of_vitality": "01", "stars_blessing": "03", "judicators_blade": "06"},   # order of the in-game aura bar
    "ui": {"bag_grid": "backpackgrid8x6", "tab_hero": "iconjob", "tab_stats": "icondetail", "tab_bag": "icongear8px",
           "tab_run": "iconbattlesmallwhite"},
}
_GRADE = r"_\d?(?:Common|Uncommon|Rare|Epic|Legendary|Mythic)_"


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


_TAB_ICONS = {"T_UI_Icon_Job", "T_UI_Icon_Detail", "T_UI_Icon_Gear_8px", "T_UI_Icon_Battle_SmallWhite"}   # white glyphs


def _sprite_index(root: Path) -> dict[str, dict[str, Path]]:
    """Fan Kit sprites by kind and normalised name.

    Items:  .../03_Item/<Class>/T_Item_<Class>_<N><Grade>_<Name>[_<rot>].png  (monster and pet-effect items skipped)
    Pets:   .../02_Pet/Small/T_Pet_<Name>_Small.png
    Heroes: .../01_Character/Job/JobIcon/T_Char_<Class>_<number>_Icon.png
    Gear:   .../08_Equipment/T_GearIngame_<Slot>_<Name>.png, the sprite drawn in the bag (key "ingame<slot><name>")
    Artifacts: .../09_Artifact/Item/T_Artifact_<Gear|Normal>_<N><Grade>_<Name>.png
    Also the small gear weapon icons, the aura icons and the backpack grid from 07_UI.
    """
    out: dict[str, dict[str, Path]] = {"item": {}, "hero": {}, "pet": {}, "aura": {}, "ui": {}, "artifact": {}}
    if not root.is_dir():
        return out
    for p in sorted(root.rglob("*.png")):
        parts = p.relative_to(root).parts
        folder = parts[-2] if len(parts) > 1 else ""
        if "03_Item" in parts and folder in ("Warrior", "Ranger", "Wizard", "Neutral") and not re.search(r"_(90|180|270)$", p.stem):
            out["item"].setdefault(_norm(re.split(_GRADE, p.stem, maxsplit=1)[-1]), p)
        elif "02_Pet" in parts and folder == "Small":
            out["pet"][_norm(p.stem.removeprefix("T_Pet_").removesuffix("_Small"))] = p
        elif folder == "JobIcon" and p.stem.endswith("_Icon"):
            out["hero"][_norm(p.stem.removeprefix("T_Char_").removesuffix("_Icon"))] = p
        elif folder == "08_Equipment" and p.stem.startswith("T_GearIngame_") and not p.stem.endswith(("_SubSprite", "_Artifact")):
            out["item"][_norm(p.stem.removeprefix("T_Gear"))] = p
        elif parts[-3:-1] == ("09_Artifact", "Item"):
            out["artifact"][_norm(re.sub(_GRADE, "_", p.stem.removeprefix("T_Artifact_")))] = p
        elif folder == "GearWeaponSmall":
            out["item"].setdefault(_norm(p.stem.removeprefix("T_UI_Icon_GearWeapon_")), p)
        elif folder == "AuraItem" and "Piece" not in p.stem:
            out["aura"][_norm(p.stem.removeprefix("T_UI_Icon_AuraItem_"))] = p
        elif folder == "BackPackGrid" or (folder == "Icon" and p.stem in _TAB_ICONS):
            out["ui"][_norm(p.stem.removeprefix("T_UI_"))] = p
    return out


SPRITES = _sprite_index(ASSETS_DIR)


def _sprite(kind: str, ref: str) -> Path | None:
    pool = SPRITES.get(kind, {})
    key = _norm(SPRITE_ALIASES.get(kind, {}).get(ref, ref))
    if key in pool:
        return pool[key]
    close = difflib.get_close_matches(key, pool, n=1, cutoff=0.85) if kind == "item" else []
    return pool[close[0]] if close else None


class SimRequest(BaseModel):
    profile: dict[str, Any]
    runs: int = Field(50, ge=1, le=MAX_RUNS)
    duration: float = Field(15.0, gt=0, le=120)
    seed: int = 0
    ruleset: str = "tooltip"
    mechanics: dict[str, Any] = {}
    hp_curve: list[tuple[float, float]] = []     # [t_s, hp]; empty: the hero's own curve


app = FastAPI(title="oh-raid-simulator", docs_url="/api/docs", openapi_url="/api/openapi.json")


@app.get("/api/game")
def game() -> dict[str, Any]:
    default = Mechanics()
    return {
        "grades": list(GRADES),
        "heroes": {k: {"name": k.replace("_", " ").title(), "stars": sorted(s for s, _ in h.supply), "supply": dict(h.supply),
                       "forbidden_power": h.forbidden_power, "sprite": _sprite("hero", k) is not None}
                   for k, h in GAME.heroes.items()},
        "backpacks": {k: list(m) for k, m in GAME.backpacks.items() if m},
        "items": {k: {"name": d.name, "category": d.category, "supply": d.supply, "shape": d.shape, "gear": d.supply == 0,
                      "weapon": d.damage is not None, "needs_grade": any(e.grade for e in d.effects),
                      "sprite": _sprite("item", k) is not None}
                  for k, d in GAME.items.items() if d.shape is not None},
        "pets": {p: {"sprite": _sprite("pet", p) is not None} for p in sorted(GAME.pets)},
        "auras": {a: {"sprite": _sprite("aura", a) is not None} for a in sorted(GAME.auras)},
        "bag_grid": _sprite("ui", "bag_grid") is not None,
        "tab_icons": all(_sprite("ui", f"tab_{t}") is not None for t in ("hero", "stats", "bag", "run")),
        "artifacts": sorted(GAME.artifacts),
        "artifact_sprites": sorted(a for a in GAME.artifacts if _sprite("artifact", a) is not None),
        "blessings": {k: bool(v.get("action")) for k, v in GAME.blessings.items()},
        "rulesets": RULESETS,
        "mechanics": {f.name: {"default": getattr(default, f.name), "status": STATUS.get(f.name, "")} for f in fields(Mechanics)},
        "profiles": STORE.list(),
        "max_runs": MAX_RUNS,
    }


@app.get("/api/profiles")
def profiles() -> list[dict[str, str]]:
    return STORE.list()


@app.get("/api/profiles/{pid}")
def profile(pid: str) -> dict[str, Any]:
    raw = STORE.get(pid)
    if raw is None:
        raise HTTPException(404, f"no profile {pid!r}")
    return raw


@app.post("/api/profiles")
def save_profile(raw: dict[str, Any]) -> dict[str, str]:
    """Create or replace the profile named raw["name"]. Rejected unless the simulator can read it."""
    try:
        pid = slug(str(raw.get("name", "")))
        parse_profile(raw, GAME, "profile")
    except (ValueError, TypeError, KeyError) as e:
        raise HTTPException(422, str(e.args[0]) if isinstance(e, KeyError) and e.args else str(e)) from e
    STORE.put(pid, raw)
    return {"id": pid, "name": raw["name"]}


@app.delete("/api/profiles/{pid}")
def delete_profile(pid: str) -> dict[str, bool]:
    if not STORE.delete(pid):
        raise HTTPException(404, f"no profile {pid!r}")
    return {"deleted": True}


@app.get("/api/sprite/{kind}/{ref}")
def sprite(kind: str, ref: str) -> FileResponse:
    path = _sprite(kind, ref)
    if path is None:
        raise HTTPException(404, "no sprite")
    return FileResponse(path, headers={"Cache-Control": "public, max-age=86400"})


_FIRE_KINDS = {"hit", "crit", "miss", "skill", "skill_crit", "skill_miss"}


@app.post("/api/simulate")
def run(req: SimRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if req.ruleset not in RULESETS:
        raise HTTPException(422, f"unknown ruleset {req.ruleset!r}")
    try:
        prof = parse_profile(req.profile, GAME, "profile")
        mech = Mechanics(**{**RULESETS[req.ruleset], **req.mechanics})
        c = compile_profile(prof, mech, tuple((round(t * 1000), float(h)) for t, h in req.hp_curve))
    except (ValueError, TypeError, KeyError) as e:
        raise HTTPException(422, str(e.args[0]) if isinstance(e, KeyError) and e.args else str(e)) from e
    ms = round(req.duration * 1000)
    runs = [simulate(c, ms, SeededRolls(req.seed + k), None, None, True, record=True) for k in range(req.runs)]
    totals = sorted(r.total() for r in runs)
    hit = [r.total() for r in runs if any(e[2] in ("skill", "skill_crit") for e in r.events or ())]
    miss = [r.total() for r in runs if not any(e[2] in ("skill", "skill_crit") for e in r.events or ())]
    n = len(runs)
    grid = list(range(0, ms + 1, 250))
    curves = [plot._curve(r, grid, "total") for r in runs]
    stacks = [statistics.fmean(col) for col in zip(*(plot._curve(r, grid, "stacks") for r in runs))]
    mean_total = statistics.fmean(totals)
    rep = min(range(n), key=lambda i: abs(runs[i].total() - mean_total))     # the fight closest to the average
    fired: dict[str, list[list[Any]]] = {it.uid: [] for it in c.items}
    for t, uid, kind, _dmg, _st in runs[rep].events or ():
        if kind in _FIRE_KINDS and uid in fired:
            fired[uid].append([t / 1000, kind])
    rows = [{"uid": it.uid, "ref": p.item.id, "name": p.item.name,
             "direct": statistics.fmean(r.direct[i] for r in runs),
             "burn": statistics.fmean(r.burn.damage[i] for r in runs),
             "attacks": statistics.fmean(r.attacks[i] for r in runs),
             "hits": statistics.fmean(r.hits[i] for r in runs),
             "cooldown_ms": cd}
            for i, (it, p, cd) in enumerate(zip(c.items, prof.items, bag_view_cooldowns(c)))]
    return {
        "runs": n,
        "mean": statistics.fmean(totals), "min": totals[0], "max": totals[-1], "median": statistics.median(totals),
        "totals": totals,
        "curve": {"t": [g / 1000 for g in grid], "runs": curves, "avg": [statistics.fmean(col) for col in zip(*curves)],
                  "stacks": stacks},
        # What each item did in the representative fight: [[t_s, hit | crit | miss | skill | skill_crit | skill_miss], ...]
        "timeline": {"seed": req.seed + rep, "total": runs[rep].total(),
                     "items": [{"uid": it.uid, "ref": p.item.id, "name": p.item.name, "fired": fired[it.uid]}
                               for it, p in zip(c.items, prof.items) if fired[it.uid]]},
        "skill_hit": {"share": len(hit) / n, "mean": statistics.fmean(hit) if hit else None},
        "skill_miss": {"share": len(miss) / n, "mean": statistics.fmean(miss) if miss else None},
        "stacks": statistics.fmean(r.burn.stacks for r in runs),
        "rows": sorted(rows, key=lambda r: -(r["direct"] + r["burn"])),
        "supply": {"used": sum(p.item.supply or 0 for p in prof.items), "cap": prof.supply},
        "warnings": [w.replace("when --enemy-hp is given", "against an enemy with a set HP, which this page does not offer")
                     for w in c.warnings],
        "ruleset": req.ruleset,
        "elapsed_ms": round((time.perf_counter() - started) * 1000),
    }


if WEB_DIR.is_dir():
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")


def main() -> None:
    import argparse

    import uvicorn

    ap = argparse.ArgumentParser(prog="oh-raid-web", description="Web page and API of the Clan Raid simulator")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    a = ap.parse_args()
    uvicorn.run(app, host=a.host, port=a.port)


if __name__ == "__main__":
    main()

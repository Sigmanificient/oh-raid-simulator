// Profile state <-> the raw profile the API takes (same shape as profiles/*.toml).

export const PCT_STATS = [
  ["crit_rate", "Crit Rate"],
  ["crit_dmg", "Crit DMG"],
  ["item_haste", "Item Haste"],
  ["attack_dmg_increase", "Attack DMG Increase"],
  ["all_dmg_increase", "All DMG Increase"],
  ["burn_dmg_increase", "Burn DMG Increase"],
  ["burn_inflict_increase", "Burn Inflict Increase"],
  ["final_dmg_bosses", "Final DMG dealt to Bosses"],
];

// The page always uses the full 8 x 6 bag: a layout drawn for the smaller one fits inside it.
export const BAG = "warrior_backpack_48";

export const emptyProfile = () => ({
  name: "My build",
  hero: { ref: "darkan", stars: 0 },
  aura: null,
  artifact: "",
  backpack: BAG,
  pets: [],
  artifacts: {},
  blessings: {},
  stats: { hp: 20e6, atk: 3e6, crit_rate: 0.4, crit_dmg: 1 },
  placed: [],
});

export function parseBig(text) {
  const m = /^\s*([\d.]+)\s*([kmb]?)\s*$/i.exec(String(text));
  if (!m || Number.isNaN(Number(m[1]))) return null;
  return Number(m[1]) * { "": 1, k: 1e3, m: 1e6, b: 1e9 }[m[2].toLowerCase()];
}

export function human(v) {
  if (v == null) return "-";
  for (const [d, u] of [[1e9, "B"], [1e6, "M"], [1e3, "K"]]) if (Math.abs(v) >= d) return (v / d).toPrecision(3) + u;
  return String(Math.round(v));
}

// Degrees clockwise, normalised so the smallest x and y are 0.
export function turn(shape, rot) {
  let cells = shape.map(([x, y]) => [x, y]);
  for (let i = 0; i < (rot / 90) % 4; i++) cells = cells.map(([x, y]) => [-y, x]);
  const mx = Math.min(...cells.map((c) => c[0]));
  const my = Math.min(...cells.map((c) => c[1]));
  return cells.map(([x, y]) => [x - mx, y - my]);
}

const cellKey = (cells) => cells.map(([x, y]) => `${x},${y}`).sort().join(";");

// How far (degrees clockwise) placed cells are turned from the item's base shape. Symmetric shapes give the smallest.
export function rotationOf(shape, cells) {
  const want = cellKey(turn(cells, 0));
  return [0, 90, 180, 270].find((r) => cellKey(turn(shape, r)) === want) ?? 0;
}

export const bbox = (cells) => [Math.max(...cells.map((c) => c[0])) + 1, Math.max(...cells.map((c) => c[1])) + 1];

export function newCode(ref, used) {
  const words = ref.split("_");
  const base = (words.length > 1 ? words[0][0] + words[1][0] : ref.slice(0, 2)).toUpperCase();
  if (!used.has(base)) return base;
  for (const c of "23456789ABCDEFGHJKLMNPQRSTUVWXYZ") if (!used.has(base[0] + c)) return base[0] + c;
  throw new Error("no free item code");
}

export function fromRaw(raw) {
  const rows = (raw.bag || "").trim().split("\n").map((r) => r.trim().split(/\s+/));
  const cells = {};
  rows.forEach((row, y) => row.forEach((code, x) => code !== ".." && (cells[code] ||= []).push([x, y])));
  const placed = Object.entries(raw.items || {}).map(([code, e]) => {
    const entry = typeof e === "string" ? { ref: e } : e;
    const [grade, plus] = (entry.grade || "").split("+");
    return { code, ref: entry.ref, grade: grade || "", plus: Number(plus || 0), level: entry.level ?? null, cells: cells[code] || [] };
  });
  return {
    ...emptyProfile(),
    ...raw,
    backpack: BAG,
    aura: raw.aura || null,
    artifact: raw.artifact || "",
    pets: raw.pets || [],
    artifacts: raw.artifacts || {},
    blessings: raw.blessings || {},
    stats: raw.stats || {},
    placed,
  };
}

export function toRaw(p, mask) {
  const grid = mask.map((row) => [...row].map(() => ".."));
  const items = {};
  for (const it of p.placed) {
    for (const [x, y] of it.cells) grid[y][x] = it.code;
    const entry = { ref: it.ref };
    if (it.grade) entry.grade = it.grade + (it.plus ? `+${it.plus}` : "");
    if (it.level != null) entry.level = it.level;
    items[it.code] = Object.keys(entry).length === 1 ? it.ref : entry;
  }
  const raw = {
    name: p.name || "build",
    hero: p.hero,
    backpack: p.backpack,
    bag: grid.map((r) => r.join(" ")).join("\n"),
    stats: p.stats,
    items,
  };
  if (p.aura) raw.aura = p.aura;
  if (p.artifact) raw.artifact = p.artifact;
  if (p.pets.length) raw.pets = p.pets;
  if (Object.keys(p.artifacts).length) raw.artifacts = p.artifacts;
  if (Object.keys(p.blessings).length) raw.blessings = p.blessings;
  return raw;
}

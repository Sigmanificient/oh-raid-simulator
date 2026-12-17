import React, { useEffect, useMemo, useState } from "react";
import { PCT_STATS, emptyProfile, fromRaw, human, newCode, parseBig, toRaw, turn } from "./model.js";

const TABS = ["Hero", "Stats", "Bag", "Run"];
const label = (ref) => ref.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());

function Panel({ title, children, tone = "" }) {
  return (
    <section className={`panel ${tone}`}>
      {title && <h2>{title}</h2>}
      <div className="panel-body">{children}</div>
    </section>
  );
}

function Field({ label: text, children }) {
  return (
    <label className="field">
      <span>{text}</span>
      {children}
    </label>
  );
}

// Text box that keeps what the user typed and reports a parsed value when it is valid.
function Num({ value, onChange, parse = Number, show = String, ...rest }) {
  const [text, setText] = useState(value == null ? "" : show(value));
  useEffect(() => setText(value == null ? "" : show(value)), [value]);
  return (
    <input
      {...rest}
      inputMode="decimal"
      value={text}
      onChange={(e) => {
        setText(e.target.value);
        const v = e.target.value.trim() === "" ? null : parse(e.target.value);
        if (v === null ? e.target.value.trim() === "" : !Number.isNaN(v)) onChange(v);
      }}
    />
  );
}

// Every simulated fight as a thin line, the average on top.
function Chart({ curve }) {
  const W = 360, H = 240, L = 44, B = 24, T = 8, R = 8;
  const tmax = curve.t[curve.t.length - 1];
  const ymax = Math.max(...curve.runs.map((r) => r[r.length - 1]), 1);
  const x = (t) => L + ((W - L - R) * t) / tmax;
  const y = (v) => H - B - ((H - B - T) * v) / ymax;
  const path = (vals) => vals.map((v, i) => `${i ? "L" : "M"}${x(curve.t[i]).toFixed(1)},${y(v).toFixed(1)}`).join("");
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((f) => f * ymax);
  return (
    <svg className="chart" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Cumulative damage of every simulated fight over time">
      {ticks.map((v) => (
        <g key={v}>
          <line x1={L} x2={W - R} y1={y(v)} y2={y(v)} className="grid" />
          <text x={L - 6} y={y(v) + 4} textAnchor="end">{human(v)}</text>
        </g>
      ))}
      {[0, 5, 10, 15].filter((t) => t <= tmax).map((t) => <text key={t} x={x(t)} y={H - 6} textAnchor="middle">{t}s</text>)}
      {curve.runs.map((r, i) => <path key={i} d={path(r)} className="run" />)}
      <path d={path(curve.avg)} className="avg" />
    </svg>
  );
}

// Sprite over an item's cells. Kit sprites are drawn upright; a piece lying on its side is turned.
function ItemArt({ id, box, wide }) {
  const [turnIt, setTurnIt] = useState(false);
  return (
    <div className="art" style={box}>
      <img
        src={`/api/sprite/item/${id}`}
        alt=""
        className={turnIt ? "turned" : ""}
        onLoad={(e) => setTurnIt(e.target.naturalWidth !== e.target.naturalHeight && e.target.naturalWidth > e.target.naturalHeight !== wide)}
      />
    </div>
  );
}

function Bag({ game, profile, setProfile, pick, setPick, selected, setSelected }) {
  const mask = game.backpacks[profile.backpack];
  const at = useMemo(() => {
    const m = new Map();
    for (const it of profile.placed) for (const [x, y] of it.cells) m.set(`${x},${y}`, it);
    return m;
  }, [profile.placed]);
  const [hover, setHover] = useState(null);
  const ghost = pick && hover ? turn(game.items[pick.ref].shape, pick.rot).map(([x, y]) => [x + hover[0], y + hover[1]]) : [];
  const fits = (cells) => cells.every(([x, y]) => mask[y]?.[x] === "#" && !at.has(`${x},${y}`));
  const click = (x, y) => {
    const here = at.get(`${x},${y}`);
    if (here) return setSelected(here.code === selected ? null : here.code);
    if (!pick) return setSelected(null);
    const cells = turn(game.items[pick.ref].shape, pick.rot).map(([cx, cy]) => [cx + x, cy + y]);
    if (!fits(cells)) return;
    const d = game.items[pick.ref];
    const code = newCode(pick.ref, new Set(profile.placed.map((p) => p.code)));
    const item = { code, ref: pick.ref, grade: d.gear ? "legendary" : "", plus: 0, level: null, cells };
    setProfile({ ...profile, placed: [...profile.placed, item] });
    setSelected(code);
    if (d.gear) setPick(null);
  };
  return (
    <div className="bag" style={{ gridTemplateColumns: `repeat(${mask[0].length}, 1fr)` }} onMouseLeave={() => setHover(null)}>
      {mask.flatMap((row, y) =>
        [...row].map((c, x) => {
          const it = at.get(`${x},${y}`);
          const g = ghost.some(([gx, gy]) => gx === x && gy === y);
          const first = it && it.cells.every(([cx, cy]) => cy > y || (cy === y && cx >= x));
          const cls = ["cell", c !== "#" && "hole", it && `filled g-${it.grade || "supply"}`, it?.code === selected && "sel",
            g && (fits(ghost) ? "ghost" : "ghost bad")].filter(Boolean).join(" ");
          return (
            <button key={`${x},${y}`} className={cls} disabled={c !== "#"} onMouseEnter={() => setHover([x, y])} onClick={() => click(x, y)}>
              {it && first && !game.items[it.ref].sprite && it.code}
            </button>
          );
        }),
      )}
      {profile.placed.filter((it) => game.items[it.ref].sprite && it.cells.length).map((it) => {
        const xs = it.cells.map((c) => c[0]), ys = it.cells.map((c) => c[1]);
        const [x0, y0] = [Math.min(...xs), Math.min(...ys)];
        const [w, h] = [Math.max(...xs) - x0 + 1, Math.max(...ys) - y0 + 1];
        const cols = mask[0].length, rows = mask.length;
        const box = { left: `${(100 * x0) / cols}%`, top: `${(100 * y0) / rows}%`, width: `${(100 * w) / cols}%`, height: `${(100 * h) / rows}%` };
        return <ItemArt key={it.code} id={it.ref} box={box} wide={w > h} />;
      })}
    </div>
  );
}

export default function App() {
  const [game, setGame] = useState(null);
  const [profile, setProfile] = useState(emptyProfile);
  const [tab, setTab] = useState("Hero");
  const [pick, setPick] = useState(null); // {ref, rot}: item being placed
  const [selected, setSelected] = useState(null); // code of the placed item being edited
  const [runs, setRuns] = useState(50);
  const [ruleset, setRuleset] = useState("tooltip");
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    fetch("/api/game").then((r) => r.json()).then(setGame).catch(() => setError("The simulator API is not reachable."));
  }, []);
  if (!game) return <main className="app"><p className="note">{error || "Loading..."}</p></main>;

  const set = (patch) => setProfile({ ...profile, ...patch });
  const setStat = (k, v) => {
    const stats = { ...profile.stats };
    if (v == null) delete stats[k]; else stats[k] = v;
    set({ stats });
  };
  const setBlessing = (k, v) => {
    const blessings = { ...profile.blessings };
    if (v == null) delete blessings[k]; else blessings[k] = v;
    set({ blessings });
  };
  const hero = game.heroes[profile.hero.ref];
  const cap = hero.supply[profile.hero.stars];
  const used = profile.placed.reduce((n, p) => n + (game.items[p.ref].supply || 0), 0);
  const sel = profile.placed.find((p) => p.code === selected);
  const patchSel = (patch) => set({ placed: profile.placed.map((p) => (p.code === selected ? { ...p, ...patch } : p)) });

  const load = async (name) => {
    if (!name) return;
    const raw = await (await fetch(`/api/profiles/${name}`)).json();
    setProfile(fromRaw(raw));
    setSelected(null);
    setResult(null);
  };
  const start = async () => {
    setBusy(true);
    setError("");
    try {
      const body = { profile: toRaw(profile, game.backpacks[profile.backpack]), runs, ruleset };
      const r = await fetch("/api/simulate", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
      const j = await r.json();
      if (!r.ok) throw new Error(typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail));
      setResult(j);
    } catch (e) {
      setError(e.message);
      setResult(null);
    } finally {
      setBusy(false);
    }
  };

  const gear = Object.entries(game.items).filter(([, d]) => d.gear);
  const supplies = Object.entries(game.items).filter(([, d]) => !d.gear && d.supply != null);
  const palette = (list) => (
    <div className="palette">
      {list.map(([ref, d]) => (
        <button key={ref} className={`chip ${pick?.ref === ref ? "on" : ""}`} onClick={() => setPick(pick?.ref === ref ? null : { ref, rot: 0 })} title={d.name}>
          {d.sprite && <img className="sprite" src={`/api/sprite/item/${ref}`} alt="" />}
          <span>{d.name}</span>
          {!d.gear && <b>{d.supply}</b>}
        </button>
      ))}
    </div>
  );

  return (
    <main className="app">
      <header className="top">
        <h1>Clan Raid simulator</h1>
        <select value="" onChange={(e) => load(e.target.value)} aria-label="Load an example profile">
          <option value="">Load example...</option>
          {game.profiles.map((p) => <option key={p} value={p}>{p}</option>)}
        </select>
      </header>

      <nav className="tabs">
        {TABS.map((t) => <button key={t} className={t === tab ? "on" : ""} onClick={() => setTab(t)}>{t}</button>)}
      </nav>

      {tab === "Hero" && (
        <>
          <Panel title="Hero">
            <Field label="Build name"><input value={profile.name} onChange={(e) => set({ name: e.target.value })} /></Field>
            <Field label="Hero">
              <select value={profile.hero.ref} onChange={(e) => set({ hero: { ref: e.target.value, stars: game.heroes[e.target.value].stars[0] } })}>
                {Object.entries(game.heroes).map(([k, h]) => <option key={k} value={k}>{h.name}</option>)}
              </select>
            </Field>
            <Field label="Stars">
              <select value={profile.hero.stars} onChange={(e) => set({ hero: { ...profile.hero, stars: Number(e.target.value) } })}>
                {hero.stars.map((s) => <option key={s} value={s}>{s} (supply {hero.supply[s]})</option>)}
              </select>
            </Field>
            <Field label="Backpack">
              <select value={profile.backpack} onChange={(e) => set({ backpack: e.target.value, placed: [] })}>
                {Object.keys(game.backpacks).map((b) => <option key={b} value={b}>{label(b)}</option>)}
              </select>
            </Field>
          </Panel>
          <Panel title="Aura, artifact, pets">
            <Field label="Aura">
              <select value={profile.aura?.ref || ""} onChange={(e) => set({ aura: e.target.value ? { ref: e.target.value, level: profile.aura?.level ?? 1 } : null })}>
                <option value="">None</option>
                {game.auras.map((a) => <option key={a} value={a}>{label(a)}</option>)}
              </select>
            </Field>
            <Field label="Equipped artifact">
              <select value={profile.artifact} onChange={(e) => set({ artifact: e.target.value })}>
                <option value="">None</option>
                {game.artifacts.map((a) => <option key={a} value={a}>{label(a)}</option>)}
              </select>
            </Field>
            {[0, 1, 2].map((i) => (
              <Field key={i} label={`Pet ${i + 1}`}>
                <select
                  value={profile.pets[i]?.ref || ""}
                  onChange={(e) => {
                    const pets = [...profile.pets];
                    if (e.target.value) pets[i] = { ref: e.target.value }; else pets.splice(i, 1);
                    set({ pets: pets.filter(Boolean) });
                  }}
                >
                  <option value="">None</option>
                  {Object.keys(game.pets).map((p) => <option key={p} value={p}>{label(p)}</option>)}
                </select>
              </Field>
            ))}
            <p className="note">Aura, pets and artifact ownership are already inside the Stat Details numbers. Only the equipped artifact changes the fight.</p>
          </Panel>
          <Panel title="Dragon's Blessing">
            {hero.forbidden_power > 0 && (
              <Field label="[Forbidden Power] Max DMG / Haste +%">
                <Num value={profile.blessings.forbidden_power} onChange={(v) => setBlessing("forbidden_power", v)} placeholder="none" />
              </Field>
            )}
            <Field label="DMG +% when HP is 50% or below">
              <Num value={profile.blessings.dmg_when_hp_le_50} onChange={(v) => setBlessing("dmg_when_hp_le_50", v)} placeholder="none" />
            </Field>
            <p className="note">Other blessing rolls (Burn DMG, Crit DMG, Item Haste...) are part of Stat Details: enter them there.</p>
          </Panel>
        </>
      )}

      {tab === "Stats" && (
        <Panel title="Stat Details">
          <Field label="HP"><Num value={profile.stats.hp} onChange={(v) => setStat("hp", v)} parse={(t) => parseBig(t) ?? NaN} show={human} placeholder="20.39M" /></Field>
          <Field label="ATK"><Num value={profile.stats.atk} onChange={(v) => setStat("atk", v)} parse={(t) => parseBig(t) ?? NaN} show={human} placeholder="3.34M" /></Field>
          {PCT_STATS.map(([k, text]) => (
            <Field key={k} label={`${text} %`}>
              <Num value={profile.stats[k]} onChange={(v) => setStat(k, v)} parse={(t) => Number(t) / 100} show={(v) => String(+(v * 100).toFixed(2))} placeholder="0" />
            </Field>
          ))}
          <p className="note">Copy these from Gear, then the list icon next to your HP. HP and ATK accept K, M and B.</p>
        </Panel>
      )}

      {tab === "Bag" && (
        <>
          <Panel title={`Bag  ${used}/${cap}`} tone={used > cap ? "bad" : ""}>
            <Bag {...{ game, profile, setProfile, pick, setPick, selected, setSelected }} />
            {pick && (
              <div className="row">
                <span className="note">Placing {game.items[pick.ref].name}: tap its top-left cell.</span>
                <button className="btn" onClick={() => setPick({ ...pick, rot: (pick.rot + 90) % 360 })}>Rotate</button>
              </div>
            )}
            {sel && (
              <div className={`card g-${sel.grade || "supply"}`}>
                <strong>{game.items[sel.ref].name}</strong>
                {game.items[sel.ref].gear && (
                  <div className="row">
                    <select value={sel.grade} onChange={(e) => patchSel({ grade: e.target.value })} aria-label="Grade">
                      {game.grades.map((g) => <option key={g} value={g}>{label(g)}</option>)}
                    </select>
                    <select value={sel.plus} onChange={(e) => patchSel({ plus: Number(e.target.value) })} aria-label="Merge level">
                      {[0, 1, 2, 3].map((n) => <option key={n} value={n}>+{n}</option>)}
                    </select>
                  </div>
                )}
                <button className="btn danger" onClick={() => { set({ placed: profile.placed.filter((p) => p.code !== selected) }); setSelected(null); }}>Remove</button>
              </div>
            )}
          </Panel>
          <Panel title="Gear">{palette(gear)}</Panel>
          <Panel title="Supplies">{palette(supplies)}</Panel>
        </>
      )}

      {tab === "Run" && (
        <Panel title="Simulation">
          <Field label="Fights">
            <Num value={runs} onChange={(v) => v && setRuns(Math.max(1, Math.min(game.max_runs, Math.round(v))))} />
          </Field>
          <Field label="Burn proc rule">
            <select value={ruleset} onChange={(e) => setRuleset(e.target.value)}>
              <option value="tooltip">Tooltip: 50% per hit (upper bound)</option>
              <option value="fitted">Fitted on recorded fights (not measured)</option>
            </select>
          </Field>
        </Panel>
      )}

      <div className="start-bar">
        <button className="start" onClick={() => { setTab("Run"); start(); }} disabled={busy}>{busy ? "Fighting..." : "Run"}</button>
      </div>
      {error && <Panel title="Cannot run" tone="bad"><p>{error}</p></Panel>}

      {result && tab === "Run" && (
        <>
          <Panel title={`Damage dealt, ${result.runs} fights`}>
            <div className="tiles">
              <div><span>Average</span><b>{human(result.mean)}</b></div>
              <div><span>Lowest</span><b>{human(result.min)}</b></div>
              <div><span>Highest</span><b>{human(result.max)}</b></div>
              <div><span>Burn stacks</span><b>{Math.round(result.stacks)}</b></div>
            </div>
            {result.skill_hit.mean != null && result.skill_miss.mean != null && (
              <p className="note">Skill landed in {Math.round(result.skill_hit.share * 100)}% of fights: {human(result.skill_hit.mean)} on average, against {human(result.skill_miss.mean)} when it missed.</p>
            )}
            <Chart curve={result.curve} />
            <details>
              <summary>Detailed figure: one fight's item timeline</summary>
              <a href={result.image} target="_blank" rel="noreferrer">
                <img className="plot" src={result.image} alt={`Average and range of ${result.runs} simulated fights, burn stacks, and when each item fired in one fight`} />
              </a>
            </details>
          </Panel>
          <Panel title="Attack">
            <table>
              <thead><tr><th>Item</th><th>Damage</th><th>Burn</th><th>Hits</th></tr></thead>
              <tbody>
                {result.rows.filter((r) => r.direct + r.burn > 0).map((r) => (
                  <tr key={r.uid}>
                    <td>{r.name}</td><td>{human(r.direct + r.burn)}</td><td>{human(r.burn)}</td><td>{r.hits.toFixed(1)}/{r.attacks.toFixed(1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Panel>
          <Panel title="Read this before trusting the numbers">
            <ul className="note">
              {result.ruleset === "tooltip"
                ? <li>With the tooltip rule the totals are upper bounds: recorded fights come out 20-100% lower.</li>
                : <li>The fitted rule matches recorded fights where the weapon skill missed and is about 3B low when it lands.</li>}
              {result.warnings.map((w) => <li key={w}>{w}</li>)}
            </ul>
          </Panel>
        </>
      )}

      <footer>Unofficial fan tool, not affiliated with 5minlab. Game assets &copy; 5minlab Corp. All rights reserved.</footer>
    </main>
  );
}

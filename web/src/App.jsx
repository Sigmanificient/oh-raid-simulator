import React, { useEffect, useRef, useState } from "react";
import { PCT_STATS, emptyProfile, fromRaw, human, newCode, parseBig, toRaw, turn } from "./model.js";

const TABS = ["Hero", "Stats", "Bag", "Run"];
const label = (ref) => ref.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
const origin = (cells) => [Math.min(...cells.map((c) => c[0])), Math.min(...cells.map((c) => c[1]))];
const shifted = (cells, [dx, dy]) => cells.map(([x, y]) => [x + dx, y + dy]);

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

// Game sprite when the Fan Kit has one, otherwise the name's initials.
function Icon({ kind, id, has, name }) {
  const [broken, setBroken] = useState(false);
  if (has && !broken) return <img className="icon" src={`/api/sprite/${kind}/${id}`} alt="" draggable={false} onError={() => setBroken(true)} />;
  return <span className="icon initials" aria-hidden="true">{name.split(/[\s']+/).map((w) => w[0]).join("").slice(0, 3).toUpperCase()}</span>;
}

// Every choice as an icon tile. `value` is an id, or a list of ids when `max` is set.
function Picker({ options, value, onChange, kind, none = false, max = 0, label: text }) {
  const many = max > 0;
  const on = (id) => (many ? value.includes(id) : value === id);
  const pick = (id) => {
    if (!many) return onChange(id);
    if (value.includes(id)) return onChange(value.filter((v) => v !== id));
    if (value.length < max) onChange([...value, id]);
  };
  return (
    <div className="picker" role="group" aria-label={text}>
      {none && (
        <button className={`tile ${on("") ? "on" : ""}`} aria-pressed={on("")} onClick={() => pick("")}>
          <span className="icon initials" aria-hidden="true">-</span>
          <span className="tile-name">None</span>
        </button>
      )}
      {options.map((o) => (
        <button key={o.id} className={`tile ${on(o.id) ? "on" : ""}`} aria-pressed={on(o.id)} onClick={() => pick(o.id)}>
          <Icon kind={kind} id={o.id} has={o.sprite} name={o.name} />
          <span className="tile-name">{o.name}</span>
        </button>
      ))}
    </div>
  );
}

function Seg({ options, value, onChange, label: text, tone = () => "" }) {
  return (
    <div className="seg" role="group" aria-label={text}>
      {options.map(([v, t]) => (
        <button key={v} className={`${v === value ? "on" : ""} ${tone(v)}`} aria-pressed={v === value} onClick={() => onChange(v)}>{t}</button>
      ))}
    </div>
  );
}

// Sprite over an item's cells. Kit sprites are drawn upright; a piece lying on its side is turned.
function ItemArt({ id, box, wide, faded }) {
  const [turnIt, setTurnIt] = useState(false);
  return (
    <div className={`art ${faded ? "faded" : ""}`} style={box}>
      <img
        src={`/api/sprite/item/${id}`}
        alt=""
        draggable={false}
        className={turnIt ? "turned" : ""}
        onLoad={(e) => setTurnIt(e.target.naturalWidth !== e.target.naturalHeight && e.target.naturalWidth > e.target.naturalHeight !== wide)}
      />
    </div>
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
  return (
    <svg className="chart" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Cumulative damage of every simulated fight over time">
      {[0, 0.25, 0.5, 0.75, 1].map((f) => (
        <g key={f}>
          <line x1={L} x2={W - R} y1={y(f * ymax)} y2={y(f * ymax)} className="grid" />
          <text x={L - 6} y={y(f * ymax) + 4} textAnchor="end">{human(f * ymax)}</text>
        </g>
      ))}
      {[0, 5, 10, 15].filter((t) => t <= tmax).map((t) => <text key={t} x={x(t)} y={H - 6} textAnchor="middle">{t}s</text>)}
      {curve.runs.map((r, i) => <path key={i} d={path(r)} className="run" />)}
      <path d={path(curve.avg)} className="avg" />
    </svg>
  );
}

export default function App() {
  const [game, setGame] = useState(null);
  const [profile, setProfile] = useState(emptyProfile);
  const [tab, setTab] = useState("Hero");
  const [pick, setPick] = useState(null); // ref of the palette item armed for tap-to-place
  const [selected, setSelected] = useState(null); // code of the placed item being edited
  const [drag, setDrag] = useState(null); // {ref, shape, grab, code, x, y, target, ok}
  const [runs, setRuns] = useState(50);
  const [ruleset, setRuleset] = useState("tooltip");
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [savedList, setSavedList] = useState(null); // saved profiles, once refreshed after a save or delete
  const [loadedId, setLoadedId] = useState(null); // id of the saved profile on screen, if any
  const [notice, setNotice] = useState("");
  const bagRef = useRef(null);
  const live = useRef({}); // what the window listeners need, without re-binding them
  const pending = useRef(null);
  const dragged = useRef(false);

  useEffect(() => {
    fetch("/api/game").then((r) => r.json()).then(setGame).catch(() => setError("The simulator API is not reachable."));
  }, []);

  const mask = game?.backpacks[profile.backpack];
  const fits = (cells, except) => {
    const taken = new Set(profile.placed.filter((p) => p.code !== except).flatMap((p) => p.cells.map(([x, y]) => `${x},${y}`)));
    return cells.every(([x, y]) => mask[y]?.[x] === "#" && !taken.has(`${x},${y}`));
  };
  const cellAt = (cx, cy) => {
    const r = bagRef.current?.getBoundingClientRect();
    if (!r || cx < r.left || cx >= r.right || cy < r.top || cy >= r.bottom) return null;
    return [Math.floor(((cx - r.left) / r.width) * mask[0].length), Math.floor(((cy - r.top) / r.height) * mask.length)];
  };
  const place = (ref, cells, code) => {
    if (code) return setProfile({ ...profile, placed: profile.placed.map((p) => (p.code === code ? { ...p, cells } : p)) });
    const d = game.items[ref];
    const fresh = newCode(ref, new Set(profile.placed.map((p) => p.code)));
    setProfile({ ...profile, placed: [...profile.placed, { code: fresh, ref, grade: d.gear ? "legendary" : "", plus: 0, level: null, cells }] });
    setSelected(fresh);
  };
  Object.assign(live.current, { drag, fits, cellAt, place, profile, setProfile });

  // Pointer drag for mouse and touch. A touch must rest briefly before it becomes a drag, so the page still scrolls.
  useEffect(() => {
    const begin = (p, x, y) => {
      pending.current = null;
      dragged.current = true;
      const d = { ...p, x, y, target: null, ok: false };
      live.current.drag = d;
      setDrag(d);
    };
    const move = (e) => {
      const p = pending.current;
      if (p && !live.current.drag) {
        const far = Math.hypot(e.clientX - p.x0, e.clientY - p.y0);
        if (e.pointerType === "mouse") { if (far > 4) begin(p, e.clientX, e.clientY); }
        else if (far > 10) { clearTimeout(p.timer); pending.current = null; }
        if (!live.current.drag) return;
      }
      const d = live.current.drag;
      if (!d) return;
      const c = live.current.cellAt(e.clientX, e.clientY);
      const target = c ? shifted(d.shape, [c[0] - d.grab[0], c[1] - d.grab[1]]) : null;
      const next = { ...d, x: e.clientX, y: e.clientY, target, ok: !!target && live.current.fits(target, d.code) };
      live.current.drag = next;
      setDrag(next);
    };
    const up = () => {
      if (pending.current) { clearTimeout(pending.current.timer); pending.current = null; }
      const d = live.current.drag;
      if (!d) return;
      if (d.target && d.ok) live.current.place(d.ref, d.target, d.code);
      else if (!d.target && d.code) {
        const { profile: pr, setProfile: sp } = live.current;
        sp({ ...pr, placed: pr.placed.filter((p) => p.code !== d.code) });
      }
      live.current.drag = null;
      setDrag(null);
      setTimeout(() => { dragged.current = false; }, 0);
    };
    const noScroll = (e) => { if (live.current.drag) e.preventDefault(); };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
    window.addEventListener("pointercancel", up);
    window.addEventListener("touchmove", noScroll, { passive: false });
    live.current.begin = begin;
    return () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      window.removeEventListener("pointercancel", up);
      window.removeEventListener("touchmove", noScroll);
    };
  }, []);

  if (!game) return <main className="app"><p className="note">{error || "Loading..."}</p></main>;

  const grabStart = (e, p) => {
    if (e.button) return;
    const item = { ...p, x0: e.clientX, y0: e.clientY };
    if (e.pointerType !== "mouse") item.timer = setTimeout(() => pending.current === item && live.current.begin(item, item.x0, item.y0), 170);
    pending.current = item;
  };
  const click = (fn) => () => { if (!dragged.current) fn(); };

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
  const rotateSel = () => {
    const o = origin(sel.cells);
    const cells = shifted(turn(shifted(sel.cells, [-o[0], -o[1]]), 90), o);
    if (fits(cells, sel.code)) patchSel({ cells });
  };
  const at = new Map(profile.placed.flatMap((it) => it.cells.map(([x, y]) => [`${x},${y}`, it])));
  const tapCell = (x, y) => {
    const here = at.get(`${x},${y}`);
    if (here) return setSelected(here.code === selected ? null : here.code);
    if (!pick) return setSelected(null);
    const cells = shifted(turn(game.items[pick].shape, 0), [x, y]);
    if (fits(cells)) { place(pick, cells); if (game.items[pick].gear) setPick(null); }
  };

  const saved = savedList ?? game.profiles;
  const refresh = async () => setSavedList(await (await fetch("/api/profiles")).json());
  const load = async (id) => {
    if (!id) return;
    setProfile(fromRaw(await (await fetch(`/api/profiles/${id}`)).json()));
    setLoadedId(id);
    setSelected(null);
    setResult(null);
    setNotice("");
  };
  const save = async () => {
    const r = await fetch("/api/profiles", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(toRaw(profile, mask)) });
    const j = await r.json();
    if (!r.ok) return setNotice(`Not saved: ${typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail)}`);
    setLoadedId(j.id);
    setNotice(`Saved as "${j.name}".`);
    refresh();
  };
  const remove = async () => {
    if (!window.confirm(`Delete the saved profile "${profile.name}"?`)) return;
    await fetch(`/api/profiles/${loadedId}`, { method: "DELETE" });
    setLoadedId(null);
    setNotice("Deleted from the saved profiles. The build is still on this page until you load another.");
    refresh();
  };
  const start = async () => {
    setBusy(true);
    setError("");
    try {
      const body = { profile: toRaw(profile, mask), runs, ruleset };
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

  const palette = (list) => (
    <div className="picker">
      {list.map(([ref, d]) => {
        const shape = turn(d.shape, 0);
        return (
          <button
            key={ref}
            className={`tile ${pick === ref ? "on" : ""}`}
            aria-pressed={pick === ref}
            onPointerDown={(e) => grabStart(e, { ref, shape, grab: shape[Math.floor(shape.length / 2)], code: null })}
            onClick={click(() => setPick(pick === ref ? null : ref))}
          >
            <Icon kind="item" id={ref} has={d.sprite} name={d.name} />
            <span className="tile-name">{d.name}</span>
            {!d.gear && <b>{d.supply}</b>}
          </button>
        );
      })}
    </div>
  );
  const entries = (o) => Object.entries(o).map(([id, v]) => ({ id, name: v.name || label(id), sprite: v.sprite }));
  const ghostItem = drag && game.items[drag.ref];

  return (
    <main className="app">
      <header className="top">
        <h1>Clan Raid simulator</h1>
        <select value="" onChange={(e) => load(e.target.value)} aria-label="Load a saved profile">
          <option value="">Load profile...</option>
          {saved.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
        </select>
      </header>

      <nav className="tabs">
        {TABS.map((t) => <button key={t} className={t === tab ? "on" : ""} onClick={() => setTab(t)}>{t}</button>)}
      </nav>

      {tab === "Hero" && (
        <>
          <Panel title="Hero">
            <Field label="Build name"><input value={profile.name} onChange={(e) => set({ name: e.target.value })} /></Field>
            <div className="row">
              <button className="btn" onClick={save}>{saved.some((p) => p.name === profile.name) ? "Save changes" : "Save as new"}</button>
              {loadedId && <button className="btn danger" onClick={remove}>Delete</button>}
            </div>
            {notice && <p className="note" role="status">{notice}</p>}
            <Picker label="Hero" kind="hero" options={entries(game.heroes)} value={profile.hero.ref}
              onChange={(ref) => set({ hero: { ref, stars: game.heroes[ref].stars[0] } })} />
            <div className="row">
              <span className="lab">Stars</span>
              <Seg label="Stars" options={hero.stars.map((s) => [s, `${s}\u2605`])} value={profile.hero.stars} onChange={(stars) => set({ hero: { ...profile.hero, stars } })} />
            </div>
            <div className="row">
              <span className="lab">Backpack</span>
              <Seg label="Backpack" value={profile.backpack} onChange={(backpack) => set({ backpack, placed: [] })}
                options={Object.entries(game.backpacks).map(([b, m]) => [b, `x${m.join("").split("#").length - 1}`])} />
            </div>
          </Panel>
          <Panel title="Pets (up to 3)">
            <Picker label="Pets" kind="pet" max={3} options={entries(game.pets)} value={profile.pets.map((p) => p.ref)}
              onChange={(refs) => set({ pets: refs.map((ref) => profile.pets.find((p) => p.ref === ref) || { ref }) })} />
          </Panel>
          <Panel title="Equipped artifact">
            <Picker label="Equipped artifact" kind="artifact" none options={game.artifacts.map((id) => ({ id, name: label(id) }))}
              value={profile.artifact} onChange={(artifact) => set({ artifact })} />
            {profile.artifact && (
              <Field label={`${label(profile.artifact)} stars`}>
                <Num value={profile.artifacts[profile.artifact] ?? 0} onChange={(v) => set({ artifacts: { ...profile.artifacts, [profile.artifact]: Math.max(0, Math.round(v || 0)) } })} />
              </Field>
            )}
          </Panel>
          <Panel title="Aura">
            <Picker label="Aura" kind="aura" none options={game.auras.map((id) => ({ id, name: label(id) }))} value={profile.aura?.ref || ""}
              onChange={(ref) => set({ aura: ref ? { ref, level: profile.aura?.level ?? 1 } : null })} />
            <p className="note">Aura, pets and artifact ownership are already inside the Stat Details numbers. Only the equipped artifact and its stars change the fight.</p>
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
            <div className="bag" ref={bagRef} style={{ gridTemplateColumns: `repeat(${mask[0].length}, 1fr)` }}>
              {mask.flatMap((row, y) =>
                [...row].map((c, x) => {
                  const it = at.get(`${x},${y}`);
                  const over = drag?.target?.some(([tx, ty]) => tx === x && ty === y);
                  const first = it && it.cells.every(([cx, cy]) => cy > y || (cy === y && cx >= x));
                  const cls = ["cell", c !== "#" && "hole", it && `filled g-${it.grade || "supply"}`, it?.code === selected && "sel",
                    it && it.code === drag?.code && "lifted", over && (drag.ok ? "ghost" : "ghost bad")].filter(Boolean).join(" ");
                  const lift = (e) => {
                    const o = origin(it.cells);
                    grabStart(e, { ref: it.ref, code: it.code, shape: shifted(it.cells, [-o[0], -o[1]]), grab: [x - o[0], y - o[1]] });
                  };
                  return (
                    <button
                      key={`${x},${y}`}
                      className={cls}
                      disabled={c !== "#"}
                      aria-label={it ? `${game.items[it.ref].name}, column ${x + 1}, row ${y + 1}` : `Empty cell, column ${x + 1}, row ${y + 1}`}
                      onPointerDown={it ? lift : undefined}
                      onClick={click(() => tapCell(x, y))}
                    >
                      {it && first && !game.items[it.ref].sprite && it.code}
                    </button>
                  );
                }),
              )}
              {profile.placed.filter((it) => game.items[it.ref].sprite && it.cells.length).map((it) => {
                const [x0, y0] = origin(it.cells);
                const w = Math.max(...it.cells.map((c) => c[0])) - x0 + 1, h = Math.max(...it.cells.map((c) => c[1])) - y0 + 1;
                const cols = mask[0].length, rows = mask.length;
                const box = { left: `${(100 * x0) / cols}%`, top: `${(100 * y0) / rows}%`, width: `${(100 * w) / cols}%`, height: `${(100 * h) / rows}%` };
                return <ItemArt key={it.code} id={it.ref} box={box} wide={w > h} faded={it.code === drag?.code} />;
              })}
            </div>
            <p className="note">Drag items from the lists into the bag, drag them around, or drag them out to remove. On a phone, hold an item briefly first. Tapping an item then a cell works too.</p>
            {sel && (
              <div className={`card g-${sel.grade || "supply"}`}>
                <strong>{game.items[sel.ref].name}</strong>
                {game.items[sel.ref].gear && (
                  <>
                    <Seg label="Grade" options={game.grades.map((g) => [g, g[0].toUpperCase()])} value={sel.grade} onChange={(grade) => patchSel({ grade })} tone={(g) => `g-${g}`} />
                    <Seg label="Merge level" options={[0, 1, 2, 3].map((n) => [n, `+${n}`])} value={sel.plus} onChange={(plus) => patchSel({ plus })} />
                  </>
                )}
                <div className="row">
                  {game.items[sel.ref].shape.length > 1 && <button className="btn" onClick={rotateSel}>Rotate</button>}
                  <button className="btn danger" onClick={() => { set({ placed: profile.placed.filter((p) => p.code !== selected) }); setSelected(null); }}>Remove</button>
                </div>
              </div>
            )}
          </Panel>
          <Panel title="Gear">{palette(Object.entries(game.items).filter(([, d]) => d.gear))}</Panel>
          <Panel title="Supplies">{palette(Object.entries(game.items).filter(([, d]) => !d.gear && d.supply != null))}</Panel>
        </>
      )}

      {tab === "Run" && (
        <Panel title="Simulation">
          <Field label="Fights">
            <Num value={runs} onChange={(v) => v && setRuns(Math.max(1, Math.min(game.max_runs, Math.round(v))))} />
          </Field>
          <span className="lab">Burn proc rule</span>
          <Seg label="Burn proc rule" value={ruleset} onChange={setRuleset} options={[["tooltip", "Tooltip 50% (upper bound)"], ["fitted", "Fitted (not measured)"]]} />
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
                    <td><span className="rowitem"><Icon kind="item" id={r.ref} has={game.items[r.ref]?.sprite} name={r.name} />{r.name}</span></td>
                    <td>{human(r.direct + r.burn)}</td><td>{human(r.burn)}</td><td>{r.hits.toFixed(1)}/{r.attacks.toFixed(1)}</td>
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

      {drag && (
        <div className="drag-ghost" style={{ left: drag.x, top: drag.y }}>
          <Icon kind="item" id={drag.ref} has={ghostItem.sprite} name={ghostItem.name} />
        </div>
      )}

      <footer>Unofficial fan tool, not affiliated with 5minlab. Game assets &copy; 5minlab Corp. All rights reserved.</footer>
    </main>
  );
}

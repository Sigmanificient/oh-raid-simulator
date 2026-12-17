"""Replay the chapter fights of 2026-12-17 (observations/2026-12-17-sigma-cavern-100.toml and
...-dark-hallway-105.toml) and print, per item, simulated against observed: landed hits ("Activate"), direct
damage and burn (from the result bars), burn inflicted (Debuff Inflict tab).

Run from the repository root:  python3 tools/replay_chapters.py ["dict(mechanics_field=value, ...)"]
Fight A is kept although the engine does not fit it: the bag weapons landed about a third fewer hits there than
in the three other fights, for a reason not identified (the enemy, a Pale Ghost Spearman, is the suspect).
"""
import statistics as st, tomllib, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # run from a checkout without installing
from dataclasses import replace
from raid_sim.data import load_game, parse_profile
from raid_sim.compile import compile_profile
from raid_sim.combat import simulate
from raid_sim.damage import SeededRolls
from raid_sim.mechanics import Mechanics
g=load_game(Path('raid_sim/game'))
base=tomllib.load(open('profiles/sigma-2026-12-17.toml','rb'))
# fight: name, dropped codes, duration ms, observed {code: (landed hits, direct M, burn M, inflicted)}
def sp(row,teal,other): return row*teal/(teal+other), row*other/(teal+other)
F=[
 ("A cavern, PF+LS+TS+CL, 18.08 s",("GR","AR","G1","G2","AS"),18080,{"PF":(11,*sp(763.3,72,186),46),"LS":(9,*sp(203.2,59,10),0),"TS":(9,*sp(194.6,41,24),0),"CL":(5,*sp(109.4,26,10),0)}),
 ("B cavern, PF+LS+TS+CL, 19.70 s",("GR","AR","G1","G2","AS"),19700,{"PF":(14,*sp(1280,41,218),59),"LS":(13,*sp(440.8,71,17),0),"CL":(10,*sp(275.4,40,16),0),"TS":(15,*sp(270.8,32,21),0)}),
 ("C hallway, +AS, 19.98 s",("GR","AR","G1","G2"),19980,{"PF":(19,*sp(1970,40,218),72),"AS":(17,*sp(776.5,64,39),0),"LS":(13,*sp(422.2,41,14),0),"TS":(14,*sp(371.8,22,26),0),"CL":(13,*sp(333.5,29,14),0)}),
 ("D hallway, +AS +gloves, 10.72 s",("GR","AR"),10720,{"PF":(21,*sp(1610,20,238),70),"LS":(6,*sp(359.9,15,42),0),"AS":(6,*sp(358.2,35,22),0),"G2":(11,0,304.1,33),"G1":(9,0,252.8,27),"CL":(5,*sp(201.7,15,17),0),"TS":(7,*sp(112.5,16,2),0)}),
]
M=Mechanics(burn_proc_chance=0.26)
if len(sys.argv)>1: M=replace(M,**eval(sys.argv[1]))
tot={"hits":[0,0],"direct":[0,0],"burn":[0,0]}
for name,drop,dur,obs in F:
    raw=dict(base); bag=base['bag']
    for d in drop: bag=bag.replace(d,'..')
    raw['bag']=bag; raw['items']={k:v for k,v in base['items'].items() if k not in drop}
    c=compile_profile(parse_profile(raw,g),M); rs=[simulate(c,dur,SeededRolls(k),enemy_dies=False) for k in range(300)]
    print(name, "| stacks sim %.0f"%st.mean(r.burn.stacks for r in rs), "obs %.0f"%sum(o[3] for o in obs.values()))
    print("   item   hits sim/obs    direct sim/obs (M)     burn sim/obs (M)     inflicted sim/obs")
    for i,it in enumerate(c.items):
        if it.uid not in obs: continue
        o=obs[it.uid]; h=st.mean(r.hits[i] for r in rs); d=st.mean(r.direct[i] for r in rs)/1e6; b=st.mean(r.burn.damage[i] for r in rs)/1e6; sb=st.pstdev(r.burn.damage[i] for r in rs)/1e6; inf=st.mean(r.burn.inflicted[i] for r in rs)
        print(f"   {it.uid:3s}  {h:5.1f} / {o[0]:<4d}   {d:6.0f} / {o[1]:<6.0f} x{(d/o[1] if o[1] else 0):4.2f}   {b:6.0f}+-{sb:<4.0f} / {o[2]:<6.0f}   {inf:5.1f} / {o[3]}")
        if it.uid not in("PF","G1","G2"):
            tot["hits"][0]+=h; tot["hits"][1]+=o[0]; tot["direct"][0]+=d; tot["direct"][1]+=o[1]; tot["burn"][0]+=b; tot["burn"][1]+=o[2]
print("plain weapons, all fights:", {k:"sim %.0f obs %.0f ratio %.2f"%(v[0],v[1],v[0]/v[1]) for k,v in tot.items()})

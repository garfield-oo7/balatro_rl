"""Build the overnight story on the Mac with py-j130-fast, Node, Playwright and ffmpeg.

Run this file from any directory. V3_DEV summaries supply the per-copy breakdowns
omitted from the readouts. No simulator, training or evaluation is invoked.
"""
import csv
import json
import math
import os
import re
import subprocess
from datetime import datetime, timezone, timedelta
from pathlib import Path
from statistics import mean, stdev

import numpy as np
from PIL import Image

OUT = Path(__file__).resolve().parent
V3 = OUT.parents[1]
HOME = Path.home() / "personal_projects/balatro_rl"
JOBS = HOME / "jobs"
SHORT = JOBS / "v3_jm_silu_disc/run"
LONG = JOBS / "v3_jm_silu_200m/run"
CONFIRM = HOME / "archive/v3_silu_confirm"
SGT = timezone(timedelta(hours=8))
SEEDS = ["s1", "s2", "s3"]
FILES = ["fig1_overnight_scoreboard.png", "fig2_ante_survival_and_joker_order.png",
         "fig3_entropy_starvation_and_next_steps.png", "anim1_learning_curve_race.gif",
         "anim2_joker_discount_explainer.gif", "overnight_visual_story.html"]


def read(path):
    return json.loads(path.read_text())


def panel(path):
    d = read(path)
    assert d["block"] == "V3_DEV" and d["n"] == 1000 and d["seed_offset"] == 1100000
    for key in ("forced_exits", "truncations", "dead_ends", "masked_taken", "ao1_firings"):
        assert d["pooled"][key] == int(key == "forced_exits" and path.parent.name == "v3_noao200m_100M_dev")
    return {k.split("_")[-1]: v for k, v in d["copies"].items()}


def group(name, copies):
    rates = [c["win_rate"] for c in copies]
    for c in copies:
        assert c["games"] == 1000 and c["wins"] / c["games"] == c["win_rate"]
        assert c["ante_boss_beaten"]["8"] == c["win_rate"]
    bosses = [mean(c["ante_boss_beaten"][str(i)] for c in copies) for i in range(1, 9)]
    orders = [c["joker_order"] for c in copies]
    diagnostics = [mean(o["on_best_order_share"] for o in orders),
                   mean(o["blinds_lost_after_rescue"] for o in orders),
                   mean(c["joker_moves"]["moves_per_game"] for c in copies)
                   if "joker_moves" in copies[0] else None,
                   mean(sum(c["dagger_destroyed"].values()) for c in copies)]
    return dict(name=name, rates=rates, avg=mean(rates), sd=stdev(rates) if len(rates)>1 else 0,
                bosses=bosses, diag=diagnostics, wins=sum(c["wins"] for c in copies),
                games=sum(c["games"] for c in copies))


def training(root, prefix, limit, check):
    """Average logged observations in consecutive 2M real-step bins, plotted at bin end."""
    runs = []
    for seed in SEEDS:
        model = prefix + "_" + seed
        cfg = read(next((root / "runs").glob(f"*/{model}/manifest.json")))["args"]
        assert cfg["ent_schedule"] == cfg["lr_schedule"] == "linear"
        assert cfg["schedule_steps"] == cfg["timesteps"] == limit * 10**6
        schedule = [cfg[k] for k in ("ent_coef", "ent_final", "jm_substep_gamma", "jm_substep_lambda")]
        if runs:
            assert schedule == first
        first = schedule
        log = (root / "logs" / f"jm_silu_{limit}m" / (model + ".log")).read_text()
        rows = re.findall(r"\|\s+(win_rate|substep_share|total_timesteps)\s+\|\s+([\d.e+-]+)", log)
        assert [k for k, _ in rows] == ["win_rate", "substep_share", "total_timesteps"] * (len(rows)//3)
        win, move, step = np.array([float(v) for _, v in rows]).reshape(-1, 3).T
        assert (np.diff(step)>0).all() and step[-1] == check[seed]["final_steps"]
        assert max(move) == check[seed]["max_substep_share"]
        # The final rollout can cross the budget. The readouts include it in the last bin.
        step = np.minimum(step / 10**6, limit)
        def bins(width):
            return [[end, *[float(v[(step > end-width) & (step <= end)].mean()) for v in (win, move)]]
                    for end in range(width, limit+1, width)]
        for row, bucket in zip(bins(limit//10), check[seed]["buckets"], strict=True):
            assert abs(row[2]-bucket["substep_share"]) < .000051, (model,row,bucket)
            assert abs(row[1]-bucket["train_win_rate"]) < .000051, (model,row,bucket)
        runs.append(bins(2))
    return runs, first


def timeline():
    def log(folder):
        with (V3 / folder / "launch_log.tsv").open() as f:
            return {r["step"].split()[0]: datetime.fromisoformat(r["timestamp_utc"]).astimezone(SGT)
                    for r in csv.DictReader(f, delimiter="\t")}
    a, b, c = map(log, ["silu_confirm", "jm_silu_disc", "jm_silu_200m"])
    # 08:29 is the readout write time on this checkout, not the evaluation exit.
    # Use the supplied report time if checkout mtimes have changed.
    report = datetime.fromtimestamp((V3/"jm_silu_200m/readout.json").stat().st_mtime, SGT)
    if not 0 <= (report-c["E0"]).total_seconds() < 3600:
        report = c["E0"].replace(hour=8, minute=29, second=0)
    asleep = b["L1"].replace(hour=5, minute=15, second=0)  # owner's estimate
    times = [a["L0"], a["R"], b["L0"], b["L1"], asleep, b["E1"], c["L0"], c["E0"], report]
    assert times == sorted(times)
    return [[t.strftime("%H:%M"), (t-times[0])/(times[-1]-times[0])] for t in times]


def collect():
    base, disc, long = [read(V3 / f / "readout.json") for f in ("silu_confirm","jm_silu_disc","jm_silu_200m")]
    canary = read(V3 / "jm_silu_disc/canary_check.json")
    assert canary["verdict"] == disc["canary_verdict"] == "PASS"
    assert all(all(canary[s]["gates"].values()) for s in SEEDS)
    groups = []
    for key, title in [("noao_tanh","tanh · 100M"), ("noao_silu","SiLU · 100M")]:
        copies = {}
        for path in (CONFIRM/"eval").glob(f"*_{key}_*_100M_dev/summary.json"):
            copies.update(panel(path))
        g = group(title, [copies[f"s{i}"] for i in base["seeds"][key]])
        assert g["rates"] == base["win_rate_per_copy"][key]
        assert math.isclose(g["avg"], base["win_rate_mean"][key])
        assert np.allclose(g["bosses"],base["boss_pass_by_ante_mean_of_copies"][key])
        groups.append(g)
    milestones = []
    for label, m in long["milestones_v3_dev"].items():
        ref = panel(JOBS / f"v3noao200m/run/eval/v3_noao200m_{label}_dev/summary.json")
        tanh = group(f"tanh · {label}", [ref[s] for s in SEEDS])
        copies = panel(next((LONG/"eval").glob(f"*_{label}_dev/summary.json")))
        jm = group(f"JM SiLU · {label}", [copies[s] for s in SEEDS])
        assert round(jm["avg"],4) == m["pooled_win_rate"]
        assert np.allclose(jm["bosses"],list(m["ante_boss_beaten"].values()),atol=.000051)
        for s in SEEDS:
            for key in ("wins","win_rate","joker_moves","joker_order"):
                assert copies[s][key] == m["copies"][s][key]
        milestones.append([int(label[:-1]),tanh["avg"],jm["avg"],*jm["rates"]])
    assert [m[0] for m in milestones] == [100,150,200]
    hundred = panel(next((SHORT/"eval").glob("*_100M_dev/summary.json")))
    short = group("JM SiLU · 100M",[hundred[s] for s in SEEDS])
    raw = disc["jm_silu_100m_v3_dev"]
    assert short["wins"] == raw["pooled"]["wins"]
    assert round(short["avg"],4) == raw["pooled"]["win_rate"]
    assert short["rates"] == [raw["copies"][s]["win_rate"] for s in SEEDS]
    groups.extend([tanh, short, jm, group("JM · s2 + s3",[copies["s2"], copies["s3"]]),
                   group("JM · s1",[copies["s1"]])])
    assert [round(g["avg"]*100,2) for g in groups[:5]] == [22.15,23.37,27.10,31.67,35.93]
    assert jm["rates"] == [.463,.311,.304] and jm["wins"] == 1078 and jm["games"] == 3000
    caps = [copies[s]["joker_moves"]["cap_hits_total"] for s in SEEDS]
    assert caps == [0,1,1] and groups[-1]["diag"] == [.7198,48,4.202,2]
    a, schedule = training(SHORT,"v3_jmsilu_jm_silu",100,disc["trajectories_10m"])
    b, other = training(LONG,"v3_jmsilu200_jm_silu",200,long["trajectories_20m"])
    assert schedule == other
    prereg = (V3/"jm_silu_disc/prereg.md").read_text()
    old = float(re.search(r"gamma = ([\d.]+), gae_lambda",prereg)[1])
    rules = (V3.parents[2]/"AGENTS.md").read_text()
    goal = int(re.search(r"win rate of at least (\d+)%", rules)[1])
    data = dict(groups=groups, times=timeline(), milestones=milestones, caps=caps, goal=goal,
                old=old, schedule=schedule, canary=canary["verdict"], short=a, long=b,
                average=np.mean(a,axis=0).tolist(), p=long["vs_v3_noao200m_200m_tanh"]["welch"]["p"])
    print("Headline and log checks passed", [f"{g['avg']:.2%}" for g in groups[:5]], data["times"])
    print("Peak 2M bin share",np.max(np.array(a)[:,:,2]), np.max(np.array(b)[:,:,2]))
    return data

# Shared vector primitives. A single renderer keeps the movies and scrubber in sync.
SHARED = r"""
const G=D.groups, M=D.milestones, T=D.times, [start,end,gamma,lambda]=D.schedule;
const pct=(x,n=1)=>(100*x).toFixed(n)+'%', fmt=x=>x.toLocaleString('en-US'),
clamp=x=>Math.min(1,Math.max(0,x)), interp=(a,b,x)=>a+(b-a)*x;
const palette=['#52e5bf','#ffab76','#c19dff','#71baff','#f2d36f','#fc859c'];
const [mint,orange,lilac,blue,gold,pink]=palette;
const bg='#0d1624',card='#152235',fg='#f3f7ff',muted='#abbcd3',grid='#314159',wash='#1c3450';
const txt=(x,y,s,c=fg,n=16,w=500,a='start')=>
 '<text x="'+x+'" y="'+y+'" fill="'+c+'" font-size="'+n+'" font-weight="'+w+'" text-anchor="'+a+'">'+s+'</text>';
const rect=(x,y,w,h,c,r=0)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+r+'" fill="'+c+'"/>';
const dot=(x,y,r,c,stroke='none')=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+c+'" stroke="'+stroke+'" stroke-width="1.4"/>';
const path=(pts,c,w=2,d='',fill='none')=>'<polyline points="'+pts.map(p=>p.join(',')).join(' ')+'" fill="'+fill+'" stroke="'+c+'" stroke-linejoin="round" stroke-linecap="round" stroke-width="'+w+'" stroke-dasharray="'+d+'"/>';
const line=(x,y,u,v,c,w,d)=>path([[x,y],[u,v]],c,w,d);
const diamond=(x,y,c,r=6)=>path([[x,y-r],[x+r,y],[x,y+r],[x-r,y],[x,y-r]],bg,1.4,'',c);
const svg=(w,h,s,alt)=>'<svg xmlns="http://www.w3.org/2000/svg" width="'+w+'" height="'+h+'" role="img" aria-label="'+alt+'" style="display:block;font-family:Helvetica Neue,Arial,sans-serif;font-variant-numeric:tabular-nums">'+s+'</svg>';
const groupColors=[muted,blue,lilac,gold,mint,orange,mint];
function race(w,h,step,print=false){
 const narrow=w<520,L=narrow?39:50,R=w-(narrow?14:25),H=(h-94)/2;
 const x=t=>L+(R-L)*t/200, fs=print?15:11, text=print?fg:'var(--ink)',sub=print?muted:'var(--dim)',
 rule=print?grid:'var(--rule)',cs=print?palette:palette.map((_,i)=>'var(--c'+i+')');
 let s='';
 for(let k=0;k<2;k++){
   const top=28+k*(H+42),base=top+H,max=k?.2:.5,y=v=>base-H*v/max;
   s+=txt(0,top-11,k?'Joker move share':'Training win rate',text,fs+2,700);
   s+=txt(R,top-11,k?'20–40M window':D.goal+'% goal',k?cs[3]:cs[4],fs,600,'end');
   s+=rect(x(20),top,x(40)-x(20),H,print?wash:'var(--band)');
   for(let v of k?[0,.1,.2]:[0,.25,.5]){
     s+=line(L,y(v),R,y(v),!k&&v===max?cs[4]:rule,1.1,!k&&v===max?'5 5':'');
     s+=txt(L-6,y(v)+4,pct(v,0),sub,fs,500,'end');
   }
   for(let t of [0,50,100,150,200]){
     s+=line(x(t),top,x(t),base,rule,1,'2 5');
     if(k)s+=txt(x(t),base+20,t+'M',sub,fs,500,t===200?'end':'middle');
   }
   for(const i of [3,2,1,0]){
     const series=[...D.long,D.average][i],pts=series.filter(row=>row[0]<=step).map(row=>[x(row[0]),y(row[1+k])]);
     if(pts.length){
       s+=path(pts,cs[i],print?2.8:2,i===1?'4 4':'');
       s+=dot(...pts.at(-1),print?4:3,cs[i]);
     }
   }
   if(!k)for(let [t,ref,jm,s1] of M)if(step>=t){
     for(let [val,col] of [[ref,cs[4]],[jm,cs[5]],[s1,cs[0]]])s+=diamond(x(t),y(val),col,print?7:5);
   }
   s+=line(x(step),top,x(step),base,sub,1.3,'3 3');
 }
 return svg(w,h,s,'Training results at '+step+' million steps. Diamonds mark separate development evaluations.');
}
function cards(w,h,mode,t){
 const C=Math.min((w-16)/4,119),cw=C*.90,ch=Math.min(C*1.23,h-43),
 o=(w-C*4)/2, phase=mode===0?(1-Math.cos(t*Math.PI*8))/2:clamp((t-.15)/.35),
 u=phase**2*(3-2*phase), lift=Math.sin(Math.PI*u), play=mode===1?clamp((t-.62)*6):0;
 let s='', defs=[['Cavendish','× Mult',gold],['Jolly Joker','+ Mult',pink],['Blueprint','Copy →',blue],['Ceremonial','Dagger',lilac]];
 for(let i of [3,2,1,0]){
   let [name,label,c]=defs[i],p=i===0?2*u:i<3?i-u:i;
   const x=o+C*(p+.5),y=h-ch/2-9-(i===0?28*lift:0)-play*4;
   const rot=(i===0? -9:3)*lift;
   const motifs=[
    '<path d="M-23 -13 Q-3 8 20 -20 Q21 13 -4 16 Q-20 16 -23 -13Z" fill="currentColor"/><path d="M-19 -6 Q-3 17 15 -7" stroke="#543d22" stroke-width="2" fill="none"/>',
    '<path d="M0 18 L-18 -1 C-32 -17 -10 -28 0 -14 C10 -28 32 -17 18 -1Z" fill="currentColor"/><path d="M-7 -4H7M0 -11V3" stroke="#541f40" stroke-width="4"/>',
    '<g fill="none" stroke="currentColor" stroke-width="3"><rect x="-19" y="-17" width="26" height="28" rx="3"/><rect x="-7" y="-10" width="26" height="28" rx="3"/><path d="M-2 4 H13 M6 -3 L13 4 L6 11"/></g>',
    '<path d="M0 -23 L7 6 L0 11 L-7 6Z M-13 7H13V11H-13Z M-3 10H3V21H-3Z" fill="currentColor"/><path d="M0 -14V6" stroke="#49366e" stroke-width="2"/>'
   ];
   s+='<g transform="translate('+x+' '+y+') rotate('+rot+')">'+rect(-cw/2,-ch/2+3,cw,ch,'#070e1b',9)+
       rect(-cw/2,-ch/2,cw,ch,c,9)+rect(-cw/2+2,-ch/2+2,cw-4,ch-4,'#15233a',8);
   for(let j of [-1,1])s+=dot(j*(cw/2-8),j*(ch/2-8),2,c);
   s+=txt(0,-ch*.29,name,fg,cw*.132,700,'middle')+
     '<g transform="scale('+cw/87+')" color="'+c+'">'+motifs[i]+'</g>'+
     txt(0,ch*.34,label,c,cw*.163,700,'middle')+'</g>';
 }
 return svg(w,h,s,'An illustrative joker reorder. Jolly Joker adds Mult before Blueprint copies Cavendish.');
}
"""

FIGURES = r"""
function heading(n,title,sub){
 return rect(0,0,1200,690,bg)+txt(40,42,'RED DECK    /    WHITE STAKE      +      21–22 DEC 2026',mint,14,700)+
 txt(1160,42,'BALATRO RL     /     0'+n,muted,14,700,'end')+
 txt(38,93,title,fg,37,700)+txt(40,126,sub,muted,19);
}
function board(){
 const x=v=>344+v*1500;
 let s=heading(1,'One copy reached '+pct(G[6].avg)+'. The recipe averaged '+pct(G[4].avg,2)+'.',
 'V3_DEV wins by recipe. Each dot represents a separately trained copy on the same 1,000 deals.');
 s+=rect(32,156,1136,418,card,16);
 for(let n of [0,10,20,30,40,50]){
   let a=x(n/100);
   s+=line(a,207,a,545,n===50?gold:grid,n===50?2:1,n===50?'7 5':'')+
     txt(a,192,n===50?n+'% goal':n+'%',n===50?gold:muted,16,600,'middle');
 }
 s+=txt(54,192,'RECIPE',muted,14,700)+txt(312,192,'WIN RATE',muted,14,700,'end');
 for(let [i,g] of G.slice(0,5).entries()){
   let y=236+67*i,c=groupColors[i],l=x(g.avg-g.sd),r=x(g.avg+g.sd);
   s+=txt(54,y+5,g.name,c,18,700)+txt(312,y+6,pct(g.avg,2),fg,21,700,'end');
   s+=line(x(0),y,x(g.avg),y,c,5)+line(l,y,r,y,c,2)+line(l,y-7,l,y+7,c)+line(r,y-7,r,y+7,c);
   s+=diamond(x(g.avg),y,fg,8);
   g.rates.forEach((v,j)=>{let dy=i===4?[-17,-17,17][j]:i===1?[-15,15,15,-15,-15,15][j]:[-15,14,-15,14,-27,27][j];
     s+=dot(x(v),y+dy,5.4,c,bg);
     if(i===4)s+=txt(x(v)-11,y+dy+5,'s'+(j+1)+'  '+pct(v),c,15,700,'end')
   });
 }
 return s+txt(42,610,'Diamonds show means. Whiskers show ±1 training-seed standard deviation. JM lets the agent move jokers.',fg,17,500)+
 txt(42,641,'The 200M JM lead over tanh is uncertain across training seeds (Welch p = '+D.p.toFixed(2)+'). The Blue Deck gate requires',muted,16)+
 txt(42,664,'two consecutive evaluations at '+D.goal+'% on the separate 300-deal panel. These V3_DEV results do not qualify.',muted,16);
}
function survival(){
 let s=heading(2,'The gap widens at the last three bosses.',
 'At 200M, s1 moved jokers regularly. The other two copies rarely moved them. Their early survival was similar.');
 s+=rect(32,156,540,419,card,16)+rect(588,156,580,419,card,16);
 s+=txt(54,192,'Share of all games past each boss',fg,20,700)+txt(610,192,'Joker decisions on V3_DEV',fg,20,700);
 let x=i=>111+i*61,y=v=>508-279*v;
 s+=rect(x(5)-28,220,179,290,wash,5);
 for(let v of [0,.25,.5,.75,1])s+=line(103,y(v),548,y(v),grid,1)+txt(92,y(v)+5,pct(v,0),muted,15,500,'end');
 for(let i=0;i<8;i++)s+=txt(x(i),539,i+1,i>=5?fg:muted,16,600,'middle');
 s+=txt(55,539,'Ante',muted,15);
 for(let [j,i] of [1,2,3,5,6].entries()){
   let g=G[i],c=groupColors[i],pts=g.bosses.map((v,a)=>[x(a),y(v)]),cy=272+54*j;
   s+=path(pts,c,i===6?4:2.5,i===5?'5 6':'');
   for(let [a,b] of pts)s+=dot(a,b,i===6?4:3,c);
   s+=line(611,cy,635,cy,c,3,i===5?'4 4':'')+txt(646,cy+5,g.name,c,16,700);
   g.diag.forEach((n,k)=>s+=txt([870,957,1044,1139][k],cy+6,n===null?'off':k===0?pct(n,2):n.toFixed(k===2?3:Number(!Number.isInteger(n))),fg,17,600,'end'));
   if(j<4)s+=line(611,cy+26,1143,cy+26,grid,1);
 }
 for(let [k,t] of ['Best order','Lost / 1k','Moves / g','Eaten / 1k'].entries())s+=txt([870,957,1044,1139][k],230,t,muted,14,700,'end');
 s+=txt(611,540,'200M win gap     s1 vs s2 + s3',muted,16,500)+txt(1139,541,'+'+((G[6].avg-G[5].avg)*100).toFixed(2)+' points',mint,21,700,'end');
 return s+txt(42,610,'Best order is the share of searched hands already scoring as well as the best reorder. Lost counts blinds lost after',fg,16)+
 txt(42,636,'a different order could have cleared the blind. Eaten counts jokers destroyed by Ceremonial Dagger. Both are per 1,000 games.',muted,16)+
 txt(42,662,'Rows average copies equally. These comparisons cannot isolate the effect of moving jokers.',muted,16);
}
function entropy(){
 let s=heading(3,'Would a shorter entropy schedule keep moves alive?',
 'The entropy bonus rewards exploration of regular actions. Putting more probability on joker moves reduces the bonus.');
 for(let panel of [0,1]){
   const a=32+panel*576,x=t=>a+79+444*t/200,y=v=>471-235*v/(panel?.2:start);
   s+=rect(a,155,560,411,card,16)+txt(a+22,191,panel?'Joker move share by training seed':'Entropy bonus weight  ·  ent_coef',fg,20,700);
   s+=rect(x(20),225,x(40)-x(20),246,wash,4);
   for(let v of panel?[0,.05,.1,.15,.2]:[0,.005,.01,.015,.02,.025,.03])
     s+=line(x(0),y(v),x(200),y(v),grid,1)+txt(x(0)-10,y(v)+5,panel?pct(v,0):v.toFixed(3),muted,14,500,'end');
   for(let t of [0,50,100,150,200])s+=txt(x(t),499,t+'M',muted,15,500,'middle');
   if(panel){
     for(let [i,run] of D.short.entries())s+=path(run.map(r=>[x(r[0]),y(r[2])]),blue,1.9,'5 4');
     for(let [i,run] of D.long.entries())s+=path(run.map(r=>[x(r[0]),y(r[2])]),palette[i],i?2.4:3.1,i===1?'4 4':'');
     s+=txt(x(40)+6,223,'20–40M',blue,14,700);
     s+=txt(x(200),y(.015),'s2 + s3 near zero',orange,15,600,'end');
   }else{
     s+=path([[x(0),y(start)],[x(200),y(end)]],mint,3.5)+path([[x(0),y(start)],[x(100),y(end)]],blue,4);
     s+=path([[x(0),y(start)],[x(100),y(end)],[x(200),y(end)]],gold,2,'6 8');
     s+=txt(x(150),y(end)-12,'hold',gold,15,700,'middle');
   }
   for(let [i,[text,color,dash]] of (panel?[['100M copies',blue,true],['200M s1',mint],['s2',orange,true],['s3',lilac]]:
      [['100M',blue],['200M',mint],['Option A',gold,true]]).entries()){
     let l=a+(panel?[42,210,339,425]:[59,202,344])[i];
     s+=line(l,533,l+24,533,color,3,dash?'4 4':'')+txt(l+33,538,text,color,16,600);
   }
 }
 return s+txt(42,603,'Option A would reuse the 100M decay and hold '+end+' while the learning rate falls over 200M or 300M steps.',gold,18,600)+
 txt(42,634,'All three 100M copies began moving regularly. Only s1 sustained moves at 200M. The longer run changed both schedules,',fg,16)+
 txt(42,659,'so the cause is still open. Lines on the right average logged substep_share in 2M real-step bins.',muted,16);
}
function movie(id,t){
 const w=1000,h=610;
 let s=rect(0,0,w,h,bg);
 if(id===3){
   const step=Math.min(200,Math.floor(t*122)*2),m=M.filter(r=>r[0]<=step).at(-1);
   s+=txt(30,42,'Learning to move jokers',fg,29,700)+txt(970,41,step+'M real steps',mint,24,700,'end');
   for(let [i,label] of ['200M s1','s2','s3','100M mean','tanh DEV','JM DEV','s1 DEV'].entries()){
     let l=[31,162,244,320,494,639,768][i];
     s+=(i<4?line(l,76,l+24,76,palette[i],3,i===1?'4 4':''):diamond(l+10,76,palette[i%6]));
     s+=txt(l+33,81,label,palette[i%6],17,600);
   }
   s+=txt(963,81,'2M bins',muted,15,500,'end');
   s+='<g transform="translate(30 104)">'+race(940,387,step,true)+'</g>';
   s+=rect(24,509,952,81,card,12);
   s+=txt(43,541,m?m[0]+'M   /   V3_DEV      tanh  '+pct(m[1],2)+'      JM  '+pct(m[2],2)+'      s1  '+pct(m[3]):'20–40M    /    The two schedules begin to diverge.',mint,21,700);
   s+=txt(43,571,m?'Diamonds show panel wins. The tanh reference had one forced exit at 100M.':
     'All 100M copies learned to move. At 200M only s1 kept moving regularly.',muted,17);
 }else{
   s+=txt(32,43,'What a joker move costs during training',fg,29,700);
   s+=txt(32,76,'Illustration  /  With a pair, Jolly adds Mult. Blueprint copies the joker immediately to its right.',muted,18);
   for(let i of [0,1]){
     let x=24+i*484,c=i?mint:orange;
     s+=rect(x,103,468,389,card,16)+txt(x+22,144,i?'Discounted moves':'Free moves',c,24,700)+
       txt(x+443,143,'γ = '+(i?gamma:D.old.toFixed(1)),c,20,600,'end');
     s+=txt(x+22,178,i?'Each extra move discounts future reward.':'A loop can keep the full future reward.',fg,17);
     s+='<g transform="translate('+ (x+6)+' 191)">'+cards(456,184,i,t)+'</g>';
     s+=txt(x+234,418,!i?'Swap, then undo':t<.15?'Multiplier first':t<.5?'Move Cavendish right':t<.66?'Blueprint copies Cavendish':'Play the hand',c,22,700,'middle');
     s+=txt(x+234,458,!i?'Back to the same order':t>=.5?'Add Mult   →   multiply   →   multiply again':t<.15?'Multiply before adding Mult':'Reordering…',fg,17,500,'middle');
   }
   s+=txt(32,540,'Measured at 200M    /    s1 averaged '+G[6].diag[2].toFixed(2)+' moves per game and hit the cap '+D.caps[0]+' times.',mint,20,700);
   s+=txt(32,577,'s2 and s3 each hit it once. The training change also reduced the credit trace parameter λ to '+lambda+'.',muted,17);
 }
 return svg(w,h,s,'Balatro RL training comparison');
}
function frame(id,t=0){
 return id<3?svg(1200,690,[board,survival,entropy][id](),'Overnight comparison'):movie(id,t);
}
"""

HTML = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Red Deck · Overnight experiments</title>
<style>
:root{
 color-scheme:light dark;
 --paper:var(--background,#fff);--ink:var(--foreground,#152538);--dim:var(--muted-foreground,#4c6077);
 --soft:var(--muted,#edf2f7);--panel:var(--card,#f6f8fb);--on:var(--card-foreground,#152538);
 --rule:var(--border,#d3dfe9);--focus:var(--primary,#075e67);--band:var(--accent,#e2effb);
 --bad:var(--destructive,#b33355);--warn:var(--warning,#865400);--good:var(--success,#067159);--hint:var(--info,#185c9e);
 --c0:var(--chart-1,#008069);--c1:var(--chart-2,#b34b11);--c2:var(--chart-3,#8054bd);
 --c3:var(--chart-4,#2167c1);--c4:var(--chart-5,#926100);--c5:var(--chart-6,#bf355a);
 --round:var(--radius,10px);--sans:var(--font-sans,"Helvetica Neue",Arial,sans-serif);--mono:var(--font-mono,Menlo,monospace);
}
@media(prefers-color-scheme:dark){:root{
 --paper:var(--background,#0d1624);--ink:var(--foreground,#edf5ff);--dim:var(--muted-foreground,#acbdd2);
 --soft:var(--muted,#1c2b3f);--panel:var(--card,#152235);--on:var(--card-foreground,#f0f6ff);
 --rule:var(--border,#35465b);--focus:var(--primary,#6de6cb);--band:var(--accent,#1c3450);
 --bad:var(--destructive,#fc859c);--warn:var(--warning,#f2d36f);--good:var(--success,#52e5bf);--hint:var(--info,#71baff);
 --c0:var(--chart-1,#52e5bf);--c1:var(--chart-2,#ffab76);--c2:var(--chart-3,#c19dff);
 --c3:var(--chart-4,#71baff);--c4:var(--chart-5,#f2d36f);--c5:var(--chart-6,#fc859c);
}}
*{box-sizing:border-box}body{margin:0;font:14px/1.42 var(--sans);color:var(--ink);font-variant-numeric:tabular-nums}
main{max-width:940px;margin:auto}section{padding:18px 0;border-top:1px solid var(--rule)}
section:first-child{padding-top:6px;border:0}h2{font-size:20px;letter-spacing:-.5px;margin:0 0 9px;line-height:1.24}
h2 span,.tag{font:600 12px var(--mono);color:var(--good);letter-spacing:.3px;margin-right:8px}
p{margin:7px 0 0;color:var(--dim)}strong{color:var(--ink)}button,input{cursor:pointer;font:inherit}
button,select{color:var(--ink);border:1px solid var(--rule);background:var(--panel);border-radius:var(--round);padding:7px 11px;font-weight:600;font-size:13px}
button[aria-pressed=true],button:hover{background:var(--soft);color:var(--focus);border-color:var(--focus)}
button:focus-visible,input:focus-visible,select:focus-visible{outline:2px solid var(--hint);outline-offset:2px}
.row,.tabs,.legend{display:flex;align-items:center;gap:6px}.tabs button{flex:1;line-height:1.25;align-self:stretch}
.row{justify-content:space-between}.legend{gap:6px 14px;flex-wrap:wrap;font-weight:600;font-size:12px;margin:10px 0}
.times{position:relative;height:65px;font:12px var(--mono);color:var(--dim)}
.times>div{position:absolute;top:26px;height:10px;border-radius:3px}
.times b{position:absolute;top:4px;font-weight:500}.times i{position:absolute;top:42px;transform:translateX(-65%);font:600 12px var(--sans);white-space:nowrap;color:var(--warn)}
.times em{width:2px;position:absolute;top:19px;height:22px;background:var(--warn)}
.detail{background:var(--panel);color:var(--on);padding:10px 13px;border-radius:var(--round);margin-top:8px;font-size:13px;line-height:1.45}
#deck{height:163px;background:#101c30;border-radius:var(--round);margin-top:10px;display:flex;justify-content:center;align-items:center}
#cardsText{min-height:41px}#chart{height:263px}#scrub{flex:1;min-width:60px;accent-color:var(--focus)}output{min-width:51px;text-align:right;font:600 14px var(--mono)}
#milestone{min-height:44px}.small{font-size:12px}.scroll{overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:13px;text-align:right}
th,td{padding:6px 5px;border-bottom:1px solid var(--rule);white-space:nowrap}th:first-child,td:first-child{text-align:left}
th{font-size:12px;color:var(--dim)}#funnel{height:169px;margin-top:6px}select{max-width:65%}
@media(max-width:520px){body{font-size:13px}button,select{padding:6px 4px;font-size:12px}section{padding:14px 0}h2{font-size:18px}
 .legend{gap:4px 7px;font-size:11px}#deck{height:141px}#cardsText{min-height:58px}#milestone{min-height:58px}.detail{padding:8px 9px}.tabs{gap:4px}}
</style></head><body><main>
<section><h2><span>01</span>Overnight on Red Deck</h2>
<div class="row"><b>21–22 Dec 2026</b><span class="tag">SGT · WHITE STAKE</span></div>
<div id="timeline" class="times"></div><div class="tabs" id="events"></div>
<div id="eventText" class="detail" aria-live="polite"></div></section>
<section><h2><span>02</span>Why move a joker?</h2>
<div class="tabs" id="modes"></div><div id="deck"></div>
<p id="cardsText"></p><div class="row"><span class="small">Illustration · no hand scores inferred</span><button id="freeze">Pause cards</button></div>
</section>
<section><h2><span>03</span>Which copies kept moving?</h2>
<div class="row"><strong id="headline"></strong><span class="tag">V3_DEV</span></div>
<div class="legend" id="legend"></div><div id="chart"></div>
<div class="row"><button id="play">Play</button><input type="range" id="scrub" min="0" max="200" step="2" value="200" aria-label="Millions of real steps"><output id="step"></output></div>
<div id="milestone" class="detail"></div>
<p class="small">JM allows joker moves. Lines average logs in 2M-step bins. Diamonds mark separate V3_DEV panels. The 100M tanh checkpoint had one forced exit. Blue Deck requires two consecutive 50% results on the separate 300-deal panel.</p>
</section>
<section><h2><span>04</span>Who cleared the late bosses?</h2>
<div id="views" class="tabs"></div><div id="funnel"></div>
<div class="scroll"><table><thead><tr><th>Share past boss</th><th>Ante 6</th><th>Ante 7</th><th>Win</th></tr></thead><tbody id="survive"></tbody></table></div>
<p id="interpret"></p>
<div class="detail"><div class="row"><strong>Next test</strong><select id="next" aria-label="Proposed next experiment"><option>Option A · Shorter decay</option><option>Option B · Gentler discount</option></select></div><p id="proposal"></p></div>
</section></main><script>
const D=__DATA__;
__SHARED__
const $=id=>document.getElementById(id), time=i=>T[i][0], at=i=>100*T[i][1]+'%';
function tabs(id,labels,active,select,hover=false){
 const el=$(id);
 labels.forEach((label,i)=>{
   const b=document.createElement('button'); b.textContent=label;
   b.onclick=()=>{[...el.children].forEach((e,j)=>e.setAttribute('aria-pressed',i===j));select(i)};
   if(hover){b.onmouseenter=()=>select(i);b.onmouseleave=()=>select([...el.children].findIndex(e=>e.getAttribute('aria-pressed')==='true'))}
   el.append(b);
 });
 el.children[active].click();
}
const events=[
 [0,1,3,'SiLU check','Without moves, tanh won '+pct(G[0].avg,2)+' and SiLU won '+pct(G[1].avg,2)+'. The six training copies per recipe did not clearly separate.'],
 [2,3,2,'Canary',D.canary+' · All three copies passed the short checks for move use, cap hits and move probability.'],
 [3,5,4,'100M','All three copies learned to reorder. They won '+fmt(G[3].wins)+' of '+fmt(G[3].games)+' V3_DEV games ('+pct(G[3].avg,2)+').'],
 [6,7,0,'200M','Evaluation finished at '+time(7)+'. The '+time(8)+' readout recorded '+fmt(G[4].wins)+' wins in '+fmt(G[4].games)+' games. Only s1 used moves regularly.']
];
$('timeline').innerHTML='<b>'+time(0)+'</b><b style="right:0">'+time(8)+' readout</b><div style="width:100%;background:var(--soft)"></div>'+
 events.map(([a,b,c])=>'<div style="left:'+at(a)+';width:'+100*(T[b][1]-T[a][1])+'%;background:var(--c'+c+')"></div>').join('')+
 '<em style="left:'+at(4)+'"></em><i style="left:'+at(4)+'">Owner asleep ~'+time(4)+'</i>';
tabs('events',events.map(e=>e[3]),3,i=>{let [a,b,c,label,desc]=events[i];$('eventText').innerHTML='<b style="color:var(--c'+c+')">'+time(a)+'–'+time(b)+' · '+label+'</b> &nbsp;'+desc},true);
let mode=1,view=1,step=200,playing=false,elapsed=0,paused=matchMedia('(prefers-reduced-motion: reduce)').matches;
function deck(){
 let w=$('deck').clientWidth,h=$('deck').clientHeight;
 if(mode===2){
   let s=txt(15,25,'Entropy weight · proposed change',fg,15,700);
   for(let [i,n,c] of [[0,200,mint],[1,100,gold]]){
     let y=46+i*42,progress=clamp(elapsed/5000),duration=200*progress;
     s+=txt(15,y+9,i?'Option A':'200M',c,13,700);
     const v=interp(start,end,clamp(duration/n));
     s+=rect(92,y-3,w-165,13,grid,5)+rect(92,y-3,(w-165)*v/start,13,c,5)+txt(w-12,y+9,v.toFixed(3),c,13,700,'end');
   }
   s+=txt(w/2,h-10,Math.round(200*clamp(elapsed/5000))+'M real steps',muted,13,600,'middle');
   $('deck').innerHTML=svg(w,h,s,'Proposed shorter entropy decay');
 }else $('deck').innerHTML=cards(w,h,mode,paused&&elapsed===0?.75:elapsed/6500);
}
tabs('modes',['Old γ='+D.old.toFixed(1)+' · Fidget','New γ='+gamma+' · Clean swap','200M starvation vs Option A'],1,i=>{
  mode=i;elapsed=0;deck();
  $('cardsText').textContent=['A swap and its undo keep the full future reward. The agent can repeat moves without improving the hand.',
   'Extra moves reduce future credit. With a pair, Jolly adds Mult first. Blueprint then copies Cavendish. At 200M, s1 hit the move cap '+D.caps[0]+' times in '+fmt(G[6].games)+' games.',
   's2 and s3 rarely moved. Option A would reduce the entropy bonus sooner to test whether more copies keep trying moves. The outcome is unknown.'][i]
});
function freeze(){ $('freeze').textContent=paused?'Animate':'Pause animation' }
freeze();$('freeze').onclick=()=>{paused=!paused;freeze()};
$('headline').textContent=pct(G[4].avg,2)+' pooled · '+pct(G[6].avg)+' for s1';
$('legend').innerHTML=['━ s1','┄ s2','━ s3','━ 100M mean','◆ tanh','◆ JM pooled','◆ s1'].map((v,i)=>'<span style="color:var(--c'+(i%6)+')">'+v+'</span>').join('');
function draw(){
 $('chart').innerHTML=race($('chart').clientWidth,263,step);
 $('scrub').value=step;$('step').textContent=step+'M';
 let m=M.filter(r=>r[0]<=step).at(-1);
 $('milestone').innerHTML=m?'<strong>'+m[0]+'M V3_DEV</strong> &nbsp; tanh '+pct(m[1],2)+' · JM '+pct(m[2],2)+' · s1 '+pct(m[3]):
 'Watch the shaded 20–40M window. Move share rises on the short schedule. On the long schedule, s2 and s3 stay near zero.';
}
function play(b){playing=b;$('play').textContent=b?'Pause':step===200?'Replay':'Play'}
$('play').onclick=()=>{if(step===200)step=0;play(!playing);draw()};
$('scrub').oninput=e=>{step=+e.target.value;play(false);draw()};
function funnel(){
 const w=$('funnel').clientWidth,h=169,ids=view?[2,5,6,4]:[0,1,3],colors=['var(--c3)','var(--c1)','var(--c0)','var(--c2)'];
 let s='',dx=(w-36)/8;
 for(let n of [0,.5,1])s+=txt(31,139-n*125,pct(n,0),'var(--dim)',11,500,'end')+line(35,135-n*125,w,135-n*125,'var(--rule)',1);
 for(let i=0;i<8;i++){
   s+=txt(36+dx*(i+.5),156,i+1,'var(--dim)',12,600,'middle');
   ids.forEach((id,j)=>{let size=dx*.8/ids.length,v=125*G[id].bosses[i];
     s+=rect(36+dx*(i+.1)+j*size,135-v,size-1,v,colors[j],2)})
 }
 $('funnel').innerHTML=svg(w,h,s,'Share surviving each boss, Antes 1 to 8');
 $('survive').innerHTML=ids.map((id,j)=>'<tr><td style="color:'+colors[j]+';font-weight:600">'+(id===4?'JM pooled':G[id].name)+'</td>'+G[id].bosses.slice(5).map(n=>'<td>'+pct(n)+'</td>').join('')+'</tr>').join('');
 $('interpret').textContent=view?'At 200M, s1 averaged '+G[6].diag[2].toFixed(2)+' moves per game. s2 and s3 averaged '+G[5].diag[2].toFixed(3)+'. These copies differed in more than joker order.':
 'JM means the agent can move jokers. The 100M JM recipe used three training copies. The other recipes used six each.';
}
tabs('views',['100M comparison','200M breakdown'],1,i=>{view=i;funnel()});
$('next').onchange=()=>{$('proposal').textContent=$('next').selectedIndex?
 'Untested. Keep the long schedules and try a smaller discount per move. Check whether repeated swaps return.':
 'Recommended, untested. Let entropy fall to '+end+' by 100M while the learning rate falls over 200M or 300M. Check whether all copies keep moving and win more often.'};
$('next').onchange();play(false);draw();
addEventListener('resize',()=>{draw();deck();funnel()});
let last=performance.now(),clock=0;
function tick(now){
 const dt=Math.min(now-last,100);
 if(dt>=33){
   last=now;
   if(!paused){elapsed=(elapsed+dt)%6500;deck()}
   if(playing){clock+=dt;if(clock>=90){step+=2;clock-=90;if(step>=200)play(false);draw()}}
 }
 requestAnimationFrame(tick)
}
requestAnimationFrame(tick);
</script></body></html>"""

RENDER = r"""
const {chromium}=require(process.env.PLAYWRIGHT),fs=require('fs'),assert=require('assert'),
      {spawn}=require('child_process'),{once}=require('events'),{pathToFileURL}=require('url');
(async()=>{
 const {files,script}=JSON.parse(fs.readFileSync(0,'utf8'));
 const browser=await chromium.launch({executablePath:process.env.CHROME,args:['--disable-gpu','--disable-background-networking']});
 try{
  const page=await browser.newPage({deviceScaleFactor:2,viewport:{width:1200,height:690}});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.setContent('<style>body{margin:0}</style><script>'+script+'</script>');
  for(let id=0;id<5;id++){
    if(id===3)await page.setViewportSize({width:1000,height:610});
    if(id<3){
      await page.evaluate(i=>document.body.innerHTML=frame(i),id);
      const issues=await page.evaluate(()=>{
        const b=[...document.querySelectorAll('text')].map(e=>[e.textContent,e.getBoundingClientRect()]);
        return b.flatMap(([s,r],i)=>[
          ...(r.top<0||r.bottom>690||r.left<0||r.right>1200?[s]:[]),
          ...b.slice(i+1).filter(([t,q])=>Math.min(q.right,r.right)-Math.max(q.left,r.left)>1&&
          Math.min(q.bottom,r.bottom)-Math.max(q.top,r.top)>3).map(([t])=>[s,t])])
      });
      assert.deepEqual(issues,[]);console.log(files[id],'no label collisions');
      await page.screenshot({path:files[id]});
      continue;
    }
    const ff=spawn('/opt/homebrew/bin/ffmpeg',['-loglevel','error','-y','-threads','2','-framerate','15',
      '-f','image2pipe','-vcodec','png','-i','pipe:0','-filter_complex_threads','2','-filter_complex',
      'scale=1000:610:flags=lanczos,split[a][b];[a]palettegen=stats_mode=full[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle',
      '-loop','0',files[id]],{stdio:['pipe','ignore','inherit']});
    const done=once(ff,'close');
    for(let i=0;i<96;i++){
      await page.evaluate(([id,t])=>{document.body.innerHTML=frame(id,t)},[id,i/96]);
      if(!ff.stdin.write(await page.screenshot()))await once(ff.stdin,'drain');
    }
    ff.stdin.end();assert.equal((await done)[0],0);
  }
  await page.close();
  const ui=await browser.newPage({reducedMotion:'reduce'});
  ui.on('pageerror',e=>errors.push(e.message));
  await ui.goto(pathToFileURL(files[5]).href);
  for(const width of [360,728]){
    await ui.setViewportSize({width,height:800});
    await ui.emulateMedia({colorScheme:width===360?'light':'dark',reducedMotion:'reduce'});
    await ui.waitForFunction(()=>document.querySelector('#chart svg')?.clientWidth===innerWidth);
    const heights=[];
    for(let i=0;i<4;i++){
      for(let name of ['events','modes','views'])await ui.locator('#'+name+' button').nth(i%await ui.locator('#'+name+' button').count()).click();
      await ui.selectOption('#next',{index:i%2});
      const [height,overflow]=await ui.evaluate(()=>[document.body.offsetHeight,document.body.scrollWidth-innerWidth]);
      heights.push(height);assert.equal(overflow,0);assert(height<=1900);
    }
    await ui.locator('#scrub').fill('150');
    assert((await ui.innerText('#milestone')).includes('150M'));
    await ui.click('#play');await ui.waitForFunction(()=>+document.querySelector('#scrub').value>150);
    await ui.click('#play');await ui.locator('#scrub').fill('200');
    console.log('Dashboard',width,'px, heights',heights);
  }
  await ui.close();assert.deepEqual(errors,[]);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
"""


def main():
    data = json.dumps(collect(), separators=(",",":"),allow_nan=False)
    (OUT/FILES[5]).write_text(HTML.replace("__DATA__",data).replace("__SHARED__",SHARED))
    cache = Path.home()/".cache"
    browser = sorted((cache/"hyperframes/chrome/chrome-headless-shell").glob("*/*/chrome-headless-shell"))[-1]
    playwright = cache/"codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright-core"
    env = dict(os.environ, CHROME=str(browser), PLAYWRIGHT=str(playwright),TMPDIR=str(OUT))
    script = "const D="+data+";"+SHARED+FIGURES
    subprocess.run(["node","-e",RENDER], input=json.dumps(dict(files=FILES,script=script)),
                   cwd=OUT, env=env, text=True, check=True)
    for i, name in enumerate(FILES):
        file = OUT/name
        assert file.stat().st_size
        print(name, file.stat().st_size,"bytes",end=" ")
        if i<5:
            with Image.open(file) as im:
                assert im.size == ((2400,1380) if i<3 else (1000,610))
                print(im.size,im.n_frames,"frames",end=" ")
                if i>=3:
                    assert im.n_frames==96 and im.info["loop"]==0
                    duration=0
                    for n in range(im.n_frames):
                        im.seek(n)
                        im.load()
                        duration+=im.info["duration"]
                    assert 6300<=duration<=6500
                    print(duration,"ms",end="")
                else:
                    im.load()
        print()


if __name__ == "__main__":
    main()

/* Full Court: data helpers and the projection model, shared by Home and Projections.
   Reads window.FC (data.js, written by scripts/build.py). */
(function(){
const D = window.FC || {teams:[], played:[], today:{games:[]}, future:[], net:{}, quads:{}};
const CONF = {B10:'Big Ten',ACC:'ACC',B12:'Big 12',SEC:'SEC',A10:'Atlantic 10',SB:'Sun Belt',Amer:'American',CAA:'Coastal',
  Metro:'MAAC',BW:'Big West',Horz:'Horizon',MAC:'MAC',Slnd:'Southland',SWAC:'SWAC',BE:'Big East',MVC:'Missouri Valley',
  SC:'Southern',BSky:'Big Sky',WCC:'WCC',MWC:'Mountain West',CUSA:'Conference USA',Pat:'Patriot',P12:'Pac-12',BSth:'Big South',
  UAC:'United Athletic',OVC:'Ohio Valley',AE:'America East',NEC:'Northeast',Ivy:'Ivy League',Sum:'Summit',MEAC:'MEAC',ASun:'ASUN'};

const TEAMS = D.teams.map((r,i)=>{
  const [w,l]=String(r[2]).split('-').map(Number);
  return {name:r[0], conf:r[1], confName:CONF[r[1]]||r[1], w:w||0, l:l||0, oe:r[3], de:r[4], bar:r[5], tempo:r[6]||68, wab:r[7]||0,
          em:r[3]-r[4], trk:i+1, net:(D.net||{})[r[0]]||null, quad:(D.quads||{})[r[0]]||null};
});
const BY = {}; TEAMS.forEach(t=>BY[t.name]=t);

/* AP poll rank by team name (or null). Without a poll, nothing is ranked. */
const AP = {};
if (D.poll && D.poll.ranks) D.poll.ranks.forEach(r=>{ if (r.ok!==false && BY[r.team]) AP[r.team]=r.rank; });
const hasPoll = Object.keys(AP).length >= 20;

/* ---------------- dates and times (US Eastern) */
const TZ = 'America/New_York';
const etDay = (d)=>{ const p=new Intl.DateTimeFormat('en-CA',{timeZone:TZ,year:'numeric',month:'2-digit',day:'2-digit'}).format(d); return p; };
const todayET = ()=>etDay(new Date());
const addDays = (iso,n)=>{ const d=new Date(iso+'T12:00:00Z'); d.setUTCDate(d.getUTCDate()+n); return d.toISOString().slice(0,10); };
const fmtTime = (iso)=>{ if(!iso) return ''; const d=new Date(iso.length===17?iso.replace('Z',':00Z'):iso); if(isNaN(d)) return '';
  const s = new Intl.DateTimeFormat('en-US',{timeZone:TZ,hour:'numeric',minute:'2-digit'}).format(d);
  return s==='12:00 AM' ? '' : s; };   // ESPN lists games with no time yet at midnight Eastern
const fmtDay = (iso,opts)=>new Intl.DateTimeFormat('en-US',Object.assign({timeZone:'UTC',weekday:'short',month:'short',day:'numeric'},opts||{})).format(new Date(iso+'T12:00:00Z'));
const esc = (s)=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

/* ---------------- game odds
   Expected margin = efficiency gap per 100 possessions x average tempo / 100, plus 3.2 points for the home team.
   Win chance = normal curve with an 11-point spread. */
const HCA = 3.2, SD = 11;
function phi(x){ const t=1/(1+0.2316419*Math.abs(x)); const d=0.3989423*Math.exp(-x*x/2);
  const p=d*t*(0.3193815+t*(-0.3565638+t*(1.781478+t*(-1.821256+t*1.330274)))); return x>0?1-p:p; }
function margin(h,a,neutral){ return (h.em-a.em)*((h.tempo+a.tempo)/2)/100 + (neutral?0:HCA); }
function winProb(h,a,neutral){ return phi(margin(h,a,neutral)/SD); }
const pct = (p)=>Math.min(99,Math.max(1,Math.round(p*100)));

/* ---------------- what is left to play */
function upcoming(){
  const today = todayET(), seen = new Set(), out = [];
  ((D.today||{}).games||[]).forEach(g=>{
    const begun = g.start && new Date(g.start.length===17?g.start.replace('Z',':00Z'):g.start) < new Date();
    if (g.date===today && g.state==='pre' && !begun && BY[g.home] && BY[g.away] && !seen.has(g.id)) {
      seen.add(g.id); out.push({id:g.id, date:g.date, h:BY[g.home], a:BY[g.away], neutral:!!g.neutral, start:g.start, tv:g.tv||''});
    }
  });
  (D.future||[]).forEach(r=>{
    const [date,home,away,neutral,id,start,tv]=r;
    if (date<today || seen.has(id) || !BY[home] || !BY[away]) return;
    seen.add(id); out.push({id, date, h:BY[home], a:BY[away], neutral:!!neutral, start:start||'', tv:tv||''});
  });
  out.sort((x,y)=>x.date<y.date?-1:x.date>y.date?1:(x.start||'')<(y.start||'')?-1:1);
  return out;
}
const UPCOMING = upcoming();

/* conference record so far, from the season's final scores */
const CONF_SO_FAR = {};
TEAMS.forEach(t=>CONF_SO_FAR[t.name]=[0,0]);
(D.played||[]).forEach(([date,a,b,as,bs])=>{
  const A=BY[a], B=BY[b]; if(!A||!B||A.conf!==B.conf) return;
  const aw = as>bs; CONF_SO_FAR[a][aw?0:1]++; CONF_SO_FAR[b][aw?1:0]++;
});

/* ---------------- the projection
   Resume: Wins Above Bubble (what a bubble-level team would be expected to do against the same schedule).
   The season's played games come from Torvik's WAB; each remaining game adds (result - bubble team's win chance),
   where result is your pick (1 or 0) or, for a game you did not pick, the team's win chance.
   Seed list: 65% projected WAB and 35% efficiency margin, each scaled across Division I. Resume and quality are
   the two families of numbers on the committee's team sheets.
   Field (2027 format): one automatic bid per conference (projected regular-season conference leader),
   the best remaining teams as at-large bids up to 76. The 12 lowest at-large teams and the 12 lowest
   automatic qualifiers play in the Opening Round. */
const FIELD = 76, OR_AT = 12, OR_AUTO = 12, W_RES = 0.65;
const sortedEm = TEAMS.slice().sort((a,b)=>b.em-a.em);
const BUBBLE = sortedEm[Math.min(44, sortedEm.length-1)] || {em:12, tempo:68};

function project(picks){
  picks = picks || {};
  const P = {};
  TEAMS.forEach(t=>P[t.name]={t, w:t.w, l:t.l, dw:0, cw:CONF_SO_FAR[t.name][0], cl:CONF_SO_FAR[t.name][1]});
  UPCOMING.forEach(g=>{
    const pk = picks[g.id];
    const pH = winProb(g.h,g.a,g.neutral);
    const rH = pk==='h'?1:pk==='a'?0:pH;
    const bubAtHome = winProb(BUBBLE,g.a,g.neutral);          // bubble team in the home team's spot
    const bubAway = 1-winProb(g.h,BUBBLE,g.neutral);          // bubble team in the away team's spot
    const H=P[g.h.name], A=P[g.a.name];
    H.w+=rH; H.l+=1-rH; H.dw+=rH-bubAtHome;
    A.w+=1-rH; A.l+=rH; A.dw+=(1-rH)-bubAway;
    if (g.h.conf===g.a.conf){ H.cw+=rH; H.cl+=1-rH; A.cw+=1-rH; A.cl+=rH; }
  });
  const rows = Object.values(P);
  rows.forEach(r=>r.wab=r.t.wab+r.dw);
  const z = (k)=>{ const v=rows.map(r=>k(r)); const m=v.reduce((a,b)=>a+b,0)/v.length; const s=Math.sqrt(v.reduce((a,b)=>a+(b-m)*(b-m),0)/v.length)||1; return r=>(k(r)-m)/s; };
  const zw=z(r=>r.wab), ze=z(r=>r.t.em);
  rows.forEach(r=>r.score=W_RES*zw(r)+(1-W_RES)*ze(r));
  rows.sort((a,b)=>b.score-a.score);
  rows.forEach((r,i)=>r.overall=i+1);
  // automatic bids: best projected conference record, ties to the better score
  const byConf = {};
  rows.forEach(r=>{ (byConf[r.t.conf]=byConf[r.t.conf]||[]).push(r); });
  const autos = new Set();
  Object.values(byConf).forEach(list=>{
    let best=null, bp=-1;
    list.forEach(r=>{ const g=r.cw+r.cl; const pct=g? r.cw/g : 0; if (pct>bp+1e-9 || (Math.abs(pct-bp)<1e-9 && best && r.score>best.score)) {best=r; bp=pct;} });
    if (best){ best.auto=true; autos.add(best); }
  });
  const nAt = Math.max(0, FIELD-autos.size);
  const others = rows.filter(r=>!r.auto);
  others.forEach((r,i)=>r.alRank=i+1);
  const atLarge = others.slice(0,nAt);
  atLarge.forEach(r=>r.atLarge=true);
  const field = rows.filter(r=>r.auto||r.atLarge);
  field.forEach((r,i)=>{ r.inField=true; r.sl=i+1; });
  // Opening Round: lowest 12 at-large and lowest 12 automatic qualifiers, paired neighbor with neighbor
  const lowAt = atLarge.slice(-OR_AT), lowAuto = field.filter(r=>r.auto).slice(-OR_AUTO);
  lowAt.concat(lowAuto).forEach(r=>r.or=true);
  const entries = field.filter(r=>!r.or).map(r=>({teams:[r], score:r.score}));
  [lowAt, lowAuto].forEach(list=>{ for(let i=0;i+1<list.length;i+=2) entries.push({teams:[list[i],list[i+1]], score:list[i].score, or:true, kind:list===lowAt?'at':'auto'}); });
  entries.sort((a,b)=>b.score-a.score);
  const lines = [];
  entries.forEach((e,i)=>{ const ln=Math.floor(i/4)+1; e.line=ln; e.teams.forEach(r=>r.seed=ln); (lines[ln-1]=lines[ln-1]||[]).push(e); });
  const lastIn = atLarge.slice(-4).reverse();
  const firstOut = others.slice(nAt, nAt+4);
  const out = {}; rows.forEach(r=>out[r.t.name]=r);
  return {rows, byName:out, lines, field, lastIn, firstOut, autos:autos.size, atLarge:nAt, cut:nAt};
}

/* ---------------- picks saved in this browser */
const PKEY='fullcourt-picks-v1', TKEY='fullcourt-myteam-v1';
function loadPicks(){ try{ const p=JSON.parse(localStorage.getItem(PKEY)||'{}'); return p&&typeof p==='object'?p:{}; }catch(e){ return {}; } }
function savePicks(p){ try{ localStorage.setItem(PKEY, JSON.stringify(p)); }catch(e){} }
function loadMyTeam(){ try{ const n=localStorage.getItem(TKEY); return BY[n]?n:null; }catch(e){ return null; } }
function saveMyTeam(n){ try{ n?localStorage.setItem(TKEY,n):localStorage.removeItem(TKEY); }catch(e){} }

/* ---------------- quads (NCAA): by opponent NET and where the game is played */
function quadOf(oppNet, where){ // where: 'home' | 'away' | 'neutral'
  if (!oppNet) return 4;
  const cut = where==='home'?[30,75,160]:where==='away'?[75,135,240]:[50,100,200];
  return oppNet<=cut[0]?1:oppNet<=cut[1]?2:oppNet<=cut[2]?3:4;
}
/* every final score by team: {date, opp, us, them, home} newest first */
const PLAYED_BY = {};
TEAMS.forEach(t=>PLAYED_BY[t.name]=[]);
(D.played||[]).forEach(([date,a,b,as,bs])=>{
  if (PLAYED_BY[a]) PLAYED_BY[a].push({date, opp:b, us:as, them:bs, home:true});
  if (PLAYED_BY[b]) PLAYED_BY[b].push({date, opp:a, us:bs, them:as, home:false});
});
Object.values(PLAYED_BY).forEach(l=>l.sort((x,y)=>x.date<y.date?1:-1));
/* ---------------- final scores by game id, and the record of your picks */
const RESULT_BY_ID = {};
(D.played||[]).forEach(([date,a,b,as,bs,id])=>{ if (id && as!==bs) RESULT_BY_ID[id] = as>bs ? {w:a,l:b,ws:as,ls:bs} : {w:b,l:a,ws:bs,ls:as}; });
((D.today||{}).games||[]).forEach(g=>{ if (g.state==='post' && g.id && g.hs!==g.as && !RESULT_BY_ID[g.id]) RESULT_BY_ID[g.id] = g.hs>g.as ? {w:g.home,l:g.away,ws:g.hs,ls:g.as} : {w:g.away,l:g.home,ws:g.as,ls:g.hs}; });
const HKEY = 'fullcourt-pickhist-v1';
function loadHist(){ try{ const h=JSON.parse(localStorage.getItem(HKEY)||'{}'); return h&&typeof h==='object'?h:{}; }catch(e){ return {}; } }
function saveHist(h){ try{ localStorage.setItem(HKEY, JSON.stringify(h)); }catch(e){} }
/* remember what you picked, in a form that survives the game being played: side, both teams, date, and the model's chance for your side */
function noteHist(g, side){
  const h = loadHist();
  if (!side) delete h[g.id];
  else { const pH = winProb(g.h,g.a,g.neutral); h[g.id] = {s:side, h:g.h.name, a:g.a.name, d:g.date, p:Math.round((side==='h'?pH:1-pH)*1000)/1000, t:Date.now()}; }
  saveHist(h);
}
/* picks made before the record existed: add the ones whose games are still ahead */
function backfillHist(picks, byId){
  const h = loadHist(); let n = 0;
  Object.keys(picks).forEach(id=>{ if (!h[id] && byId[id]) { const g=byId[id], pH=winProb(g.h,g.a,g.neutral); h[id]={s:picks[id], h:g.h.name, a:g.a.name, d:g.date, p:Math.round((picks[id]==='h'?pH:1-pH)*1000)/1000, t:Date.now()}; n++; } });
  if (n) saveHist(h);
}
/* grade every remembered pick against final scores */
function gradeHist(){
  const h = loadHist(), rows = [];
  Object.keys(h).forEach(id=>{ const e=h[id], r=RESULT_BY_ID[id]; const picked = e.s==='h'?e.h:e.a;
    rows.push({id, e, picked, res: r ? (r.w===picked?'W':'L') : null, score: r}); });
  rows.sort((x,y)=>x.e.d<y.e.d?1:x.e.d>y.e.d?-1:(y.e.t-x.e.t));
  const done = rows.filter(r=>r.res), W = done.filter(r=>r.res==='W').length, L = done.length-W;
  const split = (f)=>{ const d=done.filter(f); const w=d.filter(r=>r.res==='W').length; return [w, d.length-w]; };
  let streak = 0, kind = ''; for (const r of done) { if (!kind) kind=r.res; if (r.res!==kind) break; streak++; }
  return {rows, done, pending: rows.length-done.length, W, L, pct: done.length ? W/done.length : null,
    fav: split(r=>r.e.p>=.5), dog: split(r=>r.e.p<.5), exp: done.reduce((a,r)=>a+(r.e.p||0),0),
    last10: done.slice(0,10).map(r=>r.res).join(''), streak: kind ? kind+streak : ''};
}
const teamUrl = (name)=>'team.html?t='+encodeURIComponent(name);
const ESPN = D.espn||{};
const logoOf = (name)=>(ESPN[name]||[])[1]||'';
const coachOf = (name)=>(ESPN[name]||[])[2]||'';
const espnId = (name)=>(ESPN[name]||[])[0]||'';
/* team logo as a small <img>: ESPN's resizer for a light file, the full image if that fails, nothing if both fail */
const logoUrl = (name, px)=>{ const u = logoOf(name); if (!u) return ''; const m = /\/i\/teamlogos\/[^?]+\.png/.exec(u);
  return m ? 'https://a.espncdn.com/combiner/i?img='+m[0]+'&h='+(px*2)+'&w='+(px*2) : u; };
const logoImg = (name, px, cls)=>{ const u = logoOf(name); if (!u) return '';
  return `<img class="tl${cls?' '+cls:''}" src="${esc(logoUrl(name,px))}" data-raw="${esc(u)}" alt="" width="${px}" height="${px}" loading="lazy" onerror="if(this.dataset.f){this.remove()}else{this.dataset.f=1;this.src=this.dataset.raw}">`; };

/* ---------------- labels */
const rankTag = (name)=>{ if (hasPoll) return AP[name]?'#'+AP[name]:''; const t=BY[name]; return t&&t.net&&t.net<=25?'#'+t.net:''; };
const record = (name)=>{ const t=BY[name]; return t?t.w+'–'+t.l:''; };
const initials = (name)=>String(name).replace(/[^A-Za-z ]/g,' ').split(/\s+/).filter(Boolean).slice(0,2).map(s=>s[0]).join('').toUpperCase()||'?';

window.FCX = {D, TEAMS, BY, AP, hasPoll, CONF, todayET, addDays, fmtTime, fmtDay, esc, winProb, margin, UPCOMING, project,
  pct, quadOf, PLAYED_BY, CONF_SO_FAR, teamUrl, logoOf, logoImg, coachOf, espnId, loadPicks, savePicks, noteHist, backfillHist, gradeHist, loadHist, RESULT_BY_ID, loadMyTeam, saveMyTeam, rankTag, record, initials, FIELD, BUBBLE};
})();

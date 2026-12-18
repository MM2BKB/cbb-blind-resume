#!/usr/bin/env python3
"""Builds the Full Court site into _site/ from templates/, assets/ and the files in data/.

Pages:
  index.html        Home: today's games, game of the night, AP Top 25
  projections.html  Pick upcoming games and see the projected 76-team field
  team.html         Teams: every team (searchable), or one team's page with ?t=Name
  resume.html       Blind Resume: rank anonymous resumes three at a time
Every page gets the same Full Court header. Home and Projections share assets/fc.css,
assets/fc.js and data.js (all ratings, ranks and schedules in one file).
"""
import csv, json, os, shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.environ.get("FC_DATA") or os.path.join(ROOT, "data")   # FC_DATA lets you build from test data
OUT = os.path.join(ROOT, "_site")
def p(*a): return os.path.join(ROOT, *a)
def d(*a): return os.path.join(DATA, *a)
def jload(name, default):
    try:
        return json.load(open(d(name)))
    except (OSError, ValueError):
        return default
# JSON for embedding inside an HTML <script>: escape the characters that could
# end the script or start a comment, so a poisoned feed value can't break out.
def js(x): return json.dumps(x, separators=(",", ":")).replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")

# Text that will sit inside a `backtick` template literal in an inline script:
# drop backticks and backslashes (string/escape breakout) and $ (${} interpolation),
# and neutralize "<" so "</script>" can't close the tag. Real team data is unaffected.
def tl(s): return str(s).replace("\\", "").replace("`", "").replace("$", "").replace("<", "\\u003c")

# ------------------------------------------------------------------ data
raw_src = open(d("teams.csv")).read().strip("\n")
teams = [r for r in csv.reader(raw_src.splitlines()) if len(r) >= 8]
raw = tl(raw_src)
game_rows = []
with open(d("games.csv"), newline="") as f:
    for r in list(csv.reader(f))[1:]:
        if len(r) >= 6:
            game_rows.append(r)
lines = [",".join((tl(x).replace(",", " ") if i < 2 else tl(x)) for i, x in enumerate(r[1:6] + [r[0]])) for r in game_rows]
meta = jload("meta.json", {})
sched = jload("schedule.json", {"games": []})
future = jload("future.json", {"games": []})
poll = jload("poll.json", None)
rosters = jload("rosters.json", {})
net, netq = {}, {}
if os.path.exists(d("net.csv")):
    with open(d("net.csv"), newline="") as f:
        for r in list(csv.reader(f))[1:]:
            if len(r) >= 2 and r[0].isdigit():
                net[r[1]] = int(r[0])
                netq[r[1]] = [(x if x else "") for x in (r[2:6] + [""] * 4)[:4]]
src = "NET" if len(net) >= 300 else "Torvik"
updated = meta.get("updated", "not yet updated")

# one compact file for Home and Projections
fc_data = {
    "updated": updated,
    "src": src,
    # name, conf, record, adjOE, adjDE, barthag, tempo, WAB
    "teams": [[r[0], r[1], r[2], float(r[3]), float(r[4]), float(r[5]), float(r[6]), float(r[7])] for r in teams],
    "net": net if src == "NET" else {},
    "quads": netq if src == "NET" else {},
    # played games: date, team, opp, team score, opp score (from the team listed first's side)
    "played": [[r[0], r[1], r[2], int(r[3]), int(r[4]), r[5]] for r in game_rows if r[3].isdigit() and r[4].isdigit()],
    "today": sched,
    "future": future.get("games", []),
    "futureGenerated": future.get("generated", ""),
    "poll": poll,
    # ESPN id, logo and coach per team; full rosters live in rosters/<id>.json
    "espn": {n: [v.get("id", ""), v.get("logo", ""), v.get("coach", "")] for n, v in rosters.items()},
}

# ------------------------------------------------------------------ shared header
NAV = [("index.html", "Home"), ("projections.html", "Projections"), ("team.html", "Teams"), ("resume.html", "Blind Resume")]
def header(active):
    links = "".join(
        f'<a href="{href}"{" aria-current=\"page\"" if href == active else ""}>{label}</a>' for href, label in NAV)
    return f"""<style>
.fc-top{{display:block;margin:0;padding:0;border:0;background:#121212;color:#F4F1EA;font-family:Inter,system-ui,-apple-system,'Segoe UI',sans-serif;position:relative;z-index:5}}
.fc-top-in{{max-width:1280px;margin:0 auto;padding:12px 32px;display:flex;flex-wrap:wrap;align-items:center;gap:8px 24px}}
.fc-logo{{display:flex;align-items:center;gap:10px;color:#F4F1EA;text-decoration:none}}
.fc-logo span{{font-family:'Barlow Condensed','Arial Narrow',sans-serif;font-weight:800;font-size:28px;letter-spacing:.02em;text-transform:uppercase;line-height:1}}
.fc-nav{{display:flex;flex-wrap:wrap;gap:4px;flex:1 1 auto}}
.fc-nav a{{color:#F4F1EA;text-decoration:none;padding:12px 14px;font-weight:600;font-size:15px;border-radius:8px;line-height:1}}
.fc-nav a:hover{{background:#2A2A2A;color:#F4F1EA}}
.fc-nav a[aria-current=page]{{background:#F26A1B;color:#121212;font-weight:700}}
.fc-nav a:focus-visible,.fc-logo:focus-visible{{outline:3px solid #F26A1B;outline-offset:2px}}
.fc-ss{{font-size:14px;color:#BDBDBD}} .fc-ss b{{color:#F4F1EA}}
@media (max-width:640px){{.fc-top-in{{padding:10px 16px}}.fc-ss{{display:none}}.fc-nav a{{padding:11px 10px;font-size:14px}}.fc-logo span{{font-size:24px}}}}
</style>
<header class="fc-top"><div class="fc-top-in">
<a class="fc-logo" href="index.html" aria-label="Full Court home"><svg width="34" height="34" viewBox="0 0 34 34" fill="none" stroke="#F26A1B" stroke-width="2.2" aria-hidden="true"><circle cx="17" cy="17" r="15"/><path d="M2 17h30M17 2v30M6.5 6.5c5 4 5 17 0 21M27.5 6.5c-5 4-5 17 0 21"/></svg><span>Full Court</span></a>
<nav class="fc-nav" aria-label="Main">{links}</nav>
<span class="fc-ss" id="fc-ss"></span>
</div></header>
<script src="assets/account.js"></script>
<script>(function(){{var ss=new Date('2027-03-14T18:00:00-05:00'),n=Math.ceil((ss-Date.now())/864e5),e=document.getElementById('fc-ss');
if(e)e.innerHTML=n>1?'Selection Sunday in <b>'+n+' days</b>':n===1?'Selection Sunday is <b>tomorrow</b>':n===0?'<b>Selection Sunday</b> is today':'';}})();</script>"""

CSP = ("<meta http-equiv=\"Content-Security-Policy\" content=\""
       "default-src 'self'; "
       "script-src 'self' 'unsafe-inline'; "
       "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
       "font-src 'self' https://fonts.gstatic.com; "
       "img-src 'self' data: https://*.espncdn.com; "
       "connect-src 'self' https://site.api.espn.com https://crkerbyjcvjgkhgcujgu.supabase.co; "
       "object-src 'none'; base-uri 'self'; form-action 'none'; frame-src 'none'; "
       "upgrade-insecure-requests\">")

FONTS = (CSP + '<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
         '<link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700;800&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">')

# ------------------------------------------------------------------ write
if os.path.isdir(OUT):
    shutil.rmtree(OUT)
os.makedirs(os.path.join(OUT, "assets"))
for f in os.listdir(p("assets")):
    shutil.copy(p("assets", f), os.path.join(OUT, "assets", f))
open(os.path.join(OUT, "data.js"), "w").write("window.FC=" + js(fc_data) + ";\n")
os.makedirs(os.path.join(OUT, "rosters"))
for n, v in rosters.items():
    if v.get("id"):
        open(os.path.join(OUT, "rosters", v["id"] + ".json"), "w").write(js(v))

def page(tpl, out, active):
    html = open(p("templates", tpl)).read()
    html = html.replace("{{HEADER}}", header(active)).replace("{{FONTS}}", FONTS).replace("{{UPDATED}}", updated)
    return html

for tpl, out in (("home.html", "index.html"), ("projections.html", "projections.html"), ("team.html", "team.html"), ("stats.html", "stats.html"), ("groups.html", "groups.html")):
    open(os.path.join(OUT, out), "w").write(page(tpl, out, out))

# Blind Resume keeps its own inlined data
html = page("resume.html", "resume.html", "resume.html")
html = html.replace("{{NET}}", js(net if src == "NET" else {})).replace("{{NETQ}}", js(netq if src == "NET" else {})).replace("{{SRC}}", src)
ap_names = [r["team"] for r in (poll or {}).get("ranks", []) if r.get("ok", True)]
html = html.replace("{{POLL}}", js(ap_names))
html = html.replace("{{RAW}}", raw).replace("{{GAMES}}", "\n".join(lines)).replace("{{SCHEDULE}}", js(sched))
open(os.path.join(OUT, "resume.html"), "w").write(html)

# cache-bust shared files so a returning visitor never mixes a new page with an old script
import hashlib, re as _re
def _bust(m):
    rel = m.group(2)
    try:
        h = hashlib.sha1(open(os.path.join(OUT, rel), "rb").read()).hexdigest()[:8]
    except OSError:
        return m.group(0)
    return f'{m.group(1)}="{rel}?v={h}"'
for _f in os.listdir(OUT):
    if _f.endswith(".html"):
        _p = os.path.join(OUT, _f)
        _h = open(_p).read()
        if 'espn.css' not in _h:
            _h = _h.replace('</head>', '<link rel="stylesheet" href="assets/espn.css"></head>', 1)
        _h2 = _re.sub(r'(src|href)="(assets/[A-Za-z0-9_.-]+|data\.js)"', _bust, _h)
        open(_p, "w").write(_h2)

print("Rank source:", src, len(net), "| teams:", len(teams), "| played:", len(game_rows),
      "| today:", len(sched.get("games", [])), "| future:", len(future.get("games", [])), "| poll:", bool(poll), "| rosters:", len(rosters))

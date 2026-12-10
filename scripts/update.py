#!/usr/bin/env python3
"""Data update for the Full Court site.

1. Ratings: downloads Bart Torvik's team table (best effort; if the download fails, last data is kept).
2. NET: the NCAA NET rankings and quad records.
3. Scores: reads ESPN's public scoreboard for every day since the season opened and saves final scores.
4. Today and tomorrow: every game with status, TV, venue and poll ranks (data/schedule.json).
5. The rest of the season through Selection Sunday, read once a day (data/future.json).
6. The AP Top 25 from ESPN (data/poll.json).
"""
import csv, datetime as dt, json, os, re, sys, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
TEAMS_CSV = os.path.join(DATA, "teams.csv")
GAMES_CSV = os.path.join(DATA, "games.csv")
META_JSON = os.path.join(DATA, "meta.json")
UNMATCHED = os.path.join(DATA, "unmatched.txt")

SEASON_YEAR = 2027                 # the 2026-27 season is "2027" on barttorvik.com
SEASON_START = dt.date(2026, 11, 1)   # opening games were played Nov 1 (Rome)
TORVIK_URL = f"https://barttorvik.com/{SEASON_YEAR}_team_results.csv"
ESPN_URL = ("https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/"
            "scoreboard?dates={d}&groups=50&limit=1000")
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"

# ESPN school name (lowercase) -> Torvik name, for schools whose names differ
ALIAS = {
    "lsu new orleans": "New Orleans",
    "american university": "American",
    "grambling": "Grambling St.",
    "kansas city": "UMKC",
    "long island university": "LIU",
    "mcneese": "McNeese St.",
    "nicholls": "Nicholls St.",
    "omaha": "Nebraska Omaha",
    "queens university": "Queens",
    "se louisiana": "Southeastern Louisiana",
    "san josé state": "San Jose St.",
    "south carolina upstate": "USC Upstate",
    "ualbany": "Albany",
    "uconn": "Connecticut", "miami": "Miami FL", "ole miss": "Mississippi", "uic": "Illinois Chicago",
    "pennsylvania": "Penn", "sam houston": "Sam Houston St.", "seattle u": "Seattle",
    "app state": "Appalachian St.", "loyola maryland": "Loyola MD", "umass": "Massachusetts",
    "pitt": "Pittsburgh", "ut martin": "Tennessee Martin", "texas a&m-corpus christi": "Texas A&M Corpus Chris",
    "texas a&m corpus christi": "Texas A&M Corpus Chris", "california baptist": "Cal Baptist",
    "mississippi state": "Mississippi St.", "iu indianapolis": "IU Indy", "iu indy": "IU Indy",
    "southern miss": "Southern Miss", "louisiana": "Louisiana", "ul monroe": "Louisiana Monroe",
    "uc davis": "UC Davis", "st. thomas": "St. Thomas", "saint thomas": "St. Thomas",
    "william & mary": "William & Mary", "fiu": "FIU", "florida international": "FIU",
    "usc": "USC", "ucf": "UCF", "unlv": "UNLV", "uab": "UAB", "vcu": "VCU", "smu": "SMU", "tcu": "TCU",
    "lsu": "LSU", "byu": "BYU", "unc": "North Carolina", "nc state": "N.C. State",
    # NCAA NET table spellings
    "st. john's (ny)": "St. John's", "miami (fl)": "Miami FL", "miami (oh)": "Miami OH", "miami (ohio)": "Miami OH",
    "southern california": "USC", "pittsburgh": "Pittsburgh", "connecticut": "Connecticut", "la.-monroe": "Louisiana Monroe",
    "louisiana-monroe": "Louisiana Monroe", "loyola (il)": "Loyola Chicago", "loyola chicago": "Loyola Chicago",
    "loyola (md)": "Loyola MD", "mount st. mary's": "Mount St. Mary's", "saint mary's (ca)": "Saint Mary's",
    "st. mary's (ca)": "Saint Mary's", "saint peter's": "Saint Peter's", "st. peter's": "Saint Peter's",
    "san josé st.": "San Jose St.", "fdu": "Fairleigh Dickinson", "cal st. fullerton": "Cal St. Fullerton",
    "texas a&m-cc": "Texas A&M Corpus Chris", "a&m-corpus christi": "Texas A&M Corpus Chris",
    "ut arlington": "UT Arlington", "ut rio grande valley": "UT Rio Grande Valley", "utrgv": "UT Rio Grande Valley",
    "cal poly": "Cal Poly", 
    "seattle u": "Seattle", "umkc": "UMKC", "ualbany": "Albany", "fgcu": "Florida Gulf Coast",
    # more NET spellings
    'south fla.': 'South Florida',
    'western ky.': 'Western Kentucky',
    'niu': 'Northern Illinois',
    'uncw': 'UNC Wilmington',
    'central ark.': 'Central Arkansas',
    'sfa': 'Stephen F. Austin',
    'western mich.': 'Western Michigan',
    'fla. atlantic': 'Florida Atlantic',
    'lamar university': 'Lamar',
    'boston u.': 'Boston University',
    'csun': 'Cal St. Northridge',
    'n.c. a&t': 'North Carolina A&T',
    'southern ill.': 'Southern Illinois',
    'st. thomas (mn)': 'St. Thomas',
    'csu bakersfield': 'Cal St. Bakersfield',
    'etsu': 'East Tennessee St.',
    'col. of charleston': 'Charleston',
    'central mich.': 'Central Michigan',
    'northern ariz.': 'Northern Arizona',
    'western caro.': 'Western Carolina',
    'queens (nc)': 'Queens',
    'north ala.': 'North Alabama',
    'lmu (ca)': 'Loyola Marymount',
    'middle tenn.': 'Middle Tennessee',
    'eastern mich.': 'Eastern Michigan',
    'charleston so.': 'Charleston Southern',
    'ga. southern': 'Georgia Southern',
    'eastern ky.': 'Eastern Kentucky',
    'eastern wash.': 'Eastern Washington',
    'southeastern la.': 'Southeastern Louisiana',
    'uni': 'Northern Iowa',
    'siue': 'SIU Edwardsville',
    'northern ky.': 'Northern Kentucky',
    'prairie view': 'Prairie View A&M',
    'central conn. st.': 'Central Connecticut',
    'northern colo.': 'Northern Colorado',
    'southern ind.': 'Southern Indiana',
    'southeast mo. st.': 'Southeast Missouri St.',
    'army west point': 'Army',
    'mississippi val.': 'Mississippi Valley St.',
    'west ga.': 'West Georgia',
    'n.c. central': 'North Carolina Central',
    'uiw': 'Incarnate Word',
    'southern u.': 'Southern',
    'ulm': 'Louisiana Monroe',
    'western ill.': 'Western Illinois',
    'eastern ill.': 'Eastern Illinois',
    'umes': 'Maryland Eastern Shore',
    'alcorn': 'Alcorn St.',
    'ark.-pine bluff': 'Arkansas Pine Bluff',
}
NET_URLS = [
    "https://ncaa-api.henrygd.me/rankings/basketball-men/d1/ncaa-mens-basketball-net-rankings",
    "https://www.ncaa.com/rankings/basketball-men/d1/ncaa-mens-basketball-net-rankings",
]
NET_CSV = os.path.join(DATA, "net.csv")

def log(*a):
    print(*a, flush=True)

def http_get(url, timeout=45):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")

def norm(n):
    n = n.lower().replace("&", "and")
    n = re.sub(r"\bstate\b", "st", n)
    n = re.sub(r"\bsaint\b", "st", n)
    return re.sub(r"[^a-z0-9]", "", n)

# ---------------------------------------------------------------- Torvik ratings
def read_teams():
    if not os.path.exists(TEAMS_CSV):
        return []
    with open(TEAMS_CSV, newline="") as f:
        return [r for r in csv.reader(f) if len(r) >= 8]

def fetch_torvik(old_rows):
    """Return rows [name, conf, record, adjoe, adjde, barthag, tempo, wab] or None."""
    try:
        text = http_get(TORVIK_URL)
    except Exception as e:
        log("Torvik download failed:", e)
        return None
    if "<html" in text[:500].lower():
        log("Torvik returned a web page instead of data (likely a bot check). Keeping existing ratings.")
        return None
    rows = list(csv.reader(text.splitlines()))
    if not rows:
        return None
    header = [h.strip().lower() for h in rows[0]]
    has_header = not header[0].isdigit()
    if has_header:
        idx = {h: i for i, h in enumerate(header)}
        body = rows[1:]
    else:  # no header row: assume the documented column order
        idx = {"rank": 0, "team": 1, "conf": 2, "record": 3, "adjoe": 4, "adjde": 6, "barthag": 8}
        body = rows
    def col(*names):
        for n in names:
            if n in idx:
                return idx[n]
        return None
    c_team, c_conf, c_rec = col("team"), col("conf"), col("record", "rec")
    c_oe, c_de, c_bar = col("adjoe", "adj oe", "adj_oe"), col("adjde", "adj de", "adj_de"), col("barthag")
    c_wab, c_t = col("wab"), col("adjt", "adj t.", "adj_t", "adj tempo", "adjtempo")
    c_rank = col("rank")
    if None in (c_team, c_conf, c_rec, c_oe, c_de, c_bar):
        log("Torvik file has unexpected columns:", header[:12])
        return None
    old = {r[0]: r for r in old_rows}
    out = []
    for r in body:
        try:
            name = r[c_team].strip().replace(",", "")
            rank = float(r[c_rank]) if c_rank is not None else len(out) + 1
            oe, de, bar = float(r[c_oe]), float(r[c_de]), float(r[c_bar])
            wab = float(r[c_wab]) if c_wab is not None and r[c_wab] != "" else float(old.get(name, [0] * 8)[7] or 0)
            tempo = float(r[c_t]) if c_t is not None and r[c_t] != "" else float(old.get(name, [0, 0, 0, 0, 0, 0, 70.0])[6] or 70.0)
            rec = r[c_rec].strip()
            if not re.fullmatch(r"\d+-\d+", rec):
                continue
            out.append((rank, [name, r[c_conf].strip(), rec, f"{oe:g}", f"{de:g}", f"{bar:.4f}".lstrip("0"), f"{tempo:g}", f"{wab:g}"]))
        except (ValueError, IndexError):
            continue
    if len(out) < 100:
        log("Torvik file had only", len(out), "usable rows. Keeping existing ratings.")
        return None
    out.sort(key=lambda x: x[0])
    return [r for _, r in out]

# ---------------------------------------------------------------- NCAA NET rankings
def _net_from_json(payload):
    """[(rank, school)] from the JSON the NCAA API proxy returns, or []."""
    rows = payload.get("data") if isinstance(payload, dict) else payload
    out = []
    for d in rows or []:
        if not isinstance(d, dict):
            continue
        low = {str(k).strip().lower(): v for k, v in d.items()}
        rk = low.get("rank") or low.get("rk") or low.get("net")
        sc = low.get("school") or low.get("team") or low.get("name")
        quads = []
        for q in "1234":
            v = next((str(low[k]).strip() for k in (f"quad {q}", f"quad{q}", f"q{q}", f"quad_{q}") if k in low), "")
            quads.append(v if re.fullmatch(r"\d+-\d+", v) else "")
        try:
            out.append((int(str(rk).strip()), str(sc).strip(), quads))
        except (TypeError, ValueError):
            continue
    return out

def _net_from_html(text):
    """[(rank, school)] from the rankings table on ncaa.com, or []."""
    out, qcol = [], {}
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", text, flags=re.S | re.I):
        cells = [re.sub(r"<[^>]+>", "", c).replace("&amp;", "&").replace("&#039;", "'").replace("&#39;", "'").strip()
                 for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, flags=re.S | re.I)]
        low = [c.lower() for c in cells]
        if "quad 1" in low:
            qcol = {q: low.index(f"quad {q}") for q in "1234" if f"quad {q}" in low}
        if len(cells) >= 2 and cells[0].isdigit() and cells[1]:
            quads = []
            for q in "1234":
                v = cells[qcol[q]] if q in qcol and qcol[q] < len(cells) else ""
                quads.append(v if re.fullmatch(r"\d+-\d+", v) else "")
            out.append((int(cells[0]), cells[1], quads))
    return out

def fetch_net(mapper):
    """Return {team name: NET rank} for teams matched to the ratings list, or None."""
    for url in NET_URLS:
        rows, page, pages = [], 1, 1
        try:
            while page <= pages and page <= 12:
                text = http_get(url if page == 1 else f"{url}/{page}")
                if text.lstrip().startswith(("{", "[")):
                    payload = json.loads(text)
                    got = _net_from_json(payload)
                    if isinstance(payload, dict):
                        pages = int(payload.get("pages") or 1)
                else:
                    got = _net_from_html(text)
                if not got:
                    break
                rows += got
                page += 1
        except Exception as e:
            log("NET fetch failed from", url, ":", e)
            continue
        ranks, qd = {}, {}
        for rk, school, quads in rows:
            if 1 <= rk <= 400 and school:
                ranks.setdefault(rk, school)
                qd.setdefault(rk, quads)
        if len(ranks) < 300:
            log("NET table from", url, "had only", len(ranks), "rows")
            continue
        out = {}
        for rk, school in sorted(ranks.items()):
            name, ok = mapper(school)
            if ok:
                out[name] = (rk, qd.get(rk, [""] * 4))
            else:
                mapper.unmatched.discard(school)
                mapper.net_unmatched.append(f"{rk} {school}")
        log("NET ranks loaded:", len(out), "teams matched from", url, "(", len(mapper.net_unmatched), "unmatched )")
        return out
    return None

# ---------------------------------------------------------------- ESPN scores
class Mapper:
    def __init__(self, names):
        self.by_norm = {norm(n): n for n in names}
        self.unmatched = set()
        self.net_unmatched = []
    def __call__(self, school):
        a = ALIAS.get(school.lower())
        if a and norm(a) in self.by_norm:
            return self.by_norm[norm(a)], True
        k = norm(school)
        if k in self.by_norm:
            return self.by_norm[k], True
        self.unmatched.add(school)
        return school, False

def parse_day(payload, mapper):
    games = []
    for ev in payload.get("events", []):
        comp = (ev.get("competitions") or [{}])[0]
        status = (comp.get("status") or ev.get("status") or {}).get("type", {})
        if not status.get("completed"):
            continue
        cs = comp.get("competitors") or []
        if len(cs) != 2:
            continue
        cs = sorted(cs, key=lambda c: 0 if c.get("homeAway") == "home" else 1)
        try:
            sc = [int(float(c.get("score"))) for c in cs]
        except (TypeError, ValueError):
            continue
        names = []
        for c in cs:
            t = c.get("team", {})
            names.append(mapper(t.get("location") or t.get("displayName") or ""))
        if not any(ok for _, ok in names):
            continue   # neither team is in the ratings list
        games.append([names[0][0], names[1][0], str(sc[0]), str(sc[1]), str(ev.get("id"))])
    return games


SCHEDULE_JSON = os.path.join(DATA, "schedule.json")

def parse_schedule(payload, mapper, day):
    """Every game on one day's scoreboard (any status) that involves a team in the ratings list."""
    out = []
    for ev in payload.get("events", []):
        comp = (ev.get("competitions") or [{}])[0]
        cs = comp.get("competitors") or []
        if len(cs) != 2:
            continue
        cs = sorted(cs, key=lambda c: 0 if c.get("homeAway") == "home" else 1)
        names = []
        for c in cs:
            t = c.get("team", {})
            names.append(mapper(t.get("location") or t.get("displayName") or ""))
        if not any(ok for _, ok in names):
            continue
        st = (comp.get("status") or ev.get("status") or {}).get("type", {})
        state = st.get("state") or ("post" if st.get("completed") else "pre")
        scores = []
        for c in cs:
            try:
                scores.append(int(float(c.get("score"))))
            except (TypeError, ValueError):
                scores.append(None)
        g = {"date": day, "start": ev.get("date") or comp.get("date") or "", "home": names[0][0], "away": names[1][0],
             "neutral": bool(comp.get("neutralSite")), "state": state, "hs": scores[0], "as": scores[1],
             "detail": st.get("shortDetail") or "", "id": str(ev.get("id"))}
        g.update(_extras(comp, cs))
        out.append(g)
    return out

def _extras(comp, cs):
    """TV network, venue, poll rank, record and logo for one game. Every field is optional."""
    x = {}
    try:
        tv = []
        for b in comp.get("broadcasts") or []:
            tv += [n for n in (b.get("names") or []) if n and n not in tv]
        if not tv:
            for b in comp.get("geoBroadcasts") or []:
                n = ((b.get("media") or {}).get("shortName") or "").strip()
                if n and n not in tv:
                    tv.append(n)
        if tv:
            x["tv"] = " / ".join(tv[:2])
        v = comp.get("venue") or {}
        if v.get("fullName"):
            x["venue"] = v["fullName"]
        a = v.get("address") or {}
        if a.get("city"):
            x["city"] = a["city"] + (", " + a["state"] if a.get("state") else "")
    except Exception:
        pass
    for side, c in zip(("h", "a"), cs):
        try:
            r = int((c.get("curatedRank") or {}).get("current") or 99)
            if 1 <= r <= 25:
                x[side + "r"] = r
        except (TypeError, ValueError):
            pass
        try:
            recs = c.get("records") or []
            tot = next((r for r in recs if (r.get("type") or r.get("name") or "").lower() in ("total", "overall")), recs[0] if recs else None)
            if tot and tot.get("summary"):
                x[side + "rec"] = tot["summary"]
        except Exception:
            pass
        t = c.get("team") or {}
        if t.get("logo"):
            x[side + "logo"] = t["logo"]
        if t.get("abbreviation"):
            x[side + "ab"] = t["abbreviation"]
    return x

# ---------------------------------------------------------------- rosters and stats (once a day)
ROSTERS_JSON = os.path.join(DATA, "rosters.json")
SITE = "https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball"
BYATHLETE = ("https://site.web.api.espn.com/apis/common/v3/sports/basketball/mens-college-basketball/"
             "statistics/byathlete?season={season}&limit=1000&page={page}")
# the player and team numbers the site keeps, from ESPN's stat names
PLAYER_STATS = ["gamesPlayed", "avgMinutes", "avgPoints", "avgRebounds", "avgAssists", "fieldGoalPct",
                "threePointFieldGoalPct", "freeThrowPct", "avgSteals", "avgBlocks", "avgTurnovers",
                "avgThreePointFieldGoalsAttempted", "PER"]
TEAM_STATS = ["avgPoints", "fieldGoalPct", "threePointFieldGoalPct", "freeThrowPct", "avgRebounds",
              "avgOffensiveRebounds", "avgAssists", "avgTurnovers", "avgSteals", "avgBlocks",
              "avgThreePointFieldGoalsAttempted", "avgFieldGoalsAttempted", "assistTurnoverRatio"]

def _num(v):
    try:
        f = float(v)
        return round(f, 3) if f == f else None
    except (TypeError, ValueError):
        return None

def fetch_espn_teams(mapper):
    """{our team name: {id, logo, color, abbr}} for every ESPN Division I team we can match."""
    payload = json.loads(http_get(SITE + "/teams?limit=500&groups=50"))
    out = {}
    for lg in ((payload.get("sports") or [{}])[0].get("leagues") or []):
        for w in lg.get("teams") or []:
            t = w.get("team") or {}
            name, ok = mapper(t.get("location") or t.get("displayName") or "")
            if not ok:
                continue
            logo = next((l.get("href") for l in t.get("logos") or [] if l.get("href")), "")
            out[name] = {"id": str(t.get("id")), "logo": logo, "color": t.get("color") or "", "abbr": t.get("abbreviation") or ""}
    return out

def _roster_one(name, tid):
    """Roster and team stats for one team (two requests)."""
    r = json.loads(http_get(f"{SITE}/teams/{tid}/roster"))
    players = {}
    for a in r.get("athletes") or []:
        exp = (a.get("experience") or {})
        pos = (a.get("position") or {})
        players[str(a.get("id"))] = {"n": a.get("displayName") or a.get("fullName") or "", "j": a.get("jersey") or "",
                                     "p": pos.get("abbreviation") or "", "c": exp.get("abbreviation") or exp.get("displayValue") or "",
                                     "h": a.get("displayHeight") or "", "w": (a.get("displayWeight") or "").replace(" lbs", ""),
                                     "from": ((a.get("birthPlace") or {}).get("displayText") or "")}
    coach = ""
    for c in r.get("coach") or []:
        coach = " ".join(x for x in (c.get("firstName"), c.get("lastName")) if x)
        break
    team = {}
    try:
        s = json.loads(http_get(f"{SITE}/teams/{tid}/statistics"))
        cats = (((s.get("results") or {}).get("stats") or {}).get("categories")) or []
        for c in cats:
            for st in c.get("stats") or []:
                if st.get("name") in TEAM_STATS and st.get("name") not in team:
                    team[st["name"]] = _num(st.get("value"))
    except Exception as e:
        log("Team stats failed for", name, ":", e)
    return name, {"coach": coach, "players": players, "team": team}

def fetch_player_stats(season):
    """{ESPN athlete id: {stat: value}} for every player with stats this season (about 8 requests)."""
    out, page, pages = {}, 1, 1
    while page <= pages and page <= 20:
        d = json.loads(http_get(BYATHLETE.format(season=season, page=page)))
        pages = int((d.get("pagination") or {}).get("pages") or 1)
        names = {c.get("name"): c.get("names") or [] for c in d.get("categories") or []}
        for row in d.get("athletes") or []:
            a = row.get("athlete") or {}
            vals = {}
            for c in row.get("categories") or []:
                keys = names.get(c.get("name")) or c.get("names") or []
                arr = next((c[k] for k in ("totals", "values", "stats") if isinstance(c.get(k), list) and len(c[k]) == len(keys)), None)
                if arr is None:
                    continue
                for k, v in zip(keys, arr):
                    if k in PLAYER_STATS and k not in vals:
                        vals[k] = _num(v)
            if vals:
                vals["_team"] = str(a.get("teamId") or "")
                vals["_n"] = a.get("displayName") or ""
                vals["_p"] = ((a.get("position") or {}).get("abbreviation")) or ""
                out[str(a.get("id"))] = vals
        page += 1
    return out

def fetch_rosters(mapper):
    """Everything the team pages show about players, keyed by our team name, or None."""
    from concurrent.futures import ThreadPoolExecutor
    try:
        teams = fetch_espn_teams(mapper)
    except Exception as e:
        log("ESPN team list failed:", e)
        return None
    if len(teams) < 300:
        log("ESPN team list matched only", len(teams), "teams")
        return None
    rosters, errors = {}, 0
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(_roster_one, n, v["id"]) for n, v in teams.items()]
        for f in futs:
            try:
                n, r = f.result()
                rosters[n] = r
            except Exception as e:
                errors += 1
    try:
        stats = fetch_player_stats(SEASON_YEAR)
    except Exception as e:
        log("Player stats failed:", e)
        stats = {}
    by_team = {}
    for pid, s in stats.items():
        by_team.setdefault(s["_team"], {})[pid] = s
    out = {}
    for name, info in teams.items():
        r = rosters.get(name) or {"coach": "", "players": {}, "team": {}}
        st = by_team.get(info["id"], {})
        rows = []
        for pid, p in r["players"].items():
            s = st.get(pid, {})
            rows.append([p["n"], p["j"], p["p"], p["c"], p["h"], p["w"]] + [s.get(k) for k in PLAYER_STATS] + [pid])
        for pid, s in st.items():   # played this season but missing from the roster page
            if pid not in r["players"]:
                rows.append([s.get("_n", ""), "", s.get("_p", ""), "", "", ""] + [s.get(k) for k in PLAYER_STATS] + [pid])
        rows.sort(key=lambda x: -(x[8] or -1))
        out[name] = {"id": info["id"], "logo": info["logo"], "color": info["color"], "abbr": info["abbr"],
                     "coach": r["coach"], "team": r["team"], "cols": ["name", "jersey", "pos", "class", "ht", "wt"] + PLAYER_STATS + ["espnId"],
                     "players": rows}
    log("Rosters saved:", len(out), "teams,", sum(len(v["players"]) for v in out.values()), "players,",
        len(stats), "player stat lines (", errors, "roster errors )")
    return out

# ---------------------------------------------------------------- rest-of-season schedule and AP poll
FUTURE_JSON = os.path.join(DATA, "future.json")
POLL_JSON = os.path.join(DATA, "poll.json")
SELECTION_SUNDAY = dt.date(2027, 3, 14)
RANKINGS_URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/rankings"

def fetch_future(mapper, today):
    """Every game between two ratings-list teams from tomorrow through Selection Sunday, or None."""
    games, errors, d = [], 0, today + dt.timedelta(days=1)
    while d <= SELECTION_SUNDAY:
        try:
            payload = json.loads(http_get(ESPN_URL.format(d=d.strftime("%Y%m%d"))))
            for ev in payload.get("events", []):
                comp = (ev.get("competitions") or [{}])[0]
                cs = comp.get("competitors") or []
                if len(cs) != 2:
                    continue
                st = (comp.get("status") or ev.get("status") or {}).get("type", {})
                if st.get("completed") or (st.get("name") or "").upper() in ("STATUS_CANCELED", "STATUS_POSTPONED"):
                    continue
                cs = sorted(cs, key=lambda c: 0 if c.get("homeAway") == "home" else 1)
                names = [mapper((c.get("team") or {}).get("location") or (c.get("team") or {}).get("displayName") or "") for c in cs]
                if not all(ok for _, ok in names):
                    continue   # pick'em games are D-I against D-I only
                games.append([d.isoformat(), names[0][0], names[1][0], 1 if comp.get("neutralSite") else 0, str(ev.get("id")),
                              ev.get("date") or "", _extras(comp, cs).get("tv", "")])
        except Exception as e:
            errors += 1
            log("Future schedule fetch failed for", d, ":", e)
            if errors > 8:
                return None
        d += dt.timedelta(days=1)
    return games

def fetch_poll(mapper):
    """The latest AP Top 25 from ESPN, as {name, week, ranks:[{rank, team, rec, prev}]}, or None."""
    try:
        payload = json.loads(http_get(RANKINGS_URL))
    except Exception as e:
        log("Poll fetch failed:", e)
        return None
    polls = payload.get("rankings") or []
    poll = next((p for p in polls if "ap" in ((p.get("shortName") or "") + " " + (p.get("name") or "")).lower().split()), polls[0] if polls else None)
    if not poll:
        return None
    out = []
    for r in poll.get("ranks") or []:
        t = r.get("team") or {}
        name, ok = mapper(t.get("location") or t.get("nickname") or t.get("name") or "")
        try:
            rank = int(r.get("current"))
        except (TypeError, ValueError):
            continue
        out.append({"rank": rank, "team": name, "ok": ok, "rec": r.get("recordSummary") or "",
                    "prev": r.get("previous") or 0, "logo": t.get("logo") or ""})
    if len(out) < 20:
        return None
    occ = poll.get("occurrence") or {}
    return {"name": poll.get("shortName") or poll.get("name") or "AP Poll", "week": occ.get("displayValue") or "",
            "ranks": sorted(out, key=lambda x: x["rank"])[:25]}

def fetch_schedule(mapper, today):
    games = []
    for k in (0, 1):
        day = today + dt.timedelta(days=k)
        try:
            games += parse_schedule(json.loads(http_get(ESPN_URL.format(d=day.strftime("%Y%m%d")))), mapper, day.isoformat())
        except Exception as e:
            log("Schedule fetch failed for", day, ":", e)
            return None
    return games

def read_games():
    if not os.path.exists(GAMES_CSV):
        return []
    with open(GAMES_CSV, newline="") as f:
        r = list(csv.reader(f))
    return [x for x in r[1:] if len(x) >= 6]

def main():
    os.makedirs(DATA, exist_ok=True)
    meta = json.load(open(META_JSON)) if os.path.exists(META_JSON) else {}
    teams = read_teams()
    fresh = fetch_torvik(teams)
    torvik_ok = fresh is not None
    if fresh:
        teams = fresh
        with open(TEAMS_CSV, "w", newline="") as f:
            csv.writer(f, lineterminator="\n").writerows(teams)
        log("Ratings updated:", len(teams), "teams")
    mapper = Mapper([r[0] for r in teams])
    net = fetch_net(mapper)
    net_ok = net is not None
    if net:
        with open(NET_CSV, "w", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["rank", "team", "q1", "q2", "q3", "q4"])
            w.writerows(sorted((rk, n, *q) for n, (rk, q) in net.items()))

    games = {g[5]: g for g in read_games() if g[5]}
    undated = [g for g in read_games() if not g[5]]
    fetched = set(meta.get("fetched", []))
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=-5))).date()   # US Eastern, close enough
    d, got_any, errors = SEASON_START, False, 0
    while d <= today:
        key = d.strftime("%Y%m%d")
        if key not in fetched or d >= today - dt.timedelta(days=2):
            try:
                day = parse_day(json.loads(http_get(ESPN_URL.format(d=key))), mapper)
                for g in day:
                    games[g[4]] = [d.isoformat()] + g
                got_any = got_any or bool(day)
                if d < today - dt.timedelta(days=2):
                    fetched.add(key)
            except Exception as e:
                errors += 1
                log("ESPN fetch failed for", key, ":", e)
        d += dt.timedelta(days=1)
    # a hand-added game (id starting with "manual") is dropped once ESPN supplies the same matchup
    real = {(g[0], frozenset((g[1], g[2]))) for g in games.values() if not g[5].startswith("manual")}
    games = {k: g for k, g in games.items() if not (g[5].startswith("manual") and (g[0], frozenset((g[1], g[2]))) in real)}
    sched = fetch_schedule(mapper, today)
    if sched is not None:
        with open(SCHEDULE_JSON, "w") as f:
            json.dump({"generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), "games": sched}, f)
        log("Schedule saved:", len(sched), "games on", today.isoformat(), "and the next day")
    poll = fetch_poll(mapper)
    if poll:
        json.dump(poll, open(POLL_JSON, "w"))
        log("AP poll saved:", poll["name"], poll["week"])
    # the rest of the season changes slowly, so it is read once a day
    if meta.get("future_day") != today.isoformat() or not os.path.exists(FUTURE_JSON):
        fut = fetch_future(mapper, today)
        if fut is not None:
            json.dump({"generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), "games": fut},
                      open(FUTURE_JSON, "w"), separators=(",", ":"))
            meta["future_day"] = today.isoformat()
            log("Future schedule saved:", len(fut), "games through", SELECTION_SUNDAY.isoformat())
    # rosters and player stats, also once a day
    if meta.get("rosters_day") != today.isoformat() or not os.path.exists(ROSTERS_JSON) or os.environ.get("FORCE_ROSTERS"):
        ro = fetch_rosters(mapper)
        if ro:
            json.dump(ro, open(ROSTERS_JSON, "w"), separators=(",", ":"))
            meta["rosters_day"] = today.isoformat()
    rows = sorted(games.values(), key=lambda g: (g[0], g[5]))
    if not got_any:
        rows = undated + rows      # keep the starter data until real results arrive
    with open(GAMES_CSV, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["date", "team", "opp", "ts", "os", "id"])
        w.writerows(rows)
    with open(UNMATCHED, "w") as f:
        f.write("\n".join(sorted(mapper.unmatched)) + "\n")
        if mapper.net_unmatched:
            f.write("NET names with no match:\n" + "\n".join(mapper.net_unmatched) + "\n")
    meta.update({"updated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
                 "torvik_ok": torvik_ok, "net_ok": net_ok, "games": len(rows), "espn_errors": errors, "fetched": sorted(fetched)})
    json.dump(meta, open(META_JSON, "w"), indent=1)
    log(f"Games saved: {len(rows)} (ESPN errors: {errors}, unmatched school names: {len(mapper.unmatched)})")

if __name__ == "__main__":
    main()

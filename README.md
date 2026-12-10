# Full Court

College basketball in one place, built on real data.

- **Home** (`index.html`): today's scores ticker, the Game of the Night with Full Court's win odds, every game today, and the AP Top 25 (NET Top 25 if the poll can't load). When ESPN can be reached from the browser, scores refresh every minute.
- **Projections** (`projections.html`): pick any game left on the schedule. Your picks change each team's resume, and the 76-team field (2027 format) is rebuilt on the spot. Picks are saved in the visitor's browser, and real results replace them once games are played.
- **Teams** (`team.html`): every team by conference, searchable. `team.html?t=Kentucky` opens one team: its resume, team stats, roster with player stats, projected seed, the seed it would get with a win or a loss in each game left, results so far, and conference standings.
- **Blind Resume** (`resume.html`): rank anonymous top-50 resumes three at a time to build your own Top 40.

The site rebuilds itself four times a day:

- `scripts/update.py` downloads Bart Torvik's ratings, the NCAA NET, every final score, today's and tomorrow's games, the AP poll, and (once a day) the schedule through Selection Sunday.
- `scripts/build.py` turns `templates/`, `assets/` and the files in `data/` into the site in `_site/`.
- `.github/workflows/update.yml` runs both and publishes the result with GitHub Pages.

## Files

| File | What it is |
| --- | --- |
| `templates/home.html`, `templates/projections.html`, `templates/team.html`, `templates/resume.html` | The four pages. Edit these to change how a page looks or works. |
| `assets/fc.css` | Shared Full Court styles for Home and Projections. |
| `assets/fc.js` | Shared code: game odds and the projection model. |
| `data/teams.csv` | Ratings: name, conference, record, adjusted offense, adjusted defense, Barthag, tempo, WAB. |
| `data/games.csv` | Final scores: date, team, opponent, scores, game id. |
| `data/net.csv` | NCAA NET rank and quad records. |
| `data/schedule.json` | Today's and tomorrow's games with status, TV, venue and poll ranks. |
| `data/future.json` | Every Division I game from tomorrow through Selection Sunday. |
| `data/poll.json` | The latest AP Top 25. |
| `data/rosters.json` | Every team's ESPN id, logo, coach, team stats and roster with per-player season stats (read once a day). The build splits it into `rosters/<id>.json`, one file per team. |
| `data/unmatched.txt` | School names that could not be matched to a Torvik name. Add them to `ALIAS` in `scripts/update.py`. |
| `data/meta.json` | When the last update ran and whether each download worked. |

## The projection

- **Win odds:** expected margin from Torvik's adjusted efficiency and tempo, plus 3.2 points for the home team, on an 11-point normal curve.
- **Resume:** Torvik's Wins Above Bubble for games played, plus each remaining game's result (your pick, or the win odds) minus a bubble-level team's chance in the same game.
- **Seed list:** 65% projected WAB and 35% efficiency margin.
- **Field:** each conference's projected regular-season leader gets the automatic bid, and the best remaining teams fill the 76. The 12 lowest at-large teams and the 12 lowest automatic qualifiers play in the Opening Round.

## If something goes wrong

- If a download is blocked or changes format, the site keeps the last data it had and the run still succeeds. Check `data/meta.json`.
- To run an update by hand, open the Actions tab, choose "Update data and publish", and click Run workflow.

Ratings: barttorvik.com. Scores, schedule and poll: ESPN. NET: NCAA. Check each site's terms before using this publicly at scale.

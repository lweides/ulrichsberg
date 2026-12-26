# Volleyball Tournament Tool: Specification

Read this first and propose a plan before writing code.

## 1. Goal

A small tool to organize a one-day volleyball tournament:

- Schedule and results are stored in a public GitHub repository.
- The current state is published with GitHub Pages.
- The same pages can be built locally as an offline backup.
- Results are entered with a guided terminal script on one on-site laptop (Windows or Mac).

Website and script texts are in **German**. Code and file names are in English.

## 2. Tournament

- 18 teams: 9 men's and 9 women's. Both competitions use the same format and logic.
- 3 courts. Men on court 1, women on court 3. Court 2 starts with the men, is converted for the women during the group phase and back for the men during the final round (25 and 45 minutes available, at most 10 needed; the rest makes up for a delay).
- Two groups per competition: A (4 teams) and B (5 teams).
- Group winners go straight to the semifinals.
- 2nd and 3rd go to the quarterfinals: QF1 = A2 vs B3, QF2 = B2 vs A3.
- Semifinals: SF1 = A1 vs winner QF2, SF2 = B1 vs winner QF1.
- Final between the SF winners, 3rd place match between the SF losers, 5th place match between the QF losers.
- Lower group (places 7-9): A4, B4, B5, round robin. **No results carry over**, so B4 vs B5 is played again.
- The page shows the final ranking 1-9 per competition.

### Sets

| Phase | Best of | Points per set |
|---|---|---|
| group | 1 | 20 |
| lower | 3 | 15 |
| knockout | 3 | 15 |

- Best of and points must be configurable per phase.
- A set is won by at least 2 points, with no upper cap.
- Valid set: winner >= target, lead >= 2, and if winner > target, lead is exactly 2.
- In best of 3, the match ends once a team has won 2 sets. The third set uses the same target.
- Forfeit: loss with the maximum score (e.g. 0:20, or 0:15 0:15), marked on the page. The script needs an override for forfeits and shortened matches. A team dropping out entirely is handled by editing the data files.

### Tie-breakers

1. Wins
2. Ball point difference
3. Direct duel
4. Drawing lots (manual override)

No configuration needed, but keep the order in one small function that is easy to change. With three or more teams still tied, the direct duel uses only the matches among them.

## 3. Schedule

26 matches per competition in 18 slots. Court 2 changes twice:

| Slot | Men court 1 | Court 2 | Women court 3 |
|---|---|---|---|
| 1-5 | Group phase | Men: group phase | Group phase |
| 6 | Group phase | Conversion for the women | Group phase |
| 7-11 | Group phase | Women: group phase | Group phase |
| 12 | QF2 | Women: QF2 | QF1 |
| 13 | Lower group | Women: SF1 | Lower group |
| 14 | QF1 | Women: SF2 | 5th place |
| 15 | SF1 | Conversion for the men | Lower group |
| 16 | SF2 | Men: lower group | 3rd place |
| 17 | 3rd place | Men: 5th place | Lower group |
| 18 | Final | Men: lower group | Final |

Other plans (3 courts with separate referees, 4 courts with 8 or 9 group rounds) are kept in `varianten/`.

- Both group phases end at the same time, and so do both final rounds. There is a 15 minute break in between.
- No team may be needed on another court (playing or refereeing) in the very next slot, so that a delay on one court does not spread to the others.
- A court may be used by both competitions. The pages and the input script then show who plays there first, and the build warns if there is less time between them than the conversion needs.
- Avoid back-to-back matches in the group phase where possible.
- Stable match IDs (e.g. M01-M26, W01-W26) and team IDs (A1, B3). Schedule and results refer only to these. Unknown teams are placeholders ("2nd Group A", "Winner QF1") resolved by the build.
- Matches can be moved between courts or reordered by editing the data files. IDs stay the same. No CLI support is needed for reordering. The build warns if a team plays or referees twice at the same time.
- **Referees:** every match has a referee team that is not playing in that slot. Men may referee women and the other way round. It is shown as a placeholder until known. Can be overridden in the schedule file. No team referees directly before its own match or twice in a row. In the final round every team referees once or twice, and never after a long wait following its last match.
- **Times:** a start time and a planned match length per phase. Show times as approximate.
- **Breaks:** can be scheduled with a name and duration (e.g. after the group phase). Later matches move accordingly. A break with a `court` (the conversion) is only shown and needs a free slot on that court.
- **Early start (default):** when a match ends early, the next one on that court may start right away. The times do not follow on their own: being early is entered like a delay, as a negative number.
- **Delays:** a small data file with minutes per court, positive for late and negative for early, set in the input script or by hand. It applies to all unplayed matches on that court, but the spare time of a conversion is taken off for the matches after it. After the last match before the conversion, the input script stores what is left. The pages show on every match to come how much later or earlier it starts, but not on the one being played.

```json
{ "court1": 0, "court2": 15, "court3": 0, "court4": 5 }
```

## 4. Architecture

Suggested layout:

```
data/        teams, schedule, settings, delays (edited by hand)
results/     raw results keyed by match ID, with the teams and rules they were played under
build.py     data + results -> dist/
input.py     guided result entry
assets/      compiled Tailwind CSS, QR code image for printing
.github/workflows/pages.yml
```

- Python, standard library only.
- One `build.py` is used both by the GitHub Action (on push) and locally (after every save).
- Standings and pairings are always computed from raw results, never stored.
- `dist/` is not committed. The Pages source is "GitHub Actions".
- Styling: Tailwind standalone CLI (no Node). Commit the compiled CSS and embed it in the HTML. No CDN. Write class names out in full.
- Pages must work when opened from disk: embed the data at build time, do not `fetch()` local files.
- Files are only changed on the laptop (no editing on GitHub or elsewhere).
- No personal data in the repository, only team names. Start with placeholder names.

## 5. Input script

One script for both competitions. It lists the next unplayed match on each court (schedule order, not clock time):

```
Now playing:
  1) Court 1  M07  Men A     Team 1 vs Team 3
  2) Court 2  M08  Men B     Team 6 vs Team 8
  ...
[1-4] enter result   [o] other match   [v] court late or early
[p] publish changes  [q] quit
```

(Shown in English here; the real output is German.)

- Validate scores, explain errors and ask again.
- Ask best-of-3 matches set by set and stop when decided.
- Confirm before saving, then save, build locally, commit and push.
- Offline is not an error: save locally and retry the push later.
- On start and via "publish changes": rebuild, commit and push hand-edited data files.
- Show when a court is waiting for teams that are not known yet.
- After each result, compare the clock with the plan of that court, late or early. If the value entered is off by 10 minutes or more, suggest a new one. Nothing is changed automatically.
- Set how late or early a court is. A court used by both competitions is changed for both.
- If a correction changes pairings of matches already played, warn clearly.
- Provide double-click starters (`.bat` for Windows, `.command` for Mac).

## 6. Pages

All pages are built from the same data and show "last updated". Detailed layout will be worked out later, so start plain.

### `monitor.html` (one on-site desktop monitor)

- Three views: group phase, final round, final ranking. One column per court, court 2 with men and women in order of time and the conversions in between. Without a choice, the page shows the group phase until both competitions are through it, then the final round until both are finished.
- Buttons at the top select a view. It stays through reloads until the phase it shows becomes the current one or the button is clicked again.
- Large (only in the current phase): current match on every court, with referee and approximate time.
- Below it, every match of the phase on that court with time, score and referee (current match highlighted). The colour shows the competition (men blue, women pink). In the final round, knockout and lower matches are in the same list.
- Only four font sizes; the smallest is for the referees in the match list.
- Smaller: standings of the groups; in the final round the knockout bracket and the lower group. The final ranking view shows the ranking, the bracket and the lower group.
- A match is "Als Nächstes" instead of "Aktuell" before the first match of a phase should start, and "Nach dem Umbau" while its court is being converted.
- No page header and no QR code (the code is printed); only a small "last updated" time.
- Long team names can have an optional short name in `teams.json` (`{"name": ..., "short": ...}`), used where space is tight (match list, bracket, printed schedule).
- Runs from the local file, full screen, 16:9, scales with window size (resolution unknown).
- No scrolling, and no clicking needed; reloads itself about every 15 seconds.

### `index.html` (mobile)

- Same look as the monitor. Tabs for men and women, below them tabs for the phases: group phase, final round, final ranking.
- The current phase is selected when the page opens and is followed until the visitor picks another one.
- Each phase shows the current match per court (only in the current phase), its standings and all its matches in order of their expected time, with court, score and referee.
- The final round also shows the knockout bracket.
- Team filter: when and where do I play or referee next? During the group phase also: what does each place lead to, and when?
- Without a connection the page keeps the last state and says so.
- Auto-refresh that keeps the selected tab and filter.

### `druck.html` (paper)

- A4: schedule, one score slip per match, a help sheet for the desk, a poster with the QR code. Each can be printed on its own.

The printed QR code points to the fixed GitHub Pages URL.

## 7. Defaults to confirm

These were proposed during planning and not explicitly confirmed:

- Lower group is played best of 3 to 15.
- 3rd and 5th place matches, and the QF pairings.
- "Points" in the tie-breakers means ball point difference (not total points scored).
- Forfeit scoring and the final ranking display.
- Start time, match lengths and break lengths are still to be set.

## 8. Done when

- A full tournament can be simulated with made-up results, from first match to final ranking.
- Tests cover score validation, standings with three-way ties, and filling of knockout placeholders.
- Result entry works without internet and syncs later.
- A short README explains setup on Windows and Mac (Git, Python, GitHub login, Pages) and match-day use.
- Dry run on the real laptop and monitor, including a push.

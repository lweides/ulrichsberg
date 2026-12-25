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
- 4 courts: 2 for men, 2 for women. Courts are available all day.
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

26 matches per competition in 13 slots on 2 courts:

| Slot | Matches |
|---|---|
| 1-8 | Group phase, 8 matches per court: A and two matches of B (slots 3 and 8) on the first court, the rest of B on the second |
| 9 | QF1, QF2 |
| 10 | SF1, SF2 |
| 11 | 5th place, lower group match 1 |
| 12 | 3rd place, lower group match 2 |
| 13 | Final, lower group match 3 |

- Both courts finish each phase at the same time. Each group stays on one court, except for the two matches of group B that balance the courts. Match 1 on court 1 is the first team of men's group A.
- Avoid back-to-back matches in the group phase where possible.
- Stable match IDs (e.g. M01-M26, W01-W26) and team IDs (A1, B3). Schedule and results refer only to these. Unknown teams are placeholders ("2nd Group A", "Winner QF1") resolved by the build.
- Matches can be moved between courts or reordered by editing the data files. IDs stay the same. No CLI support is needed for reordering. The build warns if a team plays or referees twice at the same time.
- **Referees:** every match has a referee team from the same competition that is not playing in that slot, shown as a placeholder until known. Can be overridden in the schedule file. Teams referee directly before their own match as rarely as possible (3 times in the group phase and once in the final round per competition; zero is impossible with 9 teams on 2 courts).
- **Times:** a start time and a planned match length per phase. Show times as approximate.
- **Breaks:** can be scheduled with a name and duration (e.g. after the group phase). Later matches move accordingly.
- **Delays:** a small data file with minutes of delay per court, edited by hand on the laptop. It applies to all unplayed matches on that court.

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
[1-4] enter result   [o] other match   [c] correct a result
[p] publish changes  [q] quit
```

(Shown in English here; the real output is German.)

- Validate scores, explain errors and ask again.
- Ask best-of-3 matches set by set and stop when decided.
- Confirm before saving, then save, build locally, commit and push.
- Offline is not an error: save locally and retry the push later.
- On start and via "publish changes": rebuild, commit and push hand-edited data files.
- Show when a court is waiting for teams that are not known yet.
- If a correction changes pairings of matches already played, warn clearly.
- Provide double-click starters (`.bat` for Windows, `.command` for Mac).

## 6. Pages

Both pages are built from the same data and show "last updated". Detailed layout will be worked out later, so start plain.

### `monitor.html` (one on-site desktop monitor)

- Overview of the current phase, men and women side by side. Each side follows its own phase.
- Large: current match on all four courts, with referee and approximate time.
- Below it, every match of the current phase on that court with time, score and referee (current match highlighted). In the final round, knockout and lower matches are in the same list.
- Only four font sizes; the smallest is for the referees in the match list.
- Smaller: standings of the groups, the lower group or the final ranking.
- No page header and no QR code (the code is printed); only a small "last updated" time.
- Long team names can have an optional short name in `teams.json` (`{"name": ..., "short": ...}`), used only in the match list.
- Runs from the local file, full screen, 16:9, scales with window size (resolution unknown).
- No scrolling or clicking; reloads itself about every 15 seconds.

### `index.html` (mobile)

- Same look as the monitor. Tabs for men and women, below them tabs for the phases: group phase, final round, final ranking.
- The current phase is selected when the page opens and is followed until the visitor picks another one.
- Each phase shows the current match per court (only in the current phase), its standings and all its matches in order of time, with court, score and referee.
- Team filter: when and where do I play or referee next?
- Auto-refresh that keeps the selected tab and filter.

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

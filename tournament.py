"""Core logic shared by build.py and input.py.

Reads the data and result files of one competition and computes everything
else: standings, pairings, times and the final ranking. Nothing computed is
ever stored.

References used in schedule.json:
  "team A1"     the team with the ID A1 in teams.json
  "rank A1"     winner of group A, known once all matches of the group are played
  "winner M17"  winner of match M17
  "loser M17"   loser of match M17
A referee can come from the other competition: "women rank A3", "men loser M18".
"""

import json
import os
import re
from pathlib import Path

COMPETITIONS = {"men": "Herren", "women": "Damen"}
PHASES = ("group", "lower", "knockout")
ROUNDS = {
    "QF1": "Viertelfinale 1",
    "QF2": "Viertelfinale 2",
    "SF1": "Halbfinale 1",
    "SF2": "Halbfinale 2",
    "P5": "Spiel um Platz 5",
    "P3": "Spiel um Platz 3",
    "F": "Finale",
}
LOWER_NAME = "Untere Gruppe (Platz 7–9)"
# Final ranking: place -> (round, outcome). Places 7-9 come from the lower group.
PLACES = {
    1: ("F", "winner"), 2: ("F", "loser"),
    3: ("P3", "winner"), 4: ("P3", "loser"),
    5: ("P5", "winner"), 6: ("P5", "loser"),
}
FIRST_LOWER_PLACE = 7


class DataError(Exception):
    """One or more problems in the data files, as German messages."""

    def __init__(self, problems):
        self.problems = [problems] if isinstance(problems, str) else list(problems)
        super().__init__("\n".join(self.problems))


# --- Score validation -------------------------------------------------------

def is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def check_set(a, b, target):
    """Return a German error message, or None if the set score is valid."""
    if not (is_int(a) and is_int(b)) or a < 0 or b < 0:
        return "Punkte müssen ganze Zahlen ab 0 sein."
    high, low = max(a, b), min(a, b)
    if high < target:
        return f"{a}:{b} ist ungültig: Der Satz geht bis {target} Punkte."
    if high - low < 2:
        return f"{a}:{b} ist ungültig: Es braucht mindestens 2 Punkte Vorsprung."
    if high > target and high - low != 2:
        return (f"{a}:{b} ist ungültig: Über {target} Punkte endet der Satz "
                "bei genau 2 Punkten Vorsprung.")
    return None


def sets_won(sets):
    return sum(a > b for a, b in sets), sum(b > a for a, b in sets)


def is_decided(sets, best_of):
    return max(sets_won(sets)) > best_of // 2


def check_match(sets, best_of, target):
    """Return a German error message, or None if the sets form a finished match."""
    if not sets:
        return "Es ist kein Satz eingetragen."
    for number, (a, b) in enumerate(sets, 1):
        if is_decided(sets[:number - 1], best_of):
            return f"Satz {number} ist zu viel: Das Spiel war schon entschieden."
        problem = check_set(a, b, target)
        if problem:
            return f"Satz {number}: {problem}"
    if not is_decided(sets, best_of):
        return "Das Spiel ist noch nicht entschieden."
    return None


def parse_result(raw, rules):
    """Turn one raw result into sets, winner (1 or 2) and flags. Raises ValueError.

    The result may carry its own best_of and points, so that a later change of
    the settings does not touch matches that were already played.
    """
    if not isinstance(raw, dict):
        raise ValueError("Das Ergebnis muss in { } stehen.")
    unknown = set(raw) - {"sets", "forfeit", "shortened", "winner", "teams", "best_of", "points"}
    if unknown:
        raise ValueError(f"Unbekanntes Feld: {', '.join(sorted(unknown))}.")
    for flag in ("forfeit", "shortened"):
        if not isinstance(raw.get(flag, False), bool):
            raise ValueError(f'"{flag}" muss true oder false sein.')
    forfeit, shortened = raw.get("forfeit", False), raw.get("shortened", False)
    winner = raw.get("winner")
    if forfeit and shortened:
        raise ValueError('Bitte nur "forfeit" oder "shortened" angeben.')
    if (forfeit or shortened) and (not is_int(winner) or winner not in (1, 2)):
        raise ValueError('"winner" muss 1 oder 2 sein (erstes oder zweites Team).')
    teams = raw.get("teams")
    if teams is not None and not (isinstance(teams, list) and len(teams) == 2
                                  and all(isinstance(t, str) for t in teams)):
        raise ValueError('"teams" muss so aussehen: ["A1", "A2"].')

    best_of, target = raw.get("best_of", rules["best_of"]), raw.get("points", rules["points"])
    if not (is_int(best_of) and best_of > 0 and best_of % 2 and is_int(target) and target > 0):
        raise ValueError('"best_of" muss eine ungerade Zahl sein und "points" eine Zahl über 0.')
    if forfeit:
        one = [target, 0] if winner == 1 else [0, target]
        return {"sets": [list(one) for _ in range(best_of // 2 + 1)], "winner": winner,
                "forfeit": True, "shortened": False}

    sets = raw.get("sets", [])
    if not isinstance(sets, list) or not all(
            isinstance(s, list) and len(s) == 2 and all(is_int(p) and p >= 0 for p in s)
            for s in sets):
        raise ValueError('"sets" muss so aussehen: [[20, 15]] oder [[15, 9], [12, 15], [15, 11]].')
    if shortened:
        return {"sets": sets, "winner": winner, "forfeit": False, "shortened": True}

    problem = check_match(sets, best_of, target)
    if problem:
        raise ValueError(problem)
    won1, won2 = sets_won(sets)
    actual = 1 if won1 > won2 else 2
    if winner is not None and winner != actual:
        raise ValueError('"winner" passt nicht zu den Sätzen.')
    return {"sets": sets, "winner": actual, "forfeit": False, "shortened": False}


# --- Standings --------------------------------------------------------------

def count(teams, matches):
    """Wins, losses and ball points per team, using only matches among these teams."""
    table = {t: {"played": 0, "wins": 0, "losses": 0, "plus": 0, "minus": 0} for t in teams}
    for m in matches:
        if m["team1"] not in table or m["team2"] not in table:
            continue
        plus = sum(a for a, _ in m["sets"])
        minus = sum(b for _, b in m["sets"])
        for team, own, other, number in ((m["team1"], plus, minus, 1), (m["team2"], minus, plus, 2)):
            row = table[team]
            row["played"] += 1
            row["wins" if m["winner"] == number else "losses"] += 1
            row["plus"] += own
            row["minus"] += other
    return table


def rank_teams(teams, matches, lots=()):
    """Sort teams into a list of tiers, best first. Tied teams share a tier.

    The tie-break order is the `criteria` tuple below. Each criterion gets the
    teams that are still tied and returns a value per team; higher is better.
    """
    total = count(teams, matches)

    def wins(tied):
        return {t: total[t]["wins"] for t in tied}

    def ball_difference(tied):
        return {t: total[t]["plus"] - total[t]["minus"] for t in tied}

    def direct_duel(tied):
        among = count(tied, matches)
        return {t: among[t]["wins"] for t in tied}

    def drawing_lots(tied):
        if not all(t in lots for t in tied):
            return {t: 0 for t in tied}
        return {t: -lots.index(t) for t in tied}

    criteria = (wins, ball_difference, direct_duel, drawing_lots)

    tiers = [list(teams)]
    for criterion in criteria:
        tiers = [part for tier in tiers for part in split(tier, criterion)]
    return tiers


def split(tier, criterion):
    """Split tied teams by a criterion, again for every part that is still tied."""
    if len(tier) == 1:
        return [tier]
    values = criterion(tier)
    parts = [[t for t in tier if values[t] == v] for v in sorted(set(values.values()), reverse=True)]
    if len(parts) == 1:
        return parts
    return [sub for part in parts for sub in split(part, criterion)]


# --- Reading files ----------------------------------------------------------

def unique_keys(pairs):
    """Without this, the last of two equal keys would win silently."""
    keys = [key for key, _ in pairs]
    for key in keys:
        if keys.count(key) > 1:
            raise DataError(f'"{key}" kommt mehrfach vor.')
    return dict(pairs)


def read_json(path, root):
    name = path.relative_to(root).as_posix()
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_keys)
    except DataError as error:
        raise DataError(f"{name}: {error}")
    except FileNotFoundError:
        raise DataError(f"{name}: Datei fehlt.")
    except json.JSONDecodeError as error:
        raise DataError(f"{name}, Zeile {error.lineno}: Kein gültiges JSON "
                        "(oft fehlt ein Komma oder eine Klammer, oder es ist eines zu viel).")
    except UnicodeDecodeError:
        raise DataError(f"{name}: Bitte als UTF-8 speichern.")


def write_text(path, text):
    """Write a file in one step, so nobody ever reads a half-written file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8", newline="\n")
    os.replace(temporary, path)


def write_results(path, results):
    lines = [f"  {json.dumps(key)}: {json.dumps(results[key], ensure_ascii=False)}"
             for key in sorted(results)]
    write_text(path, "{\n" + ",\n".join(lines) + "\n}\n" if lines else "{}\n")


def results_path(root, key, phase):
    return Path(root) / "results" / key / f"{phase}.json"


def load(root, key):
    """Load, check and compute one competition. Raises DataError."""
    root = Path(root)
    folder = root / "data" / key
    raw, problems = {}, []
    for name in ("teams", "settings", "schedule", "delays", "lots"):
        try:
            raw[name] = read_json(folder / f"{name}.json", root)
        except DataError as error:
            problems += error.problems
    raw["results"] = {}
    for phase in PHASES:
        try:
            raw["results"][phase] = read_json(results_path(root, key, phase), root)
        except DataError as error:
            problems += error.problems
    if problems:
        raise DataError(problems)
    return Competition(key, raw)


# --- One competition --------------------------------------------------------

REFERENCE = re.compile(r"(team|rank) ([AB])([1-9]\d*)|(winner|loser) (\S+)")


def split_competition(reference):
    """"women rank A3" -> ("women", "rank A3"), "rank A3" -> (None, "rank A3")."""
    key, _, rest = str(reference).partition(" ")
    return (key, rest) if key in COMPETITIONS else (None, reference)


class Competition:
    def __init__(self, key, raw):
        self.key = key
        self.name = COMPETITIONS[key]
        self.problems = []
        self.warnings = []
        self.busy_courts = set()  # shared courts where the other competition plays first
        for check in (self._read_teams, self._read_settings, self._read_schedule,
                      self._read_delays, self._read_lots, self._read_results):
            try:
                check(raw)
            except (KeyError, TypeError, AttributeError, ValueError) as error:
                name = check.__name__.removeprefix("_read_")
                self._problem(name, f"Unerwarteter Aufbau ({type(error).__name__}: {error}).")
            if self.problems:  # later checks build on the earlier files
                raise DataError(self.problems)
        self._rank_cache = {}
        self._compute()

    def _problem(self, file, text):
        folder = "results" if file.startswith("results") else "data"
        if folder == "results":
            file = file.partition("/")[2] or "*"
        self.problems.append(f"{folder}/{self.key}/{file}.json: {text}")

    # Reading and checking

    def _read_teams(self, raw):
        """Each group maps team IDs to a name or {"name": ..., "short": ...}, in any order.

        The short name is for tight spaces.
        """
        self.groups, self.team_names, self.team_shorts = {}, {}, {}
        for group in ("A", "B"):
            teams = raw["teams"][group]
            if not isinstance(teams, dict) or not all(re.fullmatch(group + r"[1-9]\d*", t) for t in teams):
                self._problem("teams", f'Gruppe {group} muss so aussehen: '
                                       f'{{"{group}1": "Teamname", "{group}2": "Teamname"}}.')
                return
            ids, teams = list(teams), [{"name": t} if isinstance(t, str) else t for t in teams.values()]
            if not all(isinstance(t, dict) and "name" in t and set(t) <= {"name", "short"}
                       and all(isinstance(v, str) and v.strip() for v in t.values()) for t in teams):
                self._problem("teams", f'Gruppe {group}: Jedes Team muss ein Name sein oder '
                                       f'{{"name": "Langer Name", "short": "Kurzname"}}.')
                return
            self.groups[group] = ids
            for tid, team in zip(self.groups[group], teams):
                self.team_names[tid] = team["name"].strip()
                self.team_shorts[tid] = team.get("short", team["name"]).strip()
        for kind, names in (("Name", list(self.team_names.values())),
                            ("Kurzname", list(self.team_shorts.values()))):
            for name in sorted({n for n in names if names.count(n) > 1}):
                self._problem("teams", f'Der {kind} "{name}" kommt mehrfach vor.')

    def _read_settings(self, raw):
        settings = raw["settings"]
        match = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", str(settings["start"]))
        if not match:
            self._problem("settings", '"start" muss eine Uhrzeit wie "09:00" sein.')
            return
        self.start = int(match[1]) * 60 + int(match[2])
        self.courts = settings["courts"]
        if not isinstance(self.courts, list) or not self.courts or not all(map(is_int, self.courts)):
            self._problem("settings", '"courts" muss eine Liste wie [1, 2] sein.')
        self.rules = {}
        for phase in PHASES:
            rules = settings["phases"][phase]
            if not all(is_int(rules[k]) and rules[k] > 0 for k in ("best_of", "points", "minutes")):
                self._problem("settings", f'"{phase}": best_of, points und minutes müssen Zahlen über 0 sein.')
            elif rules["best_of"] % 2 == 0:
                self._problem("settings", f'"{phase}": best_of muss ungerade sein (1, 3, 5).')
            self.rules[phase] = rules
        self.breaks = settings.get("breaks", [])
        for pause in self.breaks:
            if not (is_int(pause["after_slot"]) and is_int(pause["minutes"]) and pause["minutes"] >= 0
                    and isinstance(pause["name"], str)):
                self._problem("settings", "Pausen brauchen after_slot, name und minutes.")
            elif "court" in pause and pause["court"] not in self.courts:
                self._problem("settings", f'Pause "{pause["name"]}": Feld {pause["court"]} gehört nicht zu '
                                          f"den Feldern {self.courts}.")

    def _read_schedule(self, raw):
        self.matches = {}
        rounds = set()
        for entry in raw["schedule"]:
            match = dict(entry)
            mid = match["id"]
            if mid in self.matches:
                self._problem("schedule", f"{mid} kommt mehrfach vor.")
            self.matches[mid] = match
            if match["phase"] not in PHASES:
                self._problem("schedule", f'{mid}: "phase" muss group, lower oder knockout sein.')
            elif match["phase"] == "group" and match.get("group") not in self.groups:
                self._problem("schedule", f'{mid}: "group" muss A oder B sein.')
            elif match["phase"] == "knockout":
                if match.get("round") not in ROUNDS or match["round"] in rounds:
                    self._problem("schedule", f'{mid}: "round" fehlt, ist unbekannt oder doppelt.')
                rounds.add(match.get("round"))
            if not is_int(match["slot"]) or match["slot"] < 1:
                self._problem("schedule", f'{mid}: "slot" muss eine Zahl ab 1 sein.')
            if match["court"] not in self.courts:
                self._problem("schedule", f"{mid}: Feld {match['court']} gehört nicht zu den Feldern "
                              f"{self.courts} in settings.json.")
        for mid, match in self.matches.items():
            for side in ("team1", "team2", "referee"):
                key, _ = split_competition(match[side])
                if side == "referee" and key and key != self.key:
                    continue  # checked by link_referees, which knows both competitions
                if not self._valid_reference(match[side]):
                    self._problem("schedule", f'{mid}: "{match[side]}" ist unbekannt. Erlaubt sind z. B. '
                                  '"team A1", "rank A1", "winner M17", "loser M17".')
        if not self.problems:
            self._check_cycles()

    def _valid_reference(self, reference):
        found = REFERENCE.fullmatch(str(reference))
        if not found:
            return False
        if found[1] == "team":
            return found[2] + found[3] in self.team_names
        if found[1]:
            return int(found[3]) <= len(self.groups[found[2]])
        return found[5] in self.matches

    def _depends_on(self, reference):
        """IDs of the matches that must be played before the reference is known."""
        kind, target = reference.split(" ", 1)
        if kind == "team":
            return []
        if kind == "rank":
            return [m["id"] for m in self.matches.values() if m.get("group") == target[0]]
        return [target]

    def _check_cycles(self):
        done = set()

        def visit(mid, path):
            if mid in path:
                self._problem("schedule", f"{mid} hängt von sich selbst ab.")
                return
            if mid in done:
                return
            for side in ("team1", "team2"):
                for other in self._depends_on(self.matches[mid][side]):
                    visit(other, path | {mid})
            done.add(mid)

        for mid in self.matches:
            visit(mid, frozenset())

    def _read_delays(self, raw):
        self.delays = {}
        for name, minutes in raw["delays"].items():
            found = re.fullmatch(r"court(\d+)", name)
            if not found or int(found[1]) not in self.courts:
                self._problem("delays", f'"{name}" ist unbekannt. Erlaubt: '
                              + ", ".join(f'"court{c}"' for c in self.courts) + ".")
            elif not is_int(minutes):
                self._problem("delays", f'"{name}" muss eine ganze Zahl (Minuten) sein.')
            else:
                self.delays[int(found[1])] = minutes

    def _read_lots(self, raw):
        by_name = {name: tid for tid, name in self.team_names.items()}
        self.lots = {}
        for table in raw["lots"]:
            if table not in ("A", "B", "lower"):
                self._problem("lots", f'"{table}" ist unbekannt. Erlaubt: "A", "B", "lower".')
        for table in ("A", "B", "lower"):
            names = raw["lots"].get(table, [])
            for name in names:
                if name not in by_name:
                    self._problem("lots", f'"{name}" steht nicht in teams.json.')
            self.lots[table] = [by_name.get(name) for name in names]

    def _read_results(self, raw):
        self.results, self.recorded_teams = {}, {}
        for phase in PHASES:
            for mid, entry in raw["results"][phase].items():
                file = f"results/{phase}"
                if mid not in self.matches:
                    self._problem(file, f"{mid} steht nicht im Spielplan.")
                elif self.matches[mid]["phase"] != phase:
                    self._problem(file, f"{mid} gehört in {self.matches[mid]['phase']}.json.")
                else:
                    try:
                        self.results[mid] = parse_result(entry, self.rules[phase])
                        self.recorded_teams[mid] = entry.get("teams")
                    except ValueError as error:
                        self._problem(file, f"{mid}: {error}")

    # Resolving who plays

    def resolve(self, reference):
        """Team ID, or None while it is not known yet."""
        kind, target = reference.split(" ", 1)
        if kind == "team":
            return target
        if kind == "rank":
            return self._team_at(target[0], int(target[1:]))
        result = self.results.get(target)
        if not result:
            return None
        winner = result["winner"]
        side = winner if kind == "winner" else 3 - winner
        return self.resolve(self.matches[target][f"team{side}"])

    def label(self, reference):
        team = self.resolve(reference)
        if team:
            return self.team_names[team]
        kind, target = reference.split(" ", 1)
        if kind == "rank":
            return f"{target[1:]}. Gruppe {target[0]}"
        return ("Sieger " if kind == "winner" else "Verlierer ") + self.title(self.matches[target])

    def title(self, match):
        if match["phase"] == "group":
            return f"Gruppe {match['group']}"
        if match["phase"] == "lower":
            return "Untere Gruppe"
        return ROUNDS[match["round"]]

    def _table_matches(self, table):
        return [m for m in self.matches.values()
                if (m["phase"] == "lower" if table == "lower" else m.get("group") == table)]

    def _table_teams(self, table):
        """Team IDs, or None if the lower group is not known yet."""
        if table != "lower":
            return self.groups[table]
        teams = [self.resolve(r) for r in self._lower_references()]
        return None if None in teams else teams

    def _lower_references(self):
        return list(dict.fromkeys(
            m[side] for m in self._table_matches("lower") for side in ("team1", "team2")))

    def _tiers(self, table):
        """(tiers, played matches, complete) of a group, or None while its teams are unknown."""
        if table not in self._rank_cache:
            teams = self._table_teams(table)
            if teams is None:
                return None
            matches = self._table_matches(table)
            played = [{**self.results[m["id"]], "team1": self.resolve(m["team1"]),
                       "team2": self.resolve(m["team2"])}
                      for m in matches if m["id"] in self.results]
            self._rank_cache[table] = (rank_teams(teams, played, self.lots[table]), played,
                                       bool(matches) and len(played) == len(matches))
        return self._rank_cache[table]

    def _team_at(self, table, place):
        """Team on a place once the group is complete and the place is not tied."""
        ranked = self._tiers(table)
        if not ranked or not ranked[2]:
            return None
        position = 1
        for tier in ranked[0]:
            if position == place and len(tier) == 1:
                return tier[0]
            position += len(tier)
        return None

    # Everything the pages and the input script show

    def _compute(self):
        self._compute_times()
        ordered = sorted(self.matches.values(), key=lambda m: (m["slot"], m["court"], m["id"]))
        self.view = [self._view(m) for m in ordered]
        self.by_id = {m["id"]: m for m in self.view}
        self.tables = {t: self._table(t) for t in ("A", "B", "lower")}
        self.ranking = self._ranking()
        self.court_matches = {
            c: [m for m in self.view if m["court"] == c and not m["played"]] for c in self.courts}
        if any(m["phase"] == "group" and not m["played"] for m in self.view):
            self.stage = "group"
        elif any(not m["played"] for m in self.view):
            self.stage = "knockout"
        else:
            self.stage = "finished"
        self._warn()

    def _compute_times(self):
        """Every slot starts when the longest match of the slot before should be over.

        A break with a "court" is only for that court, which needs a free slot for it.
        It is shown on the pages but does not move any match.
        """
        self.slot_start, self.break_times = {}, []
        now = self.start
        for slot in sorted({m["slot"] for m in self.matches.values()}):
            self.slot_start[slot] = now
            now += max(self.rules[m["phase"]]["minutes"]
                       for m in self.matches.values() if m["slot"] == slot)
            for pause in self.breaks:
                if pause["after_slot"] == slot:
                    self.break_times.append({"after_slot": slot, "name": pause["name"],
                                             "minutes": pause["minutes"], "time": clock(now),
                                             "court": pause.get("court")})
                    if "court" not in pause:
                        now += pause["minutes"]

    def planned_start(self, mid):
        """Minutes since midnight, including the delay of the court."""
        match = self.by_id[mid]
        delay = self.delays.get(match["court"], 0) if match["played"] else match["delay"]
        return self.slot_start[match["slot"]] + delay

    def side(self, reference):
        key, rest = split_competition(reference)
        if key:  # filled in by link_referees
            return {"id": None, "name": COMPETITIONS[key], "short": COMPETITIONS[key]}
        team = self.resolve(rest)
        name = self.label(rest)
        return {"id": team, "name": name, "short": self.team_shorts.get(team, name)}

    def _view(self, match):
        mid = match["id"]
        result = self.results.get(mid)
        planned = self.slot_start[match["slot"]]
        delay = 0 if result else self.delays.get(match["court"], 0)

        return {
            "id": mid, "phase": match["phase"], "round": match.get("round"),
            "title": self.title(match), "slot": match["slot"], "court": match["court"],
            "time": clock(planned + delay), "planned": planned, "delay": delay,
            "team1": self.side(match["team1"]), "team2": self.side(match["team2"]),
            "referee": self.side(match["referee"]),
            "played": bool(result),
            "sets": result["sets"] if result else [],
            "winner": result["winner"] if result else None,
            "forfeit": bool(result and result["forfeit"]),
            "shortened": bool(result and result["shortened"]),
        }

    def _table(self, table):
        ranked = self._tiers(table)
        if ranked is None:
            rows = [{"place": None, "id": self.resolve(r), "name": self.label(r), "played": 0,
                     "wins": 0, "losses": 0, "plus": 0, "minus": 0, "tied": False}
                    for r in self._lower_references()]
            return {"complete": False, "rows": rows}
        tiers, played, complete = ranked
        numbers = count(self._table_teams(table), played)
        rows, place = [], 1
        for tier in tiers:
            for team in tier:
                rows.append({"place": place if played else None, "id": team, "name": self.team_names[team],
                             **numbers[team], "tied": complete and len(tier) > 1})
            place += len(tier)
        return {"complete": complete, "rows": rows}

    def _ranking(self):
        by_round = {m["round"]: m for m in self.view if m["round"]}
        ranking = []
        for place, (name, outcome) in PLACES.items():
            match = by_round.get(name)
            team = None
            if match and match["played"]:
                side = match["winner"] if outcome == "winner" else 3 - match["winner"]
                team = match[f"team{side}"]["id"]
            ranking.append((place, team))
        for index in range(len(self._lower_references())):
            ranking.append((FIRST_LOWER_PLACE + index, self._team_at("lower", index + 1)))
        return [{"place": p, "id": t, "name": self.team_names.get(t)} for p, t in ranking]

    def _outlook(self):
        """What each place of a group leads to: the first match, and matches to referee."""
        def short(match):
            return {k: match[k] for k in ("title", "time", "court")}

        outlook = {}
        for group, teams in self.groups.items():
            outlook[group] = []
            for place in range(1, len(teams) + 1):
                reference = f"rank {group}{place}"
                plays, referees = ([m for m in self.view if reference in [self.matches[m["id"]][s] for s in sides]]
                                   for sides in (("team1", "team2"), ("referee",)))
                outlook[group].append({"place": place, "match": short(plays[0]) if plays else None,
                                       "referee": [short(m) for m in referees]})
        return outlook

    # Warnings

    def _warn(self):
        def warn(text):
            self.warnings.append(f"{self.name}: {text}")

        for table, title in (("A", "Gruppe A"), ("B", "Gruppe B"), ("lower", "Untere Gruppe")):
            ranked = self._tiers(table)
            if ranked and ranked[2]:
                for tier in ranked[0]:
                    if len(tier) > 1:
                        names = ", ".join(self.team_names[t] for t in tier)
                        warn(f"{title}: Gleichstand zwischen {names}. Bitte losen und die Reihenfolge "
                             f'in data/{self.key}/lots.json bei "{table}" eintragen.')

        for slot in sorted(self.slot_start):
            matches = [m for m in self.view if m["slot"] == slot]
            for court in self.courts:
                ids = [m["id"] for m in matches if m["court"] == court]
                if len(ids) > 1:
                    warn(f"{' und '.join(ids)} sind beide in Slot {slot} auf Feld {court} geplant.")
            duties = {}
            for m in matches:
                for side in ("team1", "team2", "referee"):
                    who = m[side]["id"] or self.matches[m["id"]][side]
                    duties.setdefault(who, []).append((m, side))
            for jobs in duties.values():
                if len(jobs) > 1:
                    text = " und ".join(
                        f"{'Schiedsgericht' if side == 'referee' else 'Spiel'} {m['id']}" for m, side in jobs)
                    match, side = jobs[0]
                    warn(f"{match[side]['name']} ist in Slot {slot} mehrfach eingeteilt: {text}.")

        for mid, match in self.matches.items():
            for side in ("team1", "team2", "referee"):
                if split_competition(match[side])[0]:
                    continue
                late = [o for o in self._depends_on(match[side])
                        if self.matches[o]["slot"] >= match["slot"]]
                if late:
                    warn(f"{mid} ist in Slot {match['slot']} geplant, braucht aber vorher das Ergebnis "
                         f"von {', '.join(late)}.")
                    break

        for m in self.view:
            if not m["played"]:
                continue
            now = [m["team1"]["id"], m["team2"]["id"]]
            if m["shortened"]:
                score = [(sets_won(m["sets"])[n], sum(s[n] for s in m["sets"])) for n in (0, 1)]
                if score[m["winner"] - 1] < score[2 - m["winner"]]:
                    warn(f"{m['id']} ist verkürzt und {m['team' + str(m['winner'])]['name']} als Sieger "
                         "eingetragen, lag aber zurück. Bitte prüfen.")
            before = self.recorded_teams[m["id"]]
            if None in now:
                warn(f"ACHTUNG: {m['id']} hat ein Ergebnis, aber die Teams stehen nicht (mehr) fest.")
            elif before and before != now:
                old = " gegen ".join(self.team_names.get(t, str(t)) for t in before)
                new = " gegen ".join(self.team_names[t] for t in now)
                warn(f"ACHTUNG: {m['id']} wurde als {old} gespielt, die Paarung ist jetzt aber {new}. "
                     f"Bitte Ergebnisse prüfen.")

    def record(self, mid):
        """What a result keeps about its match: who played, and under which rules."""
        match = self.by_id[mid]
        teams = [match["team1"]["id"], match["team2"]["id"]]
        rules = self.rules[match["phase"]]
        return {**({} if None in teams else {"teams": teams}),
                "best_of": rules["best_of"], "points": rules["points"]}

    def to_page(self):
        """Plain data for the pages, with only the courts used in the current phase."""
        group = self.stage == "group"
        courts = [c for c in sorted(self.courts)
                  if any(m["court"] == c and (m["phase"] == "group") == group for m in self.view)]
        return {
            "key": self.key, "name": self.name, "stage": self.stage,
            "teams": [{"id": t, "name": n} for t, n in self.team_names.items()],
            "matches": self.view, "tables": self.tables, "ranking": self.ranking,
            "breaks": self.break_times, "outlook": self._outlook(),
            "courts": [{"court": c, "next": [m["id"] for m in self.court_matches[c][:2]],
                        "busy": c in self.busy_courts} for c in courts],
        }


def clock(minutes):
    return f"{minutes // 60 % 24:02}:{minutes % 60:02}"


def load_all(root):
    """Load both competitions. Raises DataError with the problems of both."""
    competitions, problems = [], []
    for key in COMPETITIONS:
        try:
            competitions.append(load(root, key))
        except DataError as error:
            problems += error.problems
    if not problems:
        for competition, other in (competitions, competitions[::-1]):
            problems += link_referees(competition, other)
    if not problems:
        for court in sorted(set(competitions[0].courts) & set(competitions[1].courts)):
            catch_up_in_conversions(competitions, court)
            check_shared_court(competitions, court)
    if problems:
        raise DataError(problems)
    return competitions


def link_referees(competition, other):
    """Fill in the referees that come from the other competition. Returns problems.

    Their ID is "women A3", so that it is never mistaken for a team of this competition.
    """
    problems = []
    for mid, match in competition.matches.items():
        key, reference = split_competition(match["referee"])
        if not key:
            continue
        if not other._valid_reference(reference):
            problems.append(f'data/{competition.key}/schedule.json: {mid}: "{match["referee"]}" ist unbekannt.')
            continue
        referee = other.side(reference)
        competition.by_id[mid]["referee"] = {
            "id": referee["id"] and f"{key} {referee['id']}",
            "name": f"{referee['name']} ({other.name})", "short": f"{referee['short']} ({other.name[0]})"}

        start = competition.slot_start[match["slot"]]
        end = start + competition.rules[match["phase"]]["minutes"]

        def warn(text):
            competition.warnings.append(f"{competition.name}: {text}")

        def overlaps(m, owner):
            begin = owner.slot_start[m["slot"]]
            return begin < end and start < begin + owner.rules[m["phase"]]["minutes"]

        late = [o for o in other._depends_on(reference)
                if other.slot_start[other.matches[o]["slot"]] + other.rules[other.matches[o]["phase"]]["minutes"] > start]
        if late:
            warn(f"Das Schiedsgericht von {mid} steht erst nach {', '.join(late)} fest.")
        who = referee["id"] or reference
        busy = [m["id"] for m in other.view if overlaps(m, other)
                and who in [m[s]["id"] or other.matches[m["id"]][s] for s in ("team1", "team2", "referee")]]
        busy += [m["id"] for m in competition.view if m["id"] > mid and overlaps(m, competition)
                 and competition.matches[m["id"]]["referee"].startswith(key + " ")
                 and (other.resolve(split_competition(competition.matches[m["id"]]["referee"])[1])
                      or split_competition(competition.matches[m["id"]]["referee"])[1]) == who]
        if busy:
            warn(f"{referee['name']} ({other.name}) ist gleichzeitig mehrfach eingeteilt: "
                 f"Schiedsgericht {mid} und {', '.join(busy)}.")
    return problems


def court_schedule(competitions, court):
    """All matches on a court as (planned start, competition, match), in the planned order."""
    return sorted(((c.slot_start[m["slot"]], c, m) for c in competitions for m in c.view
                   if m["court"] == court), key=lambda x: x[0])


def conversion_minutes(competition, match):
    """How long the court needs to be converted for this match of the competition."""
    earlier = [m["slot"] for m in competition.view
               if m["court"] == match["court"] and m["slot"] < match["slot"]]
    return sum(b["minutes"] for b in competition.breaks if b.get("court") == match["court"]
               and max(earlier, default=0) <= b["after_slot"] < match["slot"])


def catch_up_in_conversions(competitions, court):
    """The time a conversion does not need makes up for a delay of the matches after it.

    This holds until the last match before the conversion is played. From then on the delay
    of the court is what is left, which input.py stores.
    """
    def remaining(competition):
        delay = competition.delays.get(court, 0)
        return max(0, delay - spare) if delay > 0 else delay

    schedule = court_schedule(competitions, court)
    spare = 0
    for (previous, first, before), (start, second, after) in zip(schedule, schedule[1:]):
        if first is not second and not before["played"]:
            end = previous + first.rules[before["phase"]]["minutes"]
            pause = next((b for b in reversed(second.break_times)
                          if b["court"] == court and b["after_slot"] < after["slot"]), None)
            if pause:
                pause["time"] = clock(end + remaining(second))
            free = start - end
            spare += max(0, free - conversion_minutes(second, after))
        if not after["played"]:
            after["delay"] = remaining(second)
            after["time"] = clock(start + after["delay"])


def check_shared_court(competitions, court):
    """Find out who plays first on a court used by both, and warn if the change is too short."""
    matches = sorted(((c.planned_start(m["id"]), c, m) for c in competitions for m in c.view
                      if m["court"] == court), key=lambda x: x[0])
    waiting = [c for _, c, m in matches if not m["played"]]
    for competition in waiting:
        if competition is not waiting[0]:
            competition.busy_courts.add(court)
    for (start, first, before), (following, second, after) in zip(matches, matches[1:]):
        if first is second or after["played"]:
            continue
        needed = conversion_minutes(second, after)
        gap = following - start - first.rules[before["phase"]]["minutes"]
        if gap < needed or gap < 0:
            second.warnings.append(
                f"Feld {court}: Zwischen {before['id']} ({first.name}) und {after['id']} ({second.name}) "
                + (f"bleiben nur {gap} Minuten, nötig sind {needed}." if gap >= 0
                   else "ist zu wenig Zeit, die Spiele überschneiden sich."))

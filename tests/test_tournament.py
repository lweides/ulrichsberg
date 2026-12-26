import json
import sys
import tempfile
import unittest
from itertools import combinations
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import input as entry  # noqa: E402
from build import build  # noqa: E402
from input import delay_hint  # noqa: E402
from simulate import copy_project, play, use_sample_data  # noqa: E402
from tournament import (DataError, check_match, check_set, load, load_all, parse_result,  # noqa: E402
                        rank_teams, results_path)

GROUP = {"best_of": 1, "points": 20}
THREE = {"best_of": 3, "points": 15}


def m(a, b, *sets):
    won = sum(x > y for x, y in sets) > len(sets) / 2
    return {"team1": a, "team2": b, "sets": [list(s) for s in sets], "winner": 1 if won else 2}


class Scores(unittest.TestCase):
    def test_sets(self):
        for a, b in ((20, 0), (20, 18), (18, 20), (21, 19), (31, 33)):
            self.assertIsNone(check_set(a, b, 20), (a, b))
        for a, b in ((19, 17), (20, 19), (21, 20), (22, 19), (25, 10), (20, 20), (-1, 20), (20.0, 3)):
            self.assertIsNotNone(check_set(a, b, 20), (a, b))

    def test_matches(self):
        self.assertIsNone(check_match([[15, 9], [15, 13]], 3, 15))
        self.assertIsNone(check_match([[15, 9], [13, 15], [16, 18]], 3, 15))
        self.assertIsNotNone(check_match([[15, 9]], 3, 15))
        self.assertIsNotNone(check_match([[15, 9], [15, 9], [15, 9]], 3, 15))
        self.assertIsNotNone(check_match([], 1, 20))

    def test_forfeit(self):
        self.assertEqual(parse_result({"forfeit": True, "winner": 2}, GROUP)["sets"], [[0, 20]])
        self.assertEqual(parse_result({"forfeit": True, "winner": 1}, THREE)["sets"], [[15, 0], [15, 0]])
        with self.assertRaises(ValueError):
            parse_result({"forfeit": True}, GROUP)

    def test_shortened(self):
        result = parse_result({"sets": [[12, 9]], "shortened": True, "winner": 1}, GROUP)
        self.assertEqual((result["winner"], result["shortened"]), (1, True))
        for raw in ({"sets": [[12, 9]]}, {"sets": [[12, 9]], "shortened": True},
                    {"sets": [[20, 9]], "winner": 2}, {"sets": [[20, 9]], "typo": 1}, {"sets": "20:9"}):
            with self.assertRaises(ValueError):
                parse_result(raw, GROUP)


class Ranking(unittest.TestCase):
    def test_wins_before_difference(self):
        matches = [m("a", "b", (20, 18)), m("a", "c", (20, 18)), m("b", "c", (20, 0))]
        self.assertEqual(rank_teams("abc", matches), [["a"], ["b"], ["c"]])

    def test_difference(self):
        matches = [m("a", "b", (20, 10)), m("b", "c", (20, 15)), m("c", "a", (20, 18))]
        self.assertEqual(rank_teams("abc", matches), [["a"], ["c"], ["b"]])

    def test_direct_duel_of_two(self):
        # a and b: 1 win, difference 0 each; b beat a.
        matches = [m("b", "a", (20, 15)), m("a", "c", (20, 15)), m("c", "b", (20, 15)),
                   m("c", "d", (20, 15))]
        self.assertEqual(rank_teams("abcd", matches), [["c"], ["b"], ["a"], ["d"]])

    def test_three_way_circle_needs_lots(self):
        matches = [m("a", "b", (20, 15)), m("b", "c", (20, 15)), m("c", "a", (20, 15))]
        self.assertEqual(rank_teams("abc", matches), [["a", "b", "c"]])
        self.assertEqual(rank_teams("abc", matches, ["c", "a", "b"]), [["c"], ["a"], ["b"]])
        self.assertEqual(rank_teams("abc", matches, ["c", "a"]), [["a", "b", "c"]])

    def test_three_way_uses_only_matches_among_them(self):
        matches = [m("a", "b", (20, 15)), m("a", "c", (20, 15)), m("b", "c", (20, 15)),
                   m("d", "a", (20, 10)), m("b", "d", (20, 15)), m("e", "b", (20, 15)),
                   m("c", "d", (20, 15)), m("c", "e", (20, 15)), m("d", "e", (20, 15))]
        # a, b, c: 2 wins and difference 0. d has 2 wins and +5.
        self.assertEqual(rank_teams("abcde", matches), [["d"], ["a"], ["b"], ["c"], ["e"]])


class RealSchedule(unittest.TestCase):
    def test_schedule_is_complete_and_has_no_conflicts(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "copy"
            copy_project(root)
            for key in ("men", "women"):  # delays of the day say nothing about the plan
                (root / "data" / key / "delays.json").write_text("{}")
            for competition in load_all(root):
                self.assertEqual(competition.warnings, [])
                for group, teams in competition.groups.items():
                    played = sorted(tuple(sorted((m["team1"]["id"], m["team2"]["id"])))
                                    for m in competition.view if m["title"] == f"Gruppe {group}")
                    self.assertEqual(played, sorted(combinations(sorted(teams), 2)))


class Files(unittest.TestCase):
    """Tests on a copy of the project with sample data and empty results."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "copy"
        copy_project(self.root)
        use_sample_data(self.root)

    def read(self, path):
        return json.loads((self.root / path).read_text(encoding="utf-8"))

    def write(self, path, value):
        text = value if isinstance(value, str) else json.dumps(value)
        (self.root / path).write_text(text, encoding="utf-8")

    def schedule(self, mid, **changes):
        rows = self.read("data/men/schedule.json")
        next(r for r in rows if r["id"] == mid).update(changes)
        self.write("data/men/schedule.json", rows)

    def group_results(self, skip=()):
        """Lower number always wins, with a clear margin."""
        return {r["id"]: {"sets": [[20, 10]]} for r in self.read("data/men/schedule.json")
                if r["phase"] == "group" and r["id"] not in skip}

    def test_empty_tournament_has_no_warnings(self):
        for competition in load_all(self.root):
            self.assertEqual(competition.warnings, [])
            self.assertEqual(competition.stage, "group")

    def test_placeholders_wait_for_the_whole_group(self):
        self.write("results/men/group.json", self.group_results(skip=["M13"]))  # A2-A3 missing
        men = load(self.root, "men")
        self.assertEqual(men.by_id["M17"]["team1"], {"id": None, "name": "2. Gruppe A", "short": "2. Gruppe A"})
        self.assertEqual(men.by_id["M17"]["team2"]["id"], "B3")  # group B is complete

    def test_knockout_is_filled(self):
        self.write("results/men/group.json", self.group_results())
        two = [[15, 5], [15, 5]]
        men = load(self.root, "men")
        pairs = lambda c, mid: (c.by_id[mid]["team1"]["id"], c.by_id[mid]["team2"]["id"])
        self.assertEqual(pairs(men, "M17"), ("A2", "B3"))
        self.assertEqual(pairs(men, "M18"), ("B2", "A3"))
        self.assertEqual([pairs(men, x) for x in ("M22", "M24", "M26")],
                         [("A4", "B4"), ("A4", "B5"), ("B4", "B5")])
        self.assertEqual(men.by_id["M19"]["team2"]["name"], "Sieger Viertelfinale 2")
        self.write("results/men/knockout.json", {"M17": {"sets": two}, "M18": {"sets": two}})
        men = load(self.root, "men")
        self.assertEqual(pairs(men, "M19"), ("A1", "B2"))
        self.assertEqual(pairs(men, "M20"), ("B1", "A2"))
        self.assertEqual(pairs(men, "M21"), ("B3", "A3"))
        self.write("results/men/knockout.json",
                   {x: {"sets": two} for x in ("M17", "M18", "M19", "M20", "M21", "M23", "M25")})
        self.write("results/men/lower.json", {x: {"sets": two} for x in ("M22", "M24", "M26")})
        men = load(self.root, "men")
        self.assertEqual([r["id"] for r in men.ranking],
                         ["A1", "B1", "B2", "A2", "B3", "A3", "A4", "B4", "B5"])
        self.assertEqual((men.stage, men.warnings), ("finished", []))

    def test_unresolved_tie_stays_open_until_lots(self):
        results = self.group_results()
        # A1 beats A2 beats A3 beats A1, all 20:15 and all 20:10 against A4.
        for mid, sets in {"M01": [20, 15], "M06": [15, 20], "M13": [20, 15]}.items():
            results[mid] = {"sets": [sets]}
        self.write("results/men/group.json", results)
        men = load(self.root, "men")
        self.assertIsNone(men.by_id["M19"]["team1"]["id"])
        self.assertEqual(men.by_id["M22"]["team1"]["id"], "A4")  # place 4 is clear
        self.assertIn("Gleichstand", men.warnings[0])
        names = list(self.read("data/men/teams.json")["A"].values())
        self.write("data/men/lots.json", {"A": [names[2], names[0], names[1]], "B": [], "lower": []})
        men = load(self.root, "men")
        self.assertEqual(men.by_id["M19"]["team1"]["id"], "A3")
        self.assertEqual(men.warnings, [])

    def test_correction_warns_about_played_match(self):
        results = self.group_results()
        self.write("results/men/group.json", results)
        self.write("results/men/knockout.json",
                   {"M17": {"sets": [[15, 5], [15, 5]], "teams": ["A2", "B3"]}})
        self.assertEqual(load(self.root, "men").warnings, [])
        results["M13"] = {"sets": [[10, 20]]}  # A3 beats A2 and becomes second
        self.write("results/men/group.json", results)
        self.assertTrue(any("ACHTUNG: M17" in w for w in load(self.root, "men").warnings))
        del results["M13"]
        self.write("results/men/group.json", results)
        self.assertTrue(any("ACHTUNG: M17" in w for w in load(self.root, "men").warnings))

    def test_times_breaks_and_delays(self):
        men = load(self.root, "men")
        self.assertEqual([men.by_id[x]["time"] for x in ("M01", "M03", "M14", "M17", "M25")],
                         ["09:00", "09:25", "11:55", "12:50", "16:50"])
        self.write("data/men/delays.json", {"court1": 15, "court2": 0})
        self.write("results/men/group.json", {"M01": {"sets": [[20, 10]]}})
        men = load(self.root, "men")
        self.assertEqual([men.by_id[x]["time"] for x in ("M01", "M03", "M04")], ["09:00", "09:40", "09:25"])
        self.assertEqual(load(self.root, "women").by_id["W13"]["time"], "09:25")

    def test_court_changes_from_men_to_women(self):
        def courts(competition):
            return [(c["court"], c["busy"]) for c in competition.to_page()["courts"]]

        men, women = load_all(self.root)
        self.assertEqual(men.warnings + women.warnings, [])
        self.assertEqual((courts(men), courts(women)), ([(1, False), (2, False)], [(3, False), (4, False)]))
        self.assertEqual([m["time"] for m in women.view if m["court"] == 2], ["15:30", "16:10", "16:50"])
        self.assertEqual([(b["name"], b["time"], b["court"]) for b in women.break_times],
                         [("Mittagspause", "12:20", None), ("Umbau auf Damenfeld", "14:50", 2)])
        play(self.root, "women", 16)
        self.assertEqual(courts(load_all(self.root)[1]), [(2, True), (3, False)])
        play(self.root, "men", 22)  # the men are finished on court 2
        self.assertEqual(courts(load_all(self.root)[1]), [(2, False), (3, False)])

    def test_referees_from_the_other_competition(self):
        men, women = load_all(self.root)
        self.assertEqual(men.by_id["M17"]["referee"],
                         {"id": None, "name": "3. Gruppe A (Damen)", "short": "3. Gruppe A (D)"})
        play(self.root, "women", 16)
        men, women = load_all(self.root)
        third = women.tables["A"]["rows"][2]
        self.assertEqual(men.by_id["M17"]["referee"]["id"], "women " + third["id"])
        self.assertEqual(men.by_id["M17"]["referee"]["name"], third["name"] + " (Damen)")
        for referee, expected in (("women rank A4", "gleichzeitig mehrfach"), ("women winner W17", "erst nach W17")):
            self.schedule("M17", referee=referee)
            self.assertIn(expected, " ".join(load_all(self.root)[0].warnings))
        for referee in ("women rank A7", "women winner W99", "men rank A1", "women"):
            self.schedule("M17", referee=referee)
            with self.assertRaisesRegex(DataError, "M17"):
                load_all(self.root)

    def test_too_little_time_to_change_a_court(self):
        for delay, expected in ((10, None), (15, "bleiben nur 25 Minuten, nötig sind 30"), (60, "überschneiden")):
            self.write("data/men/delays.json", {"court1": 0, "court2": delay})
            warnings = load_all(self.root)[1].warnings
            self.assertEqual(len(warnings), 1 if expected else 0)
            self.assertIn(expected or "", " ".join(warnings))

    def test_moving_a_match(self):
        self.write("results/men/group.json", {"M01": {"sets": [[20, 10]]}})
        self.schedule("M05", slot=5)
        self.schedule("M09", slot=3)
        men = load(self.root, "men")
        self.assertEqual((men.by_id["M05"]["time"], men.by_id["M09"]["time"]), ("10:40", "09:50"))
        self.assertEqual([x["id"] for x in men.court_matches[2][:5]], ["M12", "M04", "M09", "M08", "M05"])
        self.assertTrue(men.by_id["M01"]["played"])
        # B4 now plays M16 and M09 in the same slot.
        self.assertTrue(any("mehrfach eingeteilt" in w for w in men.warnings))

    def test_warnings_for_impossible_schedules(self):
        self.schedule("M17", slot=8)
        warnings = " ".join(load(self.root, "men").warnings)
        self.assertIn("sind beide in Slot 8 auf Feld 1", warnings)
        self.assertIn("M17 ist in Slot 8 geplant, braucht aber vorher", warnings)

    def test_order_of_teams_does_not_matter(self):
        self.write("results/men/group.json", self.group_results())
        before = load(self.root, "men")
        teams = self.read("data/men/teams.json")
        self.write("data/men/teams.json", {g: dict(reversed(teams[g].items())) for g in teams})
        after = load(self.root, "men")
        self.assertEqual((after.view, after.tables), (before.view, before.tables))

    def test_shortened_match_warns_if_the_winner_was_behind(self):
        for winner, sets, expected in ((1, [[12, 9]], 0), (2, [[12, 9]], 1), (2, [], 0), (1, [[9, 9]], 0)):
            self.write("results/men/group.json", {"M01": {"sets": sets, "shortened": True, "winner": winner}})
            self.assertEqual(len(load(self.root, "men").warnings), expected, (winner, sets))

    def test_outlook_tells_what_each_place_leads_to(self):
        first, last = (load(self.root, "men").to_page()["outlook"]["A"][n] for n in (0, 3))
        self.assertEqual((first["place"], first["match"]["title"]), (1, "Halbfinale 1"))
        self.assertEqual((last["place"], last["match"]["title"]), (4, "Untere Gruppe"))

    def test_no_places_before_the_first_match(self):
        self.assertEqual([r["place"] for r in load(self.root, "men").tables["A"]["rows"]], [None] * 4)
        self.write("results/men/group.json", {"M01": {"sets": [[20, 10]]}})
        self.assertEqual(load(self.root, "men").tables["A"]["rows"][0]["place"], 1)

    def test_conversion_makes_up_for_a_delay(self):
        planned = load(self.root, "women").break_times
        self.assertEqual([b["time"] for b in planned], ["12:20", "14:50"])
        # 40 minutes are free and 30 are needed, so 10 minutes are made up.
        for delay, conversion, after in ((20, "15:10", "15:40"), (5, "14:55", "15:30"), (-10, "14:40", "15:20")):
            for key in ("men", "women"):
                self.write(f"data/{key}/delays.json", {"court2": delay})
            men, women = load_all(self.root)
            self.assertEqual([b["time"] for b in women.to_page()["breaks"]], ["12:20", conversion])
            self.assertEqual(next(m for m in women.view if m["court"] == 2)["time"], after)
            self.assertEqual(men.warnings + women.warnings, [])

    def test_delay_hint(self):
        def hint(clock, mid="M01"):
            hours, minutes = clock.split(":")
            competitions = load_all(self.root)
            match = next(c.by_id[mid] for c in competitions if mid in c.by_id)
            return delay_hint(competitions, match, int(hours) * 60 + int(minutes))

        self.write("results/men/group.json", {"M01": {"sets": [[20, 10]]}})  # planned until 09:25
        for clock in ("09:16", "09:25", "09:34", "20:00"):
            self.assertIsNone(hint(clock), clock)
        self.assertIn("15 Minuten hinter dem Plan. Bei Bedarf mit [v] 15 ", hint("09:39"))
        self.assertIn("10 Minuten vor dem Plan. Bei Bedarf mit [v] -10 ", hint("09:14"))
        self.write("data/men/delays.json", {"court1": -10})
        self.assertIsNone(hint("09:14"))
        self.assertIn("im Plan. Bei Bedarf mit [v] 0 ", hint("09:25"))

    def test_lunch_makes_up_for_a_delay_but_is_not_an_early_finish(self):
        play(self.root, "men", 16)
        men = load(self.root, "men")
        last = [m for m in men.view if m["court"] == 1 and m["phase"] == "group"][-1]
        for clock, expected in ((12 * 60 + 20, None), (12 * 60 + 45, None), (12 * 60 + 5, "vor dem Plan")):
            hint = delay_hint(load_all(self.root), last, clock)
            self.assertIn(expected, hint) if expected else self.assertIsNone(hint)

    def test_a_court_can_be_early(self):
        self.write("data/men/delays.json", {"court1": -10, "court2": 0})
        self.write("results/men/group.json", {"M01": {"sets": [[20, 10]]}})
        men = load(self.root, "men")
        self.assertEqual([men.by_id[x]["time"] for x in ("M01", "M03", "M04")], ["09:00", "09:15", "09:25"])

    def test_file_broken_during_entry_does_not_stop_the_script(self):
        def answer(prompt):
            if "Speichern" not in prompt:
                return "20:15"
            self.write("data/men/delays.json", '{"court1": 20 "court2": 0}')
            return "j"

        men = load(self.root, "men")
        with mock.patch.multiple(entry, ROOT=self.root, ask=answer, publish=mock.DEFAULT), mock.patch("builtins.print"):
            entry.enter_result(men, men.by_id["M01"])
        self.assertIn("M01", self.read("results/men/group.json"))

    def test_site_settings_are_checked(self):
        for wrong in ({"court_notes": {"Feld 4": "x"}}, {"date": "19.6.2027"}, {"date": 5}):
            self.write("data/site.json", {"title": "x", **wrong})
            with self.subTest(wrong), self.assertRaisesRegex(DataError, next(iter(wrong))):
                build(self.root)
        self.write("data/site.json", {"title": "x", "date": "2027-06-19", "court_notes": {"4": "y"}})
        self.assertEqual(build(self.root), [])

    def test_short_names(self):
        teams = self.read("data/men/teams.json")
        teams["A"]["A1"] = {"name": "Ein sehr langer Name", "short": "Kurz"}
        self.write("data/men/teams.json", teams)
        men = load(self.root, "men")
        self.assertEqual(men.by_id["M01"]["team1"], {"id": "A1", "name": "Ein sehr langer Name", "short": "Kurz"})
        self.assertEqual(men.by_id["M01"]["team2"]["short"], teams["A"]["A2"])
        self.assertIn("Ein sehr langer Name", [r["name"] for r in men.tables["A"]["rows"]])

    def test_broken_files_are_explained(self):
        cases = [
            ("data/men/teams.json", '{"A": {"A1": "x",}}', "Zeile 1"),
            ("data/men/teams.json", '{"A": {"A1": "x", "A2": "x"}, "B": {"B1": "y"}}', "mehrfach"),
            ("data/men/teams.json", '{"A": {"A1": "x", "A1": "z"}, "B": {"B1": "y"}}', '"A1" kommt mehrfach'),
            ("data/men/teams.json", {"A": ["x"], "B": ["y"]}, "Gruppe A"),
            ("data/men/teams.json", {"A": {"B1": "x"}, "B": {"B1": "y"}}, "Gruppe A"),
            ("results/men/group.json", '{"M01": {"sets": [[20, 1]]}, "M01": {"sets": [[1, 20]]}}', '"M01" kommt mehrfach'),
            ("results/men/group.json", {"M01": {"sets": [[20, 1]], "teams": [["A1"], ["A2"]]}}, "teams"),
            ("results/men/group.json", {"M01": {"sets": [[20, 1]], "best_of": 2}}, "best_of"),
            ("data/men/teams.json", '[]', "teams.json"),
            ("data/men/teams.json", {"A": {"A1": {"short": "x"}}, "B": {"B1": "y"}}, "Gruppe A"),
            ("data/men/teams.json", {"A": {"A1": {"name": "x", "kurz": "z"}}, "B": {"B1": "y"}}, "Gruppe A"),
            ("data/men/teams.json", {"A": {"A1": {"name": "x", "short": "y"}}, "B": {"B1": "y"}}, "Kurzname"),
            ("results/men/group.json", {"M01": {"sets": [[20, 19]]}}, "M01"),
            ("results/men/group.json", {"M17": {"sets": [[20, 10]]}}, "knockout.json"),
            ("results/men/group.json", {"M99": {"sets": [[20, 10]]}}, "nicht im Spielplan"),
            ("results/men/group.json", [], "results/men"),
            ("data/men/delays.json", {"court3": 5}, "court3"),
            ("data/men/lots.json", {"A": ["Niemand"]}, "Niemand"),
            ("data/men/settings.json", {"start": "9 Uhr"}, "Uhrzeit"),
            ("data/men/settings.json", {**json.loads((self.root / "data/men/settings.json").read_text()),
                                        "breaks": [{"after_slot": 1, "name": "x", "minutes": 5, "court": 4}]},
             "Feld 4"),
            ("data/men/lots.json", {"a": []}, '"a" ist unbekannt'),
        ]
        for path, content, expected in cases:
            with self.subTest(path=path, expected=expected):
                original = (self.root / path).read_text(encoding="utf-8")
                self.write(path, content)
                with self.assertRaises(DataError) as caught:
                    load(self.root, "men")
                self.assertIn(expected, str(caught.exception))
                self.write(path, original)
        self.schedule("M17", team1="winner M25")
        with self.assertRaisesRegex(DataError, "hängt von sich selbst ab"):
            load(self.root, "men")

    def test_many_random_tournaments_finish(self):
        for seed in range(8):
            men = play(self.root, "men", 26, seed)
            places = [r["id"] for r in men.ranking]
            if not men.warnings:  # a rare unresolved tie is reported instead
                self.assertEqual(sorted(places), sorted(men.team_names))
            for phase in ("group", "lower", "knockout"):
                results_path(self.root, "men", phase).write_text("{}")


if __name__ == "__main__":
    unittest.main()

"""Runs the real input.py in a copy of the project, with a local folder as "GitHub"."""

import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from simulate import copy_project, play, random_sets, use_sample_data  # noqa: E402
from tournament import load  # noqa: E402


class Project(unittest.TestCase):
    sample = True

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "copy"
        self.remote = Path(temporary.name) / "remote.git"
        copy_project(self.root)
        if self.sample:
            use_sample_data(self.root)
        self.git("init", "-q", "-b", "main")
        for name, value in (("user.name", "Test"), ("user.email", "test@example.invalid"),
                            ("commit.gpgsign", "false"), ("core.hooksPath", os.devnull)):
            self.git("config", name, value)
        self.git("add", ".")
        self.git("commit", "-q", "-m", "Start")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.remote)], check=True)
        self.git("remote", "add", "origin", str(self.remote))

    def git(self, *arguments):
        return subprocess.run(["git", *arguments], cwd=self.root, check=True,
                              capture_output=True, text=True).stdout.strip()

    def pushed(self, path):
        text = subprocess.run(["git", "--git-dir", str(self.remote), "show", f"main:{path}"],
                              check=True, capture_output=True, text=True, encoding="utf-8").stdout
        return json.loads(text)

    def run_input(self, *lines):
        done = subprocess.run([sys.executable, "input.py"], cwd=self.root, timeout=120,
                              input="\n".join(lines) + "\n", capture_output=True, text=True, encoding="utf-8")
        self.assertEqual((done.returncode, done.stderr), (0, ""), done.stdout)
        return done.stdout

    def results(self, phase="group", key="men"):
        return json.loads((self.root / "results" / key / f"{phase}.json").read_text(encoding="utf-8"))


class Input(Project):
    def test_entry_is_checked_saved_and_pushed(self):
        output = self.run_input("1", "abc", "20:19", "20:15", "vielleicht", "j", "3", "18-20", "j", "q")
        self.assertIn("Bitte so eingeben", output)
        self.assertIn("mindestens 2 Punkte", output)
        self.assertEqual(self.results(), {"M01": {"sets": [[20, 15]], "teams": ["A1", "A2"], "best_of": 1, "points": 20}})
        self.assertEqual(self.pushed("results/men/group.json"), self.results())
        self.assertEqual(self.pushed("results/women/group.json")["W15"]["sets"], [[18, 20]])
        self.assertTrue((self.root / "dist" / "monitor.html").exists())
        self.assertEqual(self.git("status", "--porcelain", "data", "results"), "")

    def test_cancel_unknown_and_played(self):
        output = self.run_input("1", "", "1", "20:15", "n", "o", "M17", "o", "X1", "9",
                                "o", "m02", "20 10", "j", "o", "M02", "q")
        self.assertIn("steht noch nicht fest", output)
        self.assertIn("X1 gibt es nicht", output)
        self.assertIn("Korrekturen bitte in results/men/group.json", output)
        self.assertEqual(list(self.results()), ["M02"])

    def test_offline_entry_syncs_later(self):
        self.run_input("q")
        away = self.remote.with_name("away.git")
        shutil.move(self.remote, away)
        output = self.run_input("1", "20:15", "j", "2", "20:8", "j", "q")
        self.assertIn("noch nicht hochgeladen", output)
        self.assertEqual(sorted(self.results()), ["M01", "M12"])
        shutil.move(away, self.remote)
        self.assertEqual(self.pushed("results/men/group.json"), {})
        self.assertIn("Veröffentlicht", self.run_input("q"))
        self.assertEqual(sorted(self.pushed("results/men/group.json")), ["M01", "M12"])

    def test_hand_edits_are_published_but_broken_files_are_not(self):
        path = self.root / "data" / "men" / "delays.json"
        path.write_text('{"court1": 15, "court2": 0}')
        self.run_input("q")
        self.assertEqual(self.pushed("data/men/delays.json")["court1"], 15)
        path.write_text('{"court1": 20 "court2": 0}')
        output = self.run_input("", "q")
        self.assertIn("data/men/delays.json, Zeile 1", output)
        self.assertEqual(self.pushed("data/men/delays.json")["court1"], 15)

    def test_courts_can_be_set_late_or_early(self):
        output = self.run_input("v", "", "v", "9", "v", "2", "viel", "-10", "v", "1", "+15", "v", "1", "", "q")
        self.assertIn("Feld 9 gibt es nicht", output)
        self.assertIn("Bitte eine Zahl eingeben", output)
        self.assertIn("Feld 2 ist jetzt 10 Minuten vor dem Plan", output)
        self.assertIn("ca. 09:15 (15 Minuten hinter dem Plan)", output)
        self.assertEqual(self.pushed("data/men/delays.json"), {"court1": 15, "court2": -10})
        self.assertEqual(self.pushed("data/women/delays.json"), {"court2": -10, "court3": 0, "court4": 0})

    def test_conversion_shrinks_the_stored_delay(self):
        play(self.root, "men", 21)  # one more match of the men on court 2, then the conversion
        output = self.run_input("v", "2", "20", "2", "15:10", "15:10", "j", "q")
        self.assertIn("Der Umbau holt Zeit auf: Feld 2 ist jetzt 10 Minuten hinter dem Plan", output)
        self.assertEqual([self.pushed(f"data/{key}/delays.json")["court2"] for key in ("men", "women")], [10, 10])

    def test_format_change_keeps_played_matches(self):
        path = self.root / "results" / "men" / "group.json"
        path.write_text('{"M02": {"sets": [[20, 9]]}, "M04": {"forfeit": true, "winner": 1}}')
        self.run_input("1", "20:15", "j", "q")
        self.assertEqual(self.results()["M02"], {"sets": [[20, 9]], "teams": ["B1", "B2"], "best_of": 1, "points": 20})
        settings = self.root / "data" / "men" / "settings.json"
        settings.write_text(settings.read_text().replace('"points": 20', '"points": 15'))
        output = self.run_input("1", "20:15", "15:10", "j", "q")
        self.assertNotIn("Fehler", output)
        self.assertEqual(self.pushed("results/men/group.json")["M03"]["points"], 15)
        self.assertEqual(load(self.root, "men").by_id["M04"]["sets"], [[20, 0]])

    def test_hand_entered_result_warns_when_its_teams_change(self):
        play(self.root, "men", 18)
        semifinal, path = "M20", self.root / "results" / "men" / "knockout.json"
        results = self.results("knockout")
        results[semifinal] = {"sets": [[15, 5], [15, 5]]}
        path.write_text(json.dumps(results))
        self.run_input("q")
        results = self.results("knockout")
        results["M17"]["sets"] = [s[::-1] for s in results["M17"]["sets"]]
        path.write_text(json.dumps(results))
        self.assertIn(f"ACHTUNG: {semifinal}", self.run_input("q"))

    def test_locked_pages_do_not_stop_the_entry(self):
        self.run_input("q")
        shutil.rmtree(self.root / "dist")
        (self.root / "dist").write_text("in the way")  # works on every system, unlike permissions
        output = self.run_input("1", "20:15", "j", "2", "20:8", "j", "q")
        self.assertIn("nicht geschrieben", output)
        self.assertEqual(sorted(self.pushed("results/men/group.json")), ["M01", "M12"])
        (self.root / "dist").unlink()
        self.assertNotIn("nicht geschrieben", self.run_input("q"))

    def test_only_data_and_results_are_committed(self):
        (self.root / "private.txt").write_text("x")
        self.git("add", "private.txt")
        self.run_input("1", "20:15", "j", "q")
        self.assertNotIn("private.txt", self.git("ls-tree", "-r", "--name-only", "HEAD"))

    def test_works_without_git_repository(self):
        # On Windows, read-only files in .git would make rmtree fail, so rename it.
        (self.root / ".git").rename(self.root / "no-git")
        output = self.run_input("1", "20:15", "j", "q")
        self.assertIn("noch kein Git-Repository", output)
        self.assertEqual(list(self.results()), ["M01"])


class FullTournament(Project):
    """First match to final ranking, entered court by court through the menu, with the real data."""
    sample = False

    def test_full_tournament(self):
        rng = random.Random(4)
        lines = []
        matches = [m for key in ("men", "women") for m in load(self.root, key).view]
        for match in sorted(matches, key=lambda m: (m["slot"], m["court"])):
            best_of, target = (1, 20) if match["phase"] == "group" else (3, 15)
            sets = random_sets(rng, best_of, target)
            lines += [str(match["court"]), *(f"{a}:{b}" for a, b in sets), "j"]
        output = self.run_input(*lines, "q")
        for key in ("men", "women"):
            competition = load(self.root, key)
            self.assertEqual(competition.warnings, [], output[-2000:])
            self.assertEqual(competition.stage, "finished")
            self.assertEqual(sorted(r["id"] for r in competition.ranking), sorted(competition.team_names))
        self.assertEqual(len(self.pushed("results/men/knockout.json")), 7)


if __name__ == "__main__":
    unittest.main()

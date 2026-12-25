"""Play a tournament with made-up results in a separate copy of the project.

    python tests/simulate.py FOLDER [MATCHES]

FOLDER must not exist yet. MATCHES limits the number of matches per
competition (default: all 26). Nothing in the real project is changed.
"""

import random
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from build import build, use_utf8  # noqa: E402
from tournament import COMPETITIONS, is_decided, load, read_json, results_path, write_results  # noqa: E402


def copy_project(folder, empty_results=True):
    shutil.copytree(ROOT, folder, ignore=shutil.ignore_patterns(".git", "dist", "__pycache__"))
    if empty_results:
        for key in COMPETITIONS:
            for phase in ("group", "lower", "knockout"):
                write_results(results_path(folder, key, phase), {})


def use_sample_data(folder):
    """Replace data/ with fixed sample data, so that tests do not depend on the real schedule."""
    shutil.rmtree(folder / "data")
    shutil.copytree(ROOT / "tests" / "sample" / "data", folder / "data")


def random_sets(rng, best_of, target):
    sets = []
    while not is_decided(sets, best_of):
        low = rng.randrange(0, target + 3)
        high = target if low <= target - 2 else low + 2
        sets.append([high, low] if rng.random() < 0.5 else [low, high])
    return sets


def play(folder, key, matches, seed=1):
    """Enter results in schedule order, reloading after each one as the real tools do."""
    rng = random.Random(f"{key}{seed}")
    for _ in range(matches):
        competition = load(folder, key)
        match = next((m for m in competition.view if not m["played"]), None)
        if match is None:
            break
        teams = [match["team1"]["id"], match["team2"]["id"]]
        assert None not in teams, f"{match['id']}: teams are not known in schedule order"
        rules = competition.rules[match["phase"]]
        path = results_path(folder, key, match["phase"])
        results = read_json(path, folder)
        results[match["id"]] = {"sets": random_sets(rng, rules["best_of"], rules["points"]),
                                **competition.record(match["id"])}
        write_results(path, results)
    return load(folder, key)


def main():
    use_utf8()
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    folder = Path(sys.argv[1]).resolve()
    matches = int(sys.argv[2]) if len(sys.argv) == 3 else 26
    copy_project(folder)
    for key in COMPETITIONS:
        competition = play(folder, key, matches)
        print(f"{competition.name}: " + ", ".join(
            f"{r['place']}. {r['name'] or 'offen'}" for r in competition.ranking))
    for warning in build(folder):
        print(f"Warnung: {warning}")
    print(f"Seiten: {folder / 'dist'}")


if __name__ == "__main__":
    main()

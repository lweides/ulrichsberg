"""Guided entry of match results on the on-site laptop (texts in German).

Only normal results are entered here. Forfeits, shortened matches and
corrections are made by editing the files in results/, see README.md.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime

from build import ROOT, build, use_utf8
from tournament import (PHASES, DataError, check_set, conversion_minutes, court_schedule, is_decided, load_all,
                        parse_result, read_json, results_path, sets_won, write_results, write_text)

GIT_TIMEOUT = 20  # seconds; a slow network must not block result entry for long


class Cancelled(Exception):
    pass


def ask(prompt):
    return input(prompt).strip()


# --- Git --------------------------------------------------------------------

def git(*arguments):
    """Run git and return (success, output). Never waits for a password."""
    environment = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    # A file instead of a pipe: on Windows a hanging child of git would keep a pipe open past the timeout.
    with tempfile.TemporaryFile() as output:
        try:
            done = subprocess.run(["git", *arguments], cwd=ROOT, env=environment, timeout=GIT_TIMEOUT,
                                  stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT)
        except FileNotFoundError:
            return False, "Git ist nicht installiert."
        except subprocess.TimeoutExpired:
            return False, "Zeitüberschreitung."
        output.seek(0)
        return done.returncode == 0, output.read().decode("utf-8", errors="replace").strip()


def commit_and_push(message):
    """Commit data/ and results/, then push. Every problem leaves the local files untouched."""
    ok, top = git("rev-parse", "--show-toplevel")
    if not ok or not os.path.samefile(top, ROOT):
        print("Lokal gespeichert. Der Ordner ist noch kein Git-Repository, siehe README.")
        return
    ok, output = git("add", "--", "data", "results")
    if ok and not git("diff", "--cached", "--quiet", "--", "data", "results")[0]:
        ok, output = git("commit", "-m", message, "--", "data", "results")
    if not ok:
        print(f"Lokal gespeichert, aber der Commit ist fehlgeschlagen:\n{indent(output)}")
        return
    if not git("remote", "get-url", "origin")[0]:
        print("Lokal gespeichert. Es ist noch kein GitHub-Repository verbunden, siehe README.")
        return
    ok, output = git("push", "-u", "origin", "HEAD")
    if ok:
        print("Veröffentlicht. Die Webseite ist in etwa einer Minute aktuell.")
    else:
        print("Lokal gespeichert, aber noch nicht hochgeladen (kein Internet?).")
        print("Beim nächsten Speichern oder mit [p] wird es erneut versucht. Meldung von Git:")
        print(indent(output))


def indent(text):
    return "\n".join(f"    {line}" for line in text.splitlines()[-4:])


def publish(message):
    """Build the pages, then commit and push. Broken files are never published."""
    try:
        complete_results()
        warnings = build_pages()
    except DataError as error:
        show_problems(error)
        print("Es wurde nichts veröffentlicht.")
        return
    for warning in warnings:
        print(f"Warnung: {warning}")
    commit_and_push(message)


def build_pages():
    """Build the pages. A locked file must not stop result entry or publishing."""
    for attempt in range(4):
        try:
            return build()
        except OSError as error:
            problem = error
            time.sleep(0.5)
    print("Die Seiten auf diesem Laptop konnten nicht geschrieben werden, der Monitor ist nicht aktuell.")
    print(f"Mit [p] erneut versuchen. Meldung: {problem}")
    return []


def complete_results():
    """Add teams and rules to results entered by hand, so later changes elsewhere cannot alter them."""
    for competition in load_all(ROOT):
        for phase in PHASES:
            path = results_path(ROOT, competition.key, phase)
            results = read_json(path, ROOT)
            complete = {mid: {**competition.record(mid), **result} if mid in competition.by_id else result
                        for mid, result in results.items()}
            if complete != results:
                try:
                    write_results(path, complete)
                except OSError as error:
                    print(f"{path.name} konnte nicht ergänzt werden: {error}")


def show_problems(error):
    print("\nFehler in den Dateien:")
    for problem in error.problems:
        print(f"  - {problem}")


# --- Entering a result ------------------------------------------------------

def read_score(prompt):
    """Ask until the input looks like 20:15. Empty input cancels."""
    while True:
        text = ask(prompt)
        if not text:
            raise Cancelled
        found = re.fullmatch(r"(\d{1,3})\s*[:\-\s]\s*(\d{1,3})", text)
        if found:
            return int(found[1]), int(found[2])
        print("  Bitte so eingeben: 20:15 (leer lassen zum Abbrechen).")


def enter_result(competition, match):
    first, second = match["team1"], match["team2"]
    if not (first["id"] and second["id"]):
        print(f"{match['id']} kann noch nicht eingetragen werden: {first['name']} gegen "
              f"{second['name']} steht noch nicht fest.")
        return
    rules = competition.rules[match["phase"]]
    best_of, target = rules["best_of"], rules["points"]
    print(f"\n{match['id']}  {competition.name}, {match['title']}, Feld {match['court']}")
    print(f"  {first['name']}  gegen  {second['name']}")
    print(f"  Best of {best_of}, Satz bis {target}. Leer lassen zum Abbrechen.")

    sets = []
    while not is_decided(sets, best_of):
        a, b = read_score(f"  Satz {len(sets) + 1}  {first['name']} : {second['name']}  = ")
        problem = check_set(a, b, target)
        if problem:
            print(f"  {problem}")
        else:
            sets.append([a, b])

    won = sets_won(sets)
    winner = first if won[0] > won[1] else second
    score = ", ".join(f"{a}:{b}" for a, b in sets)
    print(f"\n  Sieger: {winner['name']}   ({score})")
    while True:
        answer = ask("  Speichern? [j/n] ").lower()
        if answer in ("j", "ja"):
            break
        if answer in ("n", "nein"):
            raise Cancelled

    left = delay_after_conversion(match)
    if save(competition, match, {"sets": sets, **competition.record(match["id"])}):
        if left is not None:
            try:
                write_delay(load_all(ROOT), match["court"], left)
                print(f"Der Umbau holt Zeit auf: Feld {match['court']} ist jetzt {describe_delay(left)}.")
            except (DataError, OSError) as error:
                print(f"  Verspätung nicht angepasst: {error}")
        publish(f"{match['id']}: {score}")
        now = datetime.now()
        try:
            hint = delay_hint(load_all(ROOT), match, now.hour * 60 + now.minute)
        except DataError:  # already shown by publish
            hint = None
        if hint:
            print(hint)


def delay_after_conversion(match):
    """What is left of a delay after the conversion that follows this match, or None if nothing changes."""
    try:
        schedule = court_schedule(load_all(ROOT), match["court"])
    except DataError:  # shown when the result is published
        return None
    position = next(i for i, (_, _, m) in enumerate(schedule) if m["id"] == match["id"])
    if position + 1 == len(schedule):
        return None
    (_, before, _), (_, after, following) = schedule[position:position + 2]
    changed = before is not after and following["delay"] != after.delays.get(match["court"], 0)
    return following["delay"] if changed and not following["played"] else None


def delay_hint(competitions, match, now):
    """Compare the clock (minutes since midnight) with the planned end of the match just played.

    Only a hint: the value is set with [v] or by hand. A break or free round makes up for a
    delay (less the time for a conversion), but does not count as being early. More than two hours means that somebody is
    trying things out.
    """
    court = match["court"]
    using = [c for c in competitions if c.court_matches.get(court)]
    if not using:
        return None
    owner = next(c for c in competitions if match["id"] in c.by_id)
    ended = now - owner.slot_start[match["slot"]] - owner.rules[match["phase"]]["minutes"]
    after = min(using, key=lambda c: c.slot_start[c.court_matches[court][0]["slot"]])
    following = after.court_matches[court][0]
    ready = now + (conversion_minutes(after, following) if after is not owner else 0)
    shift = ended if ended < 0 else max(0, ready - after.slot_start[following["slot"]])
    if abs(shift) > 120 or all(abs(shift - c.delays.get(court, 0)) < 10 for c in using):
        return None
    shift = round(shift / 5) * 5
    return (f"Hinweis: Wenn alle Ergebnisse eingetragen sind: Feld {court} ist {describe_delay(shift)}. "
            f"Bei Bedarf mit [v] {shift} eintragen.")


def describe_delay(minutes):
    if not minutes:
        return "im Plan"
    return f"{abs(minutes)} Minuten {'hinter' if minutes > 0 else 'vor'} dem Plan"


def write_delay(competitions, court, minutes):
    for competition in competitions:
        if court in competition.courts:
            path = ROOT / "data" / competition.key / "delays.json"
            delays = {**read_json(path, ROOT), f"court{court}": minutes}
            write_text(path, json.dumps(delays) + "\n")


def enter_delay(competitions):
    """Set how late (15) or early (-10) a court is, for all competitions that use it."""
    courts = sorted({court for c in competitions for court in c.courts})
    print("\nVerspätung oder Vorsprung, gilt für alle offenen Spiele auf dem Feld (ein Umbau holt Verspätung auf):")
    for court in courts:
        values = {c.delays.get(court, 0) for c in competitions if court in c.courts}
        print(f"  {court}) Feld {court}  {' / '.join(describe_delay(v) for v in sorted(values))}")
    number = ask("Feld (leer = zurück): ")
    if not number:
        raise Cancelled
    if number not in map(str, courts):
        print(f"Feld {number} gibt es nicht.")
        return
    while True:
        text = ask("  Minuten (15 = später, -10 = früher, 0 = im Plan, leer = zurück): ")
        if not text:
            raise Cancelled
        if re.fullmatch(r"[+-]?\d{1,3}", text):
            break
        print("  Bitte eine Zahl eingeben, z. B. 15 oder -10.")
    minutes = int(text)
    try:
        write_delay(competitions, int(number), minutes)
    except (DataError, OSError) as error:
        print(f"  Speichern nicht möglich: {error}")
        return
    publish(f"Feld {number}: {describe_delay(minutes)}")
    print(f"Feld {number} ist jetzt {describe_delay(minutes)}.")


def save(competition, match, result):
    """Add the result to its file, which is read again because it may have been edited by hand."""
    path = results_path(ROOT, competition.key, match["phase"])
    while True:
        try:
            results = read_json(path, ROOT)
            if not isinstance(results, dict):
                raise DataError(f"{path.name}: Die Datei muss mit {{ beginnen und mit }} enden.")
            if match["id"] in results:
                print(f"  {match['id']} wurde inzwischen von Hand eingetragen. Nicht gespeichert.")
                return False
            parse_result(result, competition.rules[match["phase"]])
            results[match["id"]] = result
            write_results(path, results)
            return True
        except (DataError, OSError) as error:
            print(f"  Speichern nicht möglich: {error}")
            ask("  Bitte beheben, dann Enter drücken, um es erneut zu versuchen. ")


def choose_other(competitions):
    number = ask("Spielnummer (z. B. M07, leer = zurück): ").upper()
    if not number:
        return
    for competition in competitions:
        match = competition.by_id.get(number)
        if match and match["played"]:
            print(f"{number} hat schon ein Ergebnis. Korrekturen bitte in "
                  f"results/{competition.key}/{match['phase']}.json, danach [p].")
            return
        if match:
            enter_result(competition, match)
            return
    print(f"{number} gibt es nicht.")


# --- Menu -------------------------------------------------------------------

def show_menu(competitions):
    """Print the next match per court and return {court: (competition, match)}."""
    options = {}
    print("\nNächstes Spiel pro Feld:")
    for court in sorted({court for competition in competitions for court in competition.courts}):
        # A court used by both competitions shows the one that plays there first.
        waiting = [(c, c.court_matches[court][0]) for c in competitions
                   if c.court_matches.get(court) and court not in c.busy_courts]
        if not waiting:
            print(f"  {court}) Feld {court}  alle Spiele beendet")
            continue
        competition, match = options[str(court)] = waiting[0]
        teams = f"{match['team1']['name']} gegen {match['team2']['name']}"
        hint = "" if match["team1"]["id"] and match["team2"]["id"] else "  (wartet auf Teams)"
        delay = match["delay"]
        shift = f" ({describe_delay(delay)})" if delay else ""
        print(f"  {court}) Feld {court}  {match['id']}  {competition.name}, {match['title']}: "
              f"{teams}  ca. {match['time']}{shift}{hint}")
    print("[Feldnummer] Ergebnis eintragen   [o] anderes Spiel   [v] Verspätung/Vorsprung   "
          "[p] veröffentlichen   [q] beenden")
    return options


def run():
    print("Volleyballturnier: Ergebnisse eintragen")
    publish("Dateien aktualisiert")
    while True:
        try:
            competitions = load_all(ROOT)
        except DataError as error:
            show_problems(error)
            if ask("Bitte beheben, dann Enter zum erneuten Prüfen, [q] beenden: ").lower() == "q":
                return
            publish("Dateien aktualisiert")
            continue
        options = show_menu(competitions)
        choice = ask("> ").lower()
        try:
            if choice == "q":
                return
            if choice == "p":
                publish("Dateien aktualisiert")
            elif choice == "o":
                choose_other(competitions)
            elif choice == "v":
                enter_delay(competitions)
            elif choice in options:
                enter_result(*options[choice])
            else:
                print("Bitte eine Feldnummer mit offenem Spiel, o, v, p oder q eingeben.")
        except Cancelled:
            print("Abgebrochen, nichts gespeichert.")


def main():
    use_utf8()
    try:
        run()
    except (EOFError, KeyboardInterrupt):
        print()
    print("Beendet. Alle gespeicherten Ergebnisse liegen in results/.")


if __name__ == "__main__":
    main()

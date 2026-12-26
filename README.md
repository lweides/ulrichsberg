# Volleyballturnier

Spielplan, Ergebnisse und Anzeige für ein eintägiges Turnier mit 9 Herren- und 9 Damenteams auf 3 Feldern.

- `dist/monitor.html`: Anzeige für den Monitor in der Halle
- `dist/index.html`: Seite für das Handy, auch über GitHub Pages erreichbar
- `dist/druck.html`: zum Ausdrucken: Spielplan, ein Spielzettel pro Spiel, Spickzettel für die Turnierleitung, Aushang mit QR-Code

Alle Dateien werden **nur auf dem Turnier-Laptop** geändert, nie auf GitHub.

## Einrichten

1. **Python** 3.10 oder neuer installieren: <https://www.python.org/downloads/>. Unter Windows im Installer „Add python.exe to PATH“ ankreuzen.
2. **Git** installieren: unter Windows von <https://git-scm.com/download/win> (Voreinstellungen passen), am Mac im Terminal `xcode-select --install`.
3. **Name für Git** festlegen. Name und E-Mail sind im öffentlichen Repository sichtbar. GitHub bietet unter *Settings → Emails* eine anonyme `noreply`-Adresse an.
   ```
   git config --global user.name "Turnierleitung"
   git config --global user.email "DEINE-NOREPLY-ADRESSE"
   ```
4. **Repository** auf GitHub anlegen: öffentlich und leer, ohne README. Dann in diesem Ordner:
   ```
   git init -b main
   git add .
   git commit -m "Start"
   git remote add origin https://github.com/NAME/REPOSITORY.git
   ```
   Liegt das Repository schon auf GitHub, genügt auf einem weiteren Laptop `git clone https://github.com/NAME/REPOSITORY.git`.
5. **Pages** auf GitHub einschalten: *Settings → Pages → Source: GitHub Actions*.
6. **Anmelden** und hochladen: `git push -u origin main`.
   - Windows: Es öffnet sich der Browser zur Anmeldung.
   - Mac: am einfachsten GitHub CLI von <https://cli.github.com> installieren, vorher einmal `gh auth login` ausführen und die Frage nach der Git-Anmeldung mit Ja beantworten.

   Das Skript fragt nie nach einem Passwort. Dieser erste Push muss deshalb einmal von Hand klappen.
7. **QR-Code** zur Adresse der Seite (`https://NAME.github.io/REPOSITORY/`) ausdrucken und aufhängen. Für dieses Repository liegt er fertig in `assets/qr.svg`; bei einer anderen Adresse einen neuen erzeugen und diese Datei ersetzen. Der Aushang in `dist/druck.html` verwendet sie.

## Vor dem Turnier

Für Herren (`data/men/`) und Damen (`data/women/`) gibt es jeweils eigene Dateien:

| Datei | Inhalt |
|---|---|
| `teams.json` | Teamnamen in Gruppe A und B, jeweils mit fester Kennung (`A1`, `B3`). Nur Teamnamen, keine Personen. Optional mit Kurzname, siehe unten. |
| `settings.json` | Beginn, Felder, Sätze (`best_of`), Punkte und geplante Minuten pro Phase, Pausen |
| `schedule.json` | Spielplan, eine Zeile pro Spiel |
| `delays.json` | Minuten pro Feld: Verspätung, oder mit Minus früherer Beginn |
| `lots.json` | Reihenfolge nach einem Losentscheid |

In `data/site.json` steht bei `court_notes` ein Hinweis zu einem Feld, der auf den Seiten daneben erscheint, z. B. `{"3": "andere Halle"}`. Mit `"date": "2027-06-19"` (Tag des Turniers) steht vor diesem Tag bei keinem Spiel „Aktuell“.

Alles in `data/` und `results/` wird öffentlich hochgeladen. Dort keine anderen Dateien ablegen, z. B. Kontaktlisten.

Passt ein langer Teamname nicht in die Spielliste am Monitor (dort steht dann „…“), statt des Namens einen Kurznamen dazuschreiben. Er wird überall verwendet, wo wenig Platz ist (Spielliste am Monitor, Turnierbaum, gedruckter Spielplan), sonst der volle Name:

```json
"A": {
  "A1": {"name": "Sportunion Aigen-Schlägl", "short": "SU Aigen"},
  "A2": "Block Party"
}
```

Spielplan und Ergebnisse beziehen sich nur auf die Kennung. Namen lassen sich jederzeit ändern, die Reihenfolge der Zeilen ist egal. Kennungen nach dem ersten Ergebnis nicht mehr vertauschen.

Nach jeder Änderung `python3 build.py` (Windows: `py build.py`) starten. Das Skript meldet Tippfehler mit Datei und Zeile und warnt, wenn ein Team doppelt eingeteilt ist.

Ein ganzes Turnier mit erfundenen Ergebnissen lässt sich in einer Kopie ausprobieren. Der Ordner darf noch nicht existieren, die Zahl begrenzt die Spiele pro Bewerb:

```
python3 tests/simulate.py ../probe 17
```

## Am Turniertag

1. `start-windows.bat` oder `start-mac.command` doppelklicken und das Fenster offen lassen. Blockiert der Mac den ersten Start, ihn unter *Systemeinstellungen → Datenschutz & Sicherheit* erlauben.
2. `dist/monitor.html` am Monitor im Browser öffnen, Vollbild mit F11 (Mac: Ctrl+Cmd+F). Die Seite lädt sich alle 15 Sekunden neu und zeigt immer die laufende Phase. Mit den Knöpfen oben lässt sich eine andere ansehen, z. B. die Tabellen der Gruppenphase. Ein zweiter Klick auf denselben Knopf führt zurück zur laufenden Phase.
3. Nach jedem Spiel die Feldnummer eingeben, dann das Ergebnis Satz für Satz, z. B. `20:15`. Leere Eingabe bricht ab.

**Ohne Internet** geht alles weiter: Ergebnisse werden lokal gespeichert, der Monitor bleibt aktuell. Hochgeladen wird beim nächsten Speichern, beim nächsten Start oder mit `p`.

**Nach Änderungen von Hand** im Skript `p` eingeben. Fehlerhafte Dateien werden gemeldet und nicht veröffentlicht.

### Ausdrucken

Am Vortag `dist/druck.html` öffnen und drucken (A4). Oben lässt sich auswählen, was gedruckt wird. In den Spielzetteln der Finalrunde sind die Teams noch leer und werden von Hand eingetragen. Oder nach der Gruppenphase neu drucken.

### Verspätung und früherer Beginn

Ist ein Spiel früher aus, darf das nächste auf dem Feld gleich beginnen, sobald beide Teams und das Schiedsgericht da sind. Die Zeiten auf den Seiten verschieben sich nicht von selbst. Dazu im Skript `v` eingeben, dann das Feld und die Minuten:

- `15`: das Feld ist 15 Minuten hinter dem Plan
- `-10`: das Feld ist 10 Minuten vor dem Plan
- `0`: wieder im Plan

Der Wert gilt für alle offenen Spiele auf dem Feld, auch nach der Mittagspause, und ersetzt den vorigen. Liegt ein Feld mindestens 10 Minuten anders als eingetragen, schlägt das Skript nach dem Speichern eines Ergebnisses einen Wert vor.

Gespeichert wird in `data/men/delays.json` und `data/women/delays.json`, z. B. `{ "court1": 0, "court2": -10 }`. Bei Feld 2, das beide nutzen, trägt das Skript den Wert in beiden Dateien ein. Bleibt zu wenig Zeit für den Umbau, erscheint eine Warnung.

Ist ein Feld später oder früher dran, steht das auf den Seiten bei allen kommenden Spielen, z. B. „5 Min. später“.

### Umbau von Feld 2

Feld 2 wird zweimal umgebaut: in der Gruppenphase auf Damen (`data/women/settings.json`) und in der Finalrunde zurück auf Herren (`data/men/settings.json`). Der Umbau steht dort bei `breaks`, mit `"court": 2`. Er dauert höchstens 10 Minuten. Der Rest der freien Runde holt Verspätung auf: Bei 20 Minuten Verspätung in der Gruppenphase beginnen die Spiele nach dem Umbau nur 5 Minuten später. Sobald das letzte Spiel vor dem Umbau eingetragen ist, trägt das Skript den Rest als neuen Wert ein. (Wird dieses Ergebnis von Hand in die Datei geschrieben, den Wert mit `v` selbst anpassen.) So eine Pause wird nur angezeigt und verschiebt keine Spiele. Im Spielplan muss dafür auf diesem Feld eine Runde frei sein.

### Spiel verschieben

In `schedule.json` in der Zeile des Spiels `slot` (Reihenfolge) und `court` (Feld) ändern. Nummer, Paarung und Ergebnis bleiben, die Zeiten werden neu berechnet. Das Schiedsgericht steht in derselben Zeile bei `referee`.

Teams werden so angegeben: `team A1` (Kennung in `teams.json`), `rank A1` (Erster der Gruppe A), `winner M17`, `loser M17`. Beim Schiedsgericht geht auch ein Team aus dem anderen Bewerb, mit `men` oder `women` davor: `women rank A3`, `men loser M17`.

### Kürzer spielen bei Zeitnot

In `settings.json` bei der Phase `points` oder `best_of` ändern, dann `p` eingeben. Das gilt für alle noch offenen Spiele. Schon eingetragene Ergebnisse behalten ihre Regeln. Ergebnisse von Hand vorher mit `p` übernehmen.

### Ergebnis korrigieren, Wertung, Abbruch

Dateien vor jeder Änderung neu öffnen und danach schließen: Ein altes Fenster überschreibt sonst Ergebnisse, die inzwischen eingetragen wurden.

Diese Fälle werden direkt in den Dateien eingetragen: `results/men/` oder `results/women/`, je nach Phase `group.json`, `lower.json` oder `knockout.json`. Pro Spiel eine Zeile, zwischen den Zeilen ein Komma:

```json
{
  "M01": {"sets": [[20, 15]]},
  "M02": {"forfeit": true, "winner": 2},
  "M03": {"sets": [[12, 9]], "shortened": true, "winner": 1}
}
```

- **Korrektur:** die Punkte bei `sets` ändern. Zeile löschen = Spiel ist wieder offen.
- **Nicht angetreten:** `forfeit`. Das Ergebnis (z. B. 0:20) wird automatisch gesetzt.
- **Verkürzt oder abgebrochen:** `shortened` mit dem Stand der Sätze.
- `winner` ist 1 für das erste und 2 für das zweite Team laut Spielplan.
- `teams`, `best_of` und `points` ergänzt das Skript selbst, auch bei Einträgen von Hand: wer tatsächlich gespielt hat und nach welchen Regeln. Nicht ändern.

Beginnt eine Warnung mit **ACHTUNG**, hat eine Korrektur die Paarung eines schon gespielten Spiels verändert. Dann dieses Ergebnis prüfen. Es zählt sonst für die neue Paarung.

Fällt ein Team ganz aus, seine offenen Spiele mit `forfeit` werten.

### Gleichstand

Reihung: Siege, Balldifferenz, direktes Duell, Los. Muss gelost werden, erscheint eine Warnung, und die betroffenen Plätze bleiben offen. Dann alle gleichauf liegenden Teams in der gelosten Reihenfolge in `lots.json` eintragen:

```json
{ "A": ["Herren 3", "Herren 1"], "B": [], "lower": [] }
```

## Für Entwickler

- `tournament.py`: Regeln und Berechnung, `build.py`: Seiten bauen, `input.py`: Eingabe
- Tests: `python3 -m unittest discover tests`
- Nach Änderungen an `templates/` das CSS mit der [Tailwind Standalone CLI](https://github.com/tailwindlabs/tailwindcss/releases) neu erzeugen: `tailwindcss -i templates/style.css -o assets/style.css --minify`

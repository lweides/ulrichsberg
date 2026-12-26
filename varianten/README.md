# Spielplan-Varianten

Vergleich zum Anschauen und Ausdrucken: `vergleich.html`. Derzeit eingestellt ist der Plan mit 3 Feldern und gemischten Schiedsgerichten (siehe unten). Die Pläne mit 4 Feldern liegen weiter bereit.

Gruppenphase:

- `8-gruppen`: 8 Runden, jede Gruppe auf ihrem Feld (nur zwei Spiele der Gruppe B wechseln)
- `9-gruppen`: 9 Runden, jede Gruppe auf ihrem Feld, alles danach 25 Minuten später

Finalrunde (entschieden): `final-4`. Die erste Partie der unteren Gruppe der Damen ist vor dem Umbau, die letzte vor den Finalen, das Spiel um Platz 3 der Damen läuft parallel zum Finale.

Herren pfeifen nur Herren und Damen nur Damen (Ausnahme: der Plan mit gemischten Schiedsgerichten), und kein Team wird direkt nach einem Einsatz auf einem anderen Feld gebraucht.

Derzeit liegt in `data/` (und damit auf der Webseite) der Plan `3-felder_zwei-umbauten_gemischte-schiris`.

Umstellen, solange noch keine Ergebnisse eingetragen sind (im Projektordner, Name des Plans anpassen):

    cp -R varianten/9-gruppen_final-4/data/. data/

Das ersetzt `schedule.json` und `settings.json` für Herren und Damen. Wurden Beginn, Spieldauer oder Pausen in `data/` inzwischen geändert, diese Werte danach wieder eintragen.

## Vorschläge mit 3 Feldern

Vergleich: `vergleich-3-felder-zwei-umbauten.html`. Feld 4 entfällt, das Format bleibt gleich.

- `3-felder_zwei-umbauten`: Feld 2 wird zweimal umgebaut (25 und 45 Minuten Zeit), alle Spiele gleich lang für Herren und Damen, beide Gruppenphasen enden um 13:35, danach 15 Minuten Pause, Ende ca. 19:05
- `3-felder_zwei-umbauten_gemischte-schiris`: gleiche Spiele und Zeiten, aber Herren pfeifen auch Damen und umgekehrt (10 von 32 Gruppenspielen, 9 von 20 Finalrundenspielen). Kein Team pfeift direkt vor einem eigenen Spiel oder zweimal hintereinander. Vergleich: `vergleich-3-felder-gemischte-schiris.html`

Umstellen wie oben mit dem Namen des Plans. Diese Pläne ersetzen auch `data/women/delays.json`, weil es Feld 4 nicht mehr gibt. Beim Wechsel zurück auf 4 Felder dort `"court4": 0` ergänzen und in `data/site.json` den Hinweis `"court_notes": {"4": "andere Halle"}`.

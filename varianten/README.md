# Spielplan-Varianten

Vergleich zum Anschauen und Ausdrucken: `vergleich.html`. Offen ist nur noch die Gruppenphase (8 oder 9 Runden), beide Pläne liegen fertig bereit.

Gruppenphase:

- `8-gruppen`: 8 Runden, jede Gruppe auf ihrem Feld (nur zwei Spiele der Gruppe B wechseln)
- `9-gruppen`: 9 Runden, jede Gruppe auf ihrem Feld, alles danach 25 Minuten später

Finalrunde (entschieden): `final-4`. Die erste Partie der unteren Gruppe der Damen ist vor dem Umbau, die letzte vor den Finalen, das Spiel um Platz 3 der Damen läuft parallel zum Finale.

In allen Plänen pfeifen Herren nur Herren und Damen nur Damen, und kein Team wird direkt nach einem Einsatz auf einem anderen Feld gebraucht.

Derzeit liegt in `data/` (und damit auf der Webseite) der Plan `8-gruppen_final-4`.

Umstellen, solange noch keine Ergebnisse eingetragen sind (im Projektordner, Name des Plans anpassen):

    cp -R varianten/9-gruppen_final-4/data/. data/

Das ersetzt `schedule.json` und `settings.json` für Herren und Damen. Wurden Beginn, Spieldauer oder Pausen in `data/` inzwischen geändert, diese Werte danach wieder eintragen.

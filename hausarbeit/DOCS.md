# Hausarbeit

Nach dem Start erscheint die App in der Seitenleiste. Wer sie öffnet, wird über sein Home-Assistant-Konto erkannt.

Alle, die mitmachen, öffnen die App einmal mit dem eigenen Benutzer. Danach stehen sie unter „Wer?“ zur Auswahl.

## Abhaken

- **Haken antippen:** Die Aufgabe gilt als jetzt von dir erledigt. „Rückgängig“ erscheint für einige Sekunden.
- **Aufgabe antippen:** Hier trägst du etwas nach, wählst mehrere Personen oder änderst Dauer und Notiz. Auch das Bearbeiten der Aufgabe liegt hier.
- **Balken:** Frisch erledigt ist er voll, am Fälligkeitstag leer.
- **Verlauf:** Jeden Eintrag kannst du ändern, löschen und wieder zurückholen.

Eine Aufgabe ist wieder fällig, wenn seit der letzten Erledigung so viele Tage vergangen sind, wie der Rhythmus vorgibt. Neue Aufgaben sind sofort fällig.

## Räume

Bei jeder Aufgabe wählst du einen Raum aus Home Assistant oder einen eigenen Bereich, etwa „Wäsche“. Oben in der Liste filterst du danach.

- Neue und umbenannte Räume übernimmt die App nach spätestens fünf Minuten.
- Heißt ein eigener Bereich genauso wie ein Raum, verbindet die App beide.
- Löschst du einen Raum in Home Assistant, bleibt sein Name in der App als eigener Bereich stehen.

## Konfiguration

| Option | Standard | Bedeutung |
|---|---|---|
| `log_level` | `info` | Ausführlichkeit des Protokolls |

## Daten

Alle Daten liegen in `/data/hausarbeit.db` und sind Teil der Home-Assistant-Backups. Für ein Backup hält Home Assistant die App kurz an. Bevor ein Update die Datenbank umbaut, legt die App daneben eine Sicherung an.

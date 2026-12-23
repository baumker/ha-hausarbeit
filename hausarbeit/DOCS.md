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

- Neue und umbenannte Räume übernimmt die App von selbst.
- Heißt ein eigener Bereich genauso wie ein Raum, verbindet die App beide.
- Löschst du einen Raum in Home Assistant, bleibt sein Name in der App als eigener Bereich stehen.

## Erinnerungen

Unter ⚙ stellst du die Uhrzeit ein und wählst für jede Person ihr Handy. Zur Auswahl stehen alle, die die App schon einmal geöffnet haben. Auf dem Handy muss die Companion-App von Home Assistant angemeldet sein und Mitteilungen senden dürfen. „Testen“ schickt eine Nachricht mit einem Knopf. Tippst du ihn an, meldet sich die App noch einmal, dann funktioniert auch der Rückweg.

- Für die drei Aufgaben, die am längsten fällig sind, kommt je eine Nachricht mit „Erledigt“-Knopf. Weitere stehen in einer Sammelnachricht.
- Wer unterwegs ist, bekommt die Erinnerung, sobald er am selben Tag nach Hause kommt. Dafür braucht die Person in Home Assistant eine Ortung. Ohne Ortung kommt die Nachricht immer zur eingestellten Uhrzeit.
- Der Knopf braucht unterwegs eine Verbindung zu Home Assistant, zum Beispiel über Tailscale.
- Tippen zwei Leute auf denselben Knopf, zählt nur der erste.

## Konfiguration

| Option | Standard | Bedeutung |
|---|---|---|
| `log_level` | `info` | Ausführlichkeit des Protokolls |

## Daten

Alle Daten liegen in `/data/hausarbeit.db` und sind Teil der Home-Assistant-Backups. Für ein Backup hält Home Assistant die App kurz an. Bevor ein Update die Datenbank umbaut, legt die App daneben eine Sicherung an.

# Hausarbeit

Nach dem Start erscheint die App in der Seitenleiste. Wer sie öffnet, wird über sein Home-Assistant-Konto erkannt.

Alle, die mitmachen, öffnen die App einmal mit dem eigenen Benutzer. Danach stehen sie unter „Wer?“ zur Auswahl.

## Abhaken

- **Haken antippen:** Die Aufgabe gilt als jetzt von dir erledigt. „Rückgängig“ erscheint für einige Sekunden.
- **Aufgabe antippen:** Hier trägst du etwas nach, wählst mehrere Personen oder änderst Dauer und Notiz. Auch das Bearbeiten der Aufgabe liegt hier.
- **Balken:** Frisch erledigt ist er voll, am Fälligkeitstag leer.
- **Verlauf:** Jeden Eintrag kannst du ändern, löschen und wieder zurückholen.

Eine Aufgabe ist wieder fällig, wenn seit der letzten Erledigung so viele Tage vergangen sind, wie der Rhythmus vorgibt. Neue Aufgaben sind sofort fällig.

## Startset

Das Startset enthält übliche Aufgaben in vier Paketen. Vor dem Übernehmen wählst du ganze Pakete oder einzelne Aufgaben aus. Später erreichst du es über **+ Aufgabe → Aus dem Startset wählen**.

- Die App setzt passende Räume aus Home Assistant ein. Findet sie keinen, bleibt die Aufgabe ohne Raum.
- Die ersten Termine verteilt sie über den Rhythmus, damit nicht alles am ersten Tag dran ist. Hast du etwas gerade erst gemacht, hake es einfach ab.

## Saison

Manche Aufgaben gibt es nur in bestimmten Monaten, etwa Rasen mähen von April bis Oktober. Beim Bearbeiten einer Aufgabe stellst du den ersten und den letzten Monat ein, auch über den Jahreswechsel. Außerhalb der Saison steht die Aufgabe unten unter „Gerade keine Saison“, ist nicht fällig und erinnert nicht. Zu Beginn der nächsten Saison ist sie wieder dran.

## Räume

Bei jeder Aufgabe wählst du einen oder mehrere Räume aus Home Assistant oder eigene Bereiche, etwa „Wäsche“. Oben in der Liste filterst du danach. Eine Aufgabe mit mehreren Räumen erscheint bei jedem davon, und einmal abhaken gilt für alle.

- Neue und umbenannte Räume übernimmt die App von selbst.
- Heißt ein eigener Bereich genauso wie ein Raum, verbindet die App beide.
- Löschst du einen Raum in Home Assistant, bleibt sein Name in der App als eigener Bereich stehen.

## Erinnerungen

Unter ⚙ stellst du die Uhrzeit ein und wählst für jede Person ihr Handy. Zur Auswahl stehen alle, die die App schon einmal geöffnet haben. Auf dem Handy muss die Companion-App von Home Assistant angemeldet sein und Mitteilungen senden dürfen. „Testen“ schickt eine Nachricht mit einem Knopf. Tippst du ihn an, meldet sich die App noch einmal, dann funktioniert auch der Rückweg.

- Für die drei Aufgaben, die am längsten fällig sind, kommt je eine Nachricht mit „Erledigt“-Knopf. Weitere stehen in einer Sammelnachricht.
- Wer unterwegs ist, bekommt die Erinnerung, sobald er am selben Tag nach Hause kommt. Dafür braucht die Person in Home Assistant eine Ortung. Ohne Ortung kommt die Nachricht immer zur eingestellten Uhrzeit.
- Der Knopf braucht unterwegs eine Verbindung zu Home Assistant, zum Beispiel über Tailscale.
- Tippen zwei Leute auf denselben Knopf, zählt nur der erste.
- Kommt keine Testnachricht an, steht der Grund unter dem Knopf „Testen“ oder im Protokoll von Home Assistant. Die Companion-App ohne Google-Dienste, etwa aus F-Droid, braucht in ihren Einstellungen die dauerhafte Verbindung (Persistent connection) auf „Immer“.

## Level

- **Punkte:** Eine Minute Aufwand gibt einen Punkt. Es zählt der Aufwand, der bei der Aufgabe steht, nicht die eingetragene Dauer. Wer etwas zusammen macht, teilt sich die Punkte.
- **Stufen:** Jedes Level kostet 100 Punkte mehr als das vorige. Alle zwei Level gibt es eine neue Figur. Punkte verfallen nicht.
- **Rangliste:** Sie startet jeden Monat neu. Wer vorne liegt, bekommt am Monatsende einen Pokal, bei Gleichstand alle Ersten. Die ewige Liste zählt alles.
- **Aktivität und Wochentage:** Sie zeigen die eingetragenen Minuten der letzten 26 Wochen.

Die Figuren und der Pokal sind schon dabei. Unter „Eigene Bilder“ kannst du sie durch andere ersetzen und auch wieder zurückwechseln. Wählst du mehrere auf einmal, bestimmt die Nummer im Dateinamen den Platz, etwa `04.png`, und `pokal.png` ist der Pokal. Größere Bilder verkleinert die App auf 256 × 256 Pixel. Die Bilder bleiben auf deinem Home Assistant.

## Dashboard-Karten

Unter ⚙ tippst du auf **Karten einrichten** und lädst danach Home Assistant einmal neu. Auf dem Handy schließt du dafür die Companion-App und öffnest sie wieder. Die Karten stehen dann im Dashboard unter **Karte hinzufügen**. Dafür braucht es Home Assistant ab Version 2026.11.

| Karte | Zeigt | Einstellungen |
|---|---|---|
| Aufgaben | was dran ist, mit Haken und „Rückgängig“ | ein Raum, Vorschau in Tagen, beim Abhaken fragen, wer es war |
| Level | Figur, Punkte und Fortschritt | eine feste Person statt der angemeldeten |
| Rangliste | dieser Monat, ewige Liste und frühere Monate | welche Liste zuerst erscheint |
| Aktivität | Heatmap der letzten 26 Wochen | keine |

- **Wer hat abgehakt?** Die Karte schreibt die Aufgabe dem Konto gut, das in Home Assistant angemeldet ist. Hat dieses Konto die App noch nie geöffnet, etwa das eines Tablets an der Wand, fragt die Karte nach der Person. Das Konto taucht dadurch nicht in der Rangliste auf.
- **Aktualisierung:** Nach dem Abhaken sofort, sonst jede Minute.
- **Technik:** Der Knopf trägt in Home Assistant eine Ressource für Dashboards ein. Sie lädt die Karten aus der App, darum passen sie immer zur installierten Version. Verwaltest du Ressourcen in der `configuration.yaml`, geht das Einrichten nicht.
- **Vor dem Deinstallieren** der App tippst du auf **Karten entfernen**.

## Sensor

`sensor.hausarbeit_faellig` zeigt, wie viele Aufgaben heute dran oder überfällig sind. Im Attribut `aufgaben` stehen ihre Namen. Du kannst ihn in Dashboards und Automationen verwenden. Nach einem Neustart von Home Assistant ist er nach spätestens einer Minute wieder da.

## Konfiguration

| Option | Standard | Bedeutung |
|---|---|---|
| `log_level` | `info` | Ausführlichkeit des Protokolls |

## Daten

Alle Daten liegen in `/data/hausarbeit.db` und sind Teil der Home-Assistant-Backups. Für ein Backup hält Home Assistant die App kurz an. Bevor ein Update die Datenbank umbaut, legt die App daneben eine Sicherung an.

Unter ⚙ kannst du alles als eine Datei exportieren und wieder importieren, samt Bildern. Ein Import ersetzt alle Daten. Den Stand davor sichert die App, und du kannst ihn in den Einstellungen herunterladen und wieder importieren. Bewahre Exporte sicher auf, denn sie enthalten Namen und den ganzen Verlauf.

# Hausarbeit

Nach dem Start erscheint die App in der Seitenleiste. Wer sie öffnet, wird über sein Home-Assistant-Konto erkannt.

Alle, die mitmachen, öffnen die App einmal mit dem eigenen Benutzer. Danach stehen sie unter „Wer?“ zur Auswahl.

## Abhaken

- **Haken antippen:** Die Aufgabe gilt als jetzt von dir erledigt. „Rückgängig“ erscheint für einige Sekunden.
- **Feuerwerk und Vibration:** Beides kommt bei jedem Abhaken in der App, vibrieren können nur Android-Handys. Sind am Gerät Animationen abgeschaltet, bleibt es bei der Vibration.
- **Aufgabe antippen:** Hier trägst du etwas nach, wählst mehrere Personen oder änderst Dauer und Notiz. Auch das Bearbeiten der Aufgabe liegt hier.
- **Balken:** Frisch erledigt ist er voll, am Fälligkeitstag leer.
- **Verlauf:** Jeden Eintrag kannst du ändern, löschen und wieder zurückholen.

## Turnus

Bei jeder Aufgabe wählst du unter „Wie oft?“, wann sie dran ist:

| Auswahl | Beispiel | Fällig |
|---|---|---|
| An festen Wochentagen | jeden Montag, alle 2 Wochen am Di und Fr | an diesen Tagen, alle 1 bis 12 Wochen |
| An einem festen Tag im Monat | jeden Monat am 1., alle 3 Monate am letzten Tag | an diesem Tag, alle 1 bis 12 Monate |
| Einige Tage nach dem letzten Mal | alle 2 Wochen | so viele Tage nach dem letzten Abhaken, neue Aufgaben sofort |
| Bei Bedarf | | nie |

Für feste Tage gilt:

- **Nicht geschafft:** Die Aufgabe bleibt fällig, bis jemand sie abhakt. Einmal abhaken holt alles Verpasste nach.
- **Zu spät abgehakt:** Der nächste Termin bleibt, wo er ist.
- **Früher abgehakt:** Das gilt schon für den nächsten Termin, wenn er näher liegt als der letzte. Machst du die Montagsaufgabe am Samstag, ist sie am Montag nicht noch einmal dran.
- **Kurze Monate:** Gibt es den 29., 30. oder 31. nicht, gilt der letzte Tag des Monats.
- **Alle paar Wochen oder Monate:** Unter „Nächstes Mal“ wählst du, mit welchem Termin es losgeht.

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

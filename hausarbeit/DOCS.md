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

| Auswahl | Du wählst | Fällig |
|---|---|---|
| Jede Woche | einen oder mehrere Wochentage | jede Woche an diesen Tagen |
| Jeden Monat | einen Tag oder den letzten | jeden Monat an diesem Tag |
| Jedes Jahr | Tag und Monat | jedes Jahr an diesem Tag |
| Alle X Tage | die Anzahl der Tage und den ersten Tag | zuerst am gewählten Tag, danach so viele Tage nach dem letzten Abhaken |

Für „Jede Woche“, „Jeden Monat“ und „Jedes Jahr“ gilt:

- **Nicht geschafft:** Die Aufgabe bleibt fällig, bis jemand sie abhakt. Einmal abhaken holt alles Verpasste nach.
- **Zu spät abgehakt:** Der nächste Termin bleibt, wo er ist.
- **Früher abgehakt:** Das gilt schon für den nächsten Termin, wenn er näher liegt als der letzte. Machst du die Montagsaufgabe am Samstag, ist sie am Montag nicht noch einmal dran.
- **Kurze Monate:** Gibt es den gewählten Tag nicht, gilt der letzte Tag des Monats.

Aufgaben aus früheren Versionen können einen Turnus haben, der nicht mehr zur Auswahl steht, etwa „Alle 2 Wochen am Dienstag“ oder „Alle 3 Monate am 1.“. Auch „Schnee räumen“ aus dem Startset ist nur bei Bedarf dran. Solche Aufgaben laufen unverändert weiter. Beim Bearbeiten steht ihr Turnus als „Wie bisher“ da, bis du etwas anderes wählst.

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
- **Monat und Jahr:** Beide zählen dieselben Punkte, haben aber eigene Level, Figuren und Pokale. Oben schaltest du zwischen ihnen um. Der Monat startet an jedem Ersten neu, das Jahr am 1. Januar.
- **Stufen:** Jedes Level kostet im Monat 5 Punkte mehr als das vorige, im Jahr 50. Die höchste Figur gibt es im Monat ab 855 Punkten, im Jahr ab 8.550. Alle zwei Level gibt es eine neue Figur. Einmal freigeschaltete Figuren bleiben in deiner Sammlung.
- **Rangliste:** Wer am Ende des Monats oder Jahres vorne liegt, bekommt einen Pokal, bei Gleichstand alle Ersten. Frühere Monate und Jahre stehen unter der Liste.
- **Verlauf:** In der Jahresansicht siehst du die Punkte Monat für Monat. Tippst du auf einen Monat, erscheint der Stand von damals mit der passenden Figur.
- **Aktivität und Wochentage:** Sie zeigen die eingetragenen Minuten der letzten 26 Wochen.

### Achievements

Tippe unter „Level“ auf ein Achievement, dann siehst du, was dafür fehlt. Es zählt nur, was du erledigt hast, auch rückwirkend. Welche Aufgaben ihr angelegt habt und ob sie aus dem Startset stammen, ist egal.

| Achievement | Dafür brauchst du |
|---|---|
| Erster Hüpfer | die erste erledigte Aufgabe |
| Fleißiger Frosch | 10, 50 oder 250 Aufgaben |
| Dranbleiber | 4, 12 oder 26 Wochen in Folge jede Woche etwas |
| Zeitopfer | 5, 25 oder 100 Stunden, zusammen Erledigtes wird geteilt |
| Zimmerreise | 2, 4 oder 6 Räume. Es zählen Aufgaben, die zu genau einem Raum gehören |
| Alleskönner | 5, 10 oder 20 verschiedene Aufgaben |
| Teichgemeinschaft | 5, 20 oder 50 Mal etwas zusammen erledigt |
| Pokalsammler | 1, 3 oder 6 Pokale für einen Monat |
| Putzanfall | 3 Aufgaben an einem Tag |
| Endgegner | 1 Stunde an einer Aufgabe |
| Frühquappe | etwas zwischen 4 und 7 Uhr |
| Nachtfrosch | etwas zwischen 22 und 4 Uhr |

Außerdem gibt es geheime Achievements. Sie erscheinen erst, wenn du sie entdeckt hast. Löschst du Einträge im Verlauf, kann ein Achievement wieder verschwinden.

### Eigene Bilder

Die Figuren und Pokale sind schon dabei. Unter „Eigene Bilder“ kannst du die Bilder für den gewählten Zeitraum durch andere ersetzen und auch wieder zurückwechseln. Wählst du mehrere auf einmal, bestimmt die Nummer im Dateinamen den Platz, etwa `04.png`, und `pokal.png` ist der Pokal. Größere Bilder verkleinert die App auf 256 × 256 Pixel. Die Bilder bleiben auf deinem Home Assistant.

## Dashboard-Karten

Unter ⚙ tippst du auf **Karten einrichten** und lädst danach Home Assistant einmal neu. Auf dem Handy schließt du dafür die Companion-App und öffnest sie wieder. Die Karten stehen dann im Dashboard unter **Karte hinzufügen**. Dafür braucht es Home Assistant ab Version 2026.11.

| Karte | Zeigt | Einstellungen |
|---|---|---|
| Aufgaben | was dran ist, mit Haken und „Rückgängig“ | ein Raum, Vorschau in Tagen, beim Abhaken fragen, wer es war |
| Level | Figur, Punkte und Fortschritt | eine feste Person statt der angemeldeten, Monat oder Jahr |
| Rangliste | dieser Monat, dieses Jahr und frühere | welche Liste zuerst erscheint |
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

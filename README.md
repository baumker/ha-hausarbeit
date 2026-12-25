# Hausarbeit

<img src="hausarbeit/logo.png" width="230" alt="Logo: Pixelfrosch als Haus mit rotem Dach und weißem Haken">

Eine App für Home Assistant, mit der sich ein Haushalt die Hausarbeit teilt. Ihr hakt ab, was erledigt ist, bekommt fällige Aufgaben aufs Handy und steigt mit Punkten jeden Monat von der Staubquappe zur Haushaltslegende auf.

<p>
<img src="docs/aufgaben.png" width="205" alt="Aufgabenliste mit fälligen Aufgaben, Raumfilter und Haken zum Abhaken">
<img src="docs/level.png" width="205" alt="Level mit Pixelfrosch, Fortschritt und Rangliste des Monats">
<img src="docs/jahr.png" width="205" alt="Jahresansicht mit Punkten Monat für Monat und dem Stand im gewählten Monat">
<img src="docs/auswertung.png" width="205" alt="Heatmap der letzten 26 Wochen und Minuten je Wochentag">
<img src="docs/startset.png" width="205" alt="Startset, aus dem ihr Aufgaben auswählt">
</p>

*Die Bilder zeigen erfundene Daten.*

> **Stand:** Alle Funktionen für Version 1 sind da. Als Nächstes wird die App im Alltag erprobt, Fehler sind also noch möglich.

## Funktionen

### Aufgaben

- **Mit einem Tipp abhaken** und bei Bedarf gleich wieder rückgängig machen.
- **Feuerwerk und Vibration:** Beim Abhaken gibt es ein kleines Pixel-Feuerwerk, und das Handy vibriert mit.
- **Turnus nach Wunsch:** jede Woche an festen Wochentagen, jeden Monat oder jedes Jahr an einem festen Tag oder alle X Tage.
- **Auf einen Blick:** Die Liste zeigt zuerst, was jetzt dran ist. Ein Balken zeigt, wie frisch eine Aufgabe erledigt ist.
- **Räume aus Home Assistant:** Ihr ordnet Aufgaben einem oder mehreren Räumen oder eigenen Bereichen zu und filtert danach.
- **Saison:** Aufgaben wie Rasen mähen oder Schnee räumen gibt es nur in ihren Monaten.
- **Nachtragen:** Zeitpunkt, Dauer, Notiz und mehrere Personen lassen sich angeben.
- **Startset:** 37 übliche Aufgaben zum Auswählen, passend zu euren Räumen, dazu eine Emoji-Auswahl für eigene.
- **Verlauf:** Jeder Eintrag lässt sich ändern, löschen und zurückholen.

### Erinnerungen aufs Handy

- **Einmal am Tag** zur eingestellten Uhrzeit, mit einer Nachricht für jede der drei am längsten fälligen Aufgaben. Weitere stehen in einer Sammelnachricht.
- **„Erledigt“-Knopf in der Nachricht:** Abhaken geht, ohne die App zu öffnen. Danach verschwindet die Nachricht auf allen Handys.
- **Erst zu Hause:** Auf Wunsch wartet die Erinnerung, bis die Person heimkommt.
- **Testnachricht** in den Einstellungen, um Handy und Knopf zu prüfen.

### Punkte und Level

- **Eine Minute Aufwand gibt einen Punkt.** Wer etwas zusammen macht, teilt sich die Punkte. Minuspunkte gibt es nicht.
- **Zwei Ranglisten:** eine für den Monat und eine für das Jahr, jeweils mit Pokal für den ersten Platz. Danach geht es wieder bei null los. Das Jahr lässt sich Monat für Monat ansehen, auch frühere Jahre.
- **Achievements** gibt es für Reihen, Fleiß und mehr. Einige sind geheim.
- **Zwanzig Figuren** schaltet ihr nach und nach frei, zehn im Monat und zehn im Jahr. Ihr könnt sie auch durch eigene Bilder ersetzen.

**Im Monat**

<table>
<tr><td align="center"><img src="hausarbeit/app/hausarbeit/web/figures/1.png" width="96" alt=""><br><b>Staubquappe</b><br>ab 0 Punkten</td><td align="center"><img src="hausarbeit/app/hausarbeit/web/figures/2.png" width="96" alt=""><br><b>Krümeljäger</b><br>ab 15 Punkten</td><td align="center"><img src="hausarbeit/app/hausarbeit/web/figures/3.png" width="96" alt=""><br><b>Lappenlehrling</b><br>ab 50 Punkten</td><td align="center"><img src="hausarbeit/app/hausarbeit/web/figures/4.png" width="96" alt=""><br><b>Besenknappe</b><br>ab 105 Punkten</td><td align="center"><img src="hausarbeit/app/hausarbeit/web/figures/5.png" width="96" alt=""><br><b>Wäscheritter</b><br>ab 180 Punkten</td></tr>
<tr><td align="center"><img src="hausarbeit/app/hausarbeit/web/figures/6.png" width="96" alt=""><br><b>Schrubbmagier</b><br>ab 275 Punkten</td><td align="center"><img src="hausarbeit/app/hausarbeit/web/figures/7.png" width="96" alt=""><br><b>Müllbezwinger</b><br>ab 390 Punkten</td><td align="center"><img src="hausarbeit/app/hausarbeit/web/figures/8.png" width="96" alt=""><br><b>Küchenkommandant</b><br>ab 525 Punkten</td><td align="center"><img src="hausarbeit/app/hausarbeit/web/figures/9.png" width="96" alt=""><br><b>Putzpaladin</b><br>ab 680 Punkten</td><td align="center"><img src="hausarbeit/app/hausarbeit/web/figures/10.png" width="96" alt=""><br><b>Haushaltslegende</b><br>ab 855 Punkten</td></tr>
</table>

**Im Jahr**

<table>
<tr><td align="center"><img src="hausarbeit/app/hausarbeit/web/figures/12.png" width="96" alt=""><br><b>Sternenlaich</b><br>ab 0 Punkten</td><td align="center"><img src="hausarbeit/app/hausarbeit/web/figures/13.png" width="96" alt=""><br><b>Krümelkadett</b><br>ab 150 Punkten</td><td align="center"><img src="hausarbeit/app/hausarbeit/web/figures/14.png" width="96" alt=""><br><b>Mondwischer</b><br>ab 500 Punkten</td><td align="center"><img src="hausarbeit/app/hausarbeit/web/figures/15.png" width="96" alt=""><br><b>Raketenputzer</b><br>ab 1.050 Punkten</td><td align="center"><img src="hausarbeit/app/hausarbeit/web/figures/16.png" width="96" alt=""><br><b>Saugonaut</b><br>ab 1.800 Punkten</td></tr>
<tr><td align="center"><img src="hausarbeit/app/hausarbeit/web/figures/17.png" width="96" alt=""><br><b>Kometenkehrer</b><br>ab 2.750 Punkten</td><td align="center"><img src="hausarbeit/app/hausarbeit/web/figures/18.png" width="96" alt=""><br><b>Planetenpfleger</b><br>ab 3.900 Punkten</td><td align="center"><img src="hausarbeit/app/hausarbeit/web/figures/19.png" width="96" alt=""><br><b>Galaxiengärtner</b><br>ab 5.250 Punkten</td><td align="center"><img src="hausarbeit/app/hausarbeit/web/figures/20.png" width="96" alt=""><br><b>Sternenadmiral</b><br>ab 6.800 Punkten</td><td align="center"><img src="hausarbeit/app/hausarbeit/web/figures/21.png" width="96" alt=""><br><b>Kosmoskaiser</b><br>ab 8.550 Punkten</td></tr>
</table>

### Auswertung

- **Anteile pro Person** für diese Woche und diesen Monat.
- **Heatmap** der letzten 26 Wochen, für alle zusammen oder einzeln.
- **Wochentage:** Wer macht an welchem Tag im Durchschnitt wie viel?

### Karten für Dashboards

- **Vier Karten:** Aufgaben mit Abhaken, Level, Rangliste und Aktivität. Farben und Schrift passen sich dem Dashboard an.
- **Ein Knopf zum Einrichten** in den Einstellungen, danach stehen sie unter „Karte hinzufügen“. Dafür braucht es Home Assistant ab 2026.11.
- **Tablet an der Wand:** Auf Wunsch fragt die Karte beim Abhaken, wer es war.

<img src="docs/karten.png" width="820" alt="Dashboard mit den vier Karten: Aufgaben, Level, Rangliste und Aktivität">

### Home Assistant und Daten

- **Kein eigener Login:** Home Assistant sagt der App, wer sie gerade benutzt.
- **Alles bleibt bei euch:** Die Daten liegen auf eurem Home Assistant und sind Teil seiner Backups.
- **Export und Import** aller Daten als eine Datei. Vor jedem Import sichert die App den alten Stand.
- **Sensor** `sensor.hausarbeit_faellig` mit der Zahl der fälligen Aufgaben, für Dashboards und Automationen.
- **Hell und dunkel**, passend zur Einstellung des Geräts, auf dem Handy und am Computer.

## Installation

Voraussetzung ist Home Assistant OS. Für die Erinnerungen braucht jedes Handy die Companion-App von Home Assistant. Entwickelt ist der „Erledigt“-Knopf für Android.

1. In Home Assistant unter **Einstellungen → Apps → App Store → ⋮ → Repositories** diese Adresse hinzufügen: `https://github.com/baumker/ha-hausarbeit`
2. **Hausarbeit** installieren und starten. Das kann ein paar Minuten dauern, weil Home Assistant die App selbst baut.
3. **In Seitenleiste anzeigen** einschalten.

## Erste Schritte

1. Alle öffnen die App einmal mit dem eigenen Benutzer. Danach stehen sie zur Auswahl.
2. Das Startset übernehmen oder eigene Aufgaben anlegen.
3. Unter ⚙ Uhrzeit und Handys einstellen und auf **Testen** tippen.

Mehr Einzelheiten stehen in der [Anleitung](hausarbeit/DOCS.md), alle Änderungen im [Änderungsprotokoll](hausarbeit/CHANGELOG.md).

## Entwickeln

Die App braucht Python ab 3.12 und als einziges Paket `websockets` ab Version 15 (`pip install "websockets>=15"`).

```sh
# Starten, danach http://localhost:8099 öffnen
cd hausarbeit/app
HAUSARBEIT_DEV=1 DATA_DIR=/tmp/hausarbeit python3 -m hausarbeit

# Tests, im Hauptordner
python3 -m unittest -v
```

| Datei | Aufgabe |
|---|---|
| `hausarbeit/app/hausarbeit/config.py` | Einstellungen aus der Umgebung |
| `hausarbeit/app/hausarbeit/db.py` | Datenbank, Schema-Updates, Sicherung davor |
| `hausarbeit/app/hausarbeit/persons.py` | Personen aus Home Assistant |
| `hausarbeit/app/hausarbeit/tasks.py` | Aufgaben, Räume, Fälligkeit |
| `hausarbeit/app/hausarbeit/starter.py` | Startset |
| `hausarbeit/app/hausarbeit/entries.py` | Abhaken und Verlauf |
| `hausarbeit/app/hausarbeit/achievements.py` | Achievements |
| `hausarbeit/app/hausarbeit/stats.py` | Punkte, Level, Ranglisten, Auswertung |
| `hausarbeit/app/hausarbeit/images.py` | Bilder für Stufen und Pokale |
| `hausarbeit/app/hausarbeit/transfer.py` | Export und Import |
| `hausarbeit/app/hausarbeit/fields.py` | Prüfung aller Eingaben |
| `hausarbeit/app/hausarbeit/clock.py` | Zeitpunkte und Kalendertage |
| `hausarbeit/app/hausarbeit/homeassistant.py` | Verbindung zu Home Assistant |
| `hausarbeit/app/hausarbeit/background.py` | Hintergrundarbeit: Räume, Erinnerungen, Ereignisse |
| `hausarbeit/app/hausarbeit/reminders.py` | Nachrichten aufs Handy, „Erledigt“-Knopf |
| `hausarbeit/app/hausarbeit/cards.py` | Karten in Home Assistant eintragen |
| `hausarbeit/app/hausarbeit/settings.py` | Uhrzeit und Handys |
| `hausarbeit/app/hausarbeit/server.py` | HTTP-Server und API |
| `hausarbeit/app/hausarbeit/web/` | Oberfläche, ohne Build-Schritt |

## Lizenz

MIT

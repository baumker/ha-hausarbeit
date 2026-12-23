# Hausarbeit

Eine kleine App für Home Assistant: Hausarbeit abhaken, erinnert werden und mit Punkten aufsteigen.

> **Stand:** Aufgaben anlegen und abhaken geht, samt Verlauf und Rückgängig. Fällige Aufgaben kommen als Erinnerung aufs Handy. Als Nächstes kommen Punkte und Level.

## Installation

1. In Home Assistant unter **Einstellungen → Apps → App Store → ⋮ → Repositories** die Adresse dieses Repos hinzufügen.
2. **Hausarbeit** installieren und starten.
3. „In Seitenleiste anzeigen“ einschalten.

Voraussetzung ist Home Assistant OS.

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
| `hausarbeit/app/hausarbeit/tasks.py` | Aufgaben, Fälligkeit, Startset |
| `hausarbeit/app/hausarbeit/entries.py` | Abhaken und Verlauf |
| `hausarbeit/app/hausarbeit/fields.py` | Prüfung aller Eingaben |
| `hausarbeit/app/hausarbeit/clock.py` | Zeitpunkte und Kalendertage |
| `hausarbeit/app/hausarbeit/homeassistant.py` | Verbindung zu Home Assistant |
| `hausarbeit/app/hausarbeit/background.py` | Hintergrundarbeit: Räume, Erinnerungen, Ereignisse |
| `hausarbeit/app/hausarbeit/reminders.py` | Nachrichten aufs Handy, „Erledigt“-Knopf |
| `hausarbeit/app/hausarbeit/settings.py` | Uhrzeit und Handys |
| `hausarbeit/app/hausarbeit/server.py` | HTTP-Server und API |
| `hausarbeit/app/hausarbeit/web/` | Oberfläche, ohne Build-Schritt |

## Lizenz

MIT

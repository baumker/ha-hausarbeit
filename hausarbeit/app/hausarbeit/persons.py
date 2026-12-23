"""Personen, die über Home Assistant angemeldet sind."""

from . import clock

COLORS = 8


def ensure_person(db, ha_id: str, name: str) -> dict:
    """Gibt die Person zu einem Home-Assistant-Konto zurück und legt sie beim ersten Besuch an."""
    if row := find_person(db, ha_id):
        return row
    with db.write() as con:
        used = {r["color"] for r in con.execute("SELECT color FROM persons")}
        color = next((c for c in range(1, COLORS + 1) if c not in used), 1)
        # Zwei gleichzeitige erste Aufrufe derselben Person dürfen sich nicht stören.
        con.execute(
            "INSERT INTO persons (name, ha_id, color, joined_at) VALUES (?, ?, ?, ?) ON CONFLICT(ha_id) DO NOTHING",
            (name.strip() or "Unbekannt", ha_id, color, clock.to_text(clock.now())),
        )
        return _find(con, ha_id)


def find_person(db, ha_id: str) -> dict | None:
    with db.read() as con:
        return _find(con, ha_id)


def _find(con, ha_id):
    row = con.execute("SELECT id, name, color FROM persons WHERE ha_id = ?", (ha_id,)).fetchone()
    return dict(row) if row else None


def list_persons(con) -> list[dict]:
    return [dict(row) for row in con.execute("SELECT id, name, color FROM persons ORDER BY id")]

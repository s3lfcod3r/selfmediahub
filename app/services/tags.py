"""Eigenes Tag-System: anlegen, verwalten, Items zuordnen (manuell + automatisch)."""
import re
from datetime import datetime, timezone

from .. import db

# Hex-Farbe: #RRGGBB (6 Zeichen nach #). Streng, damit nichts Ungueltiges
# in style="border-color:..." landet (CSS-Injection).
_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
_DEFAULT_COLOR = "#33a78c"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _validate_color(color: str) -> str:
    """Prueft, ob die Farbe im Format #RRGGBB ist. Leerer Wert -> Default."""
    if not color:
        return _DEFAULT_COLOR
    if not _COLOR_RE.match(color):
        raise ValueError(f"Ungueltige Farbe: {color!r} (erwartet #RRGGBB)")
    return color


def list_tags() -> list:
    return [dict(r) for r in db.query(
        "SELECT * FROM tags ORDER BY priority, name COLLATE NOCASE"
    )]


def create_tag(name: str, color: str = _DEFAULT_COLOR, icon: str = "", priority: int = 100) -> int:
    color = _validate_color(color)
    return db.execute(
        "INSERT INTO tags(name, color, icon, priority, created_at) VALUES(?,?,?,?,?)",
        (name.strip(), color, icon, priority, _now()),
    )


def update_tag(tag_id: int, name: str, color: str, icon: str, priority: int) -> None:
    color = _validate_color(color)
    db.execute(
        "UPDATE tags SET name=?, color=?, icon=?, priority=? WHERE id=?",
        (name.strip(), color, icon, priority, tag_id),
    )


def delete_tag(tag_id: int) -> None:
    db.execute("DELETE FROM tags WHERE id=?", (tag_id,))


def add_manual(item_id: int, tag_id: int) -> None:
    db.execute(
        "INSERT INTO item_tags(item_id, tag_id, auto) VALUES(?,?,0) "
        "ON CONFLICT(item_id, tag_id) DO UPDATE SET auto=0",
        (item_id, tag_id),
    )


def remove(item_id: int, tag_id: int) -> None:
    db.execute("DELETE FROM item_tags WHERE item_id=? AND tag_id=?", (item_id, tag_id))


def tags_for_items(item_ids: list = None) -> dict:
    """{item_id: [ {id,name,color,icon,auto,priority} ... ]}.

    item_ids: wenn angegeben (Liste), nur diese Items per IN-Query holen
    (Detailansicht). Ohne Angabe alle (Listenansicht).
    """
    sql = (
        "SELECT it.item_id AS item_id, t.id AS id, t.name AS name, "
        "t.color AS color, t.icon AS icon, it.auto AS auto, t.priority AS priority "
        "FROM item_tags it JOIN tags t ON t.id = it.tag_id "
    )
    params: tuple = ()
    if item_ids:
        ids = [int(i) for i in item_ids]
        if ids:
            sql += "WHERE it.item_id IN (" + ",".join("?" for _ in ids) + ") "
            params = tuple(ids)
    sql += "ORDER BY t.priority, t.name COLLATE NOCASE"
    rows = db.query(sql, params)
    out = {}
    for r in rows:
        out.setdefault(r["item_id"], []).append(dict(r))
    return out
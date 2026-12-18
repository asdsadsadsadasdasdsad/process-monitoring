import math
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATABASE = ROOT / "monitor.db"


def connect(path=DATABASE):
    db = sqlite3.connect(path, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def initialize(db):
    script = (ROOT / "schema.sql").read_text(encoding="utf-8")
    db.executescript(script)


def state(value, low, high):
    if value < low:
        return "LOW"
    if value > high:
        return "HIGH"
    return "NORMAL"


def record(db, code, stamp, value):
    """Записать отсчёт внутри транзакции вызывающей стороны."""
    if not math.isfinite(value):
        raise ValueError("Ожидалось конечное число")
    channel = db.execute(
        "SELECT * FROM sensor WHERE code=?", (code,)
    ).fetchone()
    if channel is None:
        raise ValueError("Неизвестный датчик")
    prior = db.execute(
        "SELECT stamp, value FROM reading WHERE sensor_code=? "
        "ORDER BY stamp DESC LIMIT 1", (code,)
    ).fetchone()
    if prior and stamp <= prior["stamp"]:
        old = db.execute(
            "SELECT value FROM reading "
            "WHERE sensor_code=? AND stamp=?", (code, stamp)
        ).fetchone()
        if old and old["value"] == value:
            return False
        raise ValueError("Конфликт или нарушение порядка времени")

    db.execute("INSERT INTO reading VALUES (?, ?, ?)",
               (code, stamp, value))
    level = state(value, channel["low"], channel["high"])
    active = db.execute(
        "SELECT id, kind FROM event WHERE sensor_code=? "
        "AND ended IS NULL", (code,)
    ).fetchone()
    if active and active["kind"] == level:
        return True
    if active:
        db.execute("UPDATE event SET ended=? WHERE id=?",
                   (stamp, active["id"]))
    if level != "NORMAL":
        db.execute(
            "INSERT INTO event(sensor_code, kind, started) "
            "VALUES (?, ?, ?)", (code, level, stamp)
        )
    return True


def acknowledge(db, event_id):
    with db:
        item = db.execute(
            "UPDATE event SET acknowledged=1 WHERE id=?",
            (event_id,)
        )
        if item.rowcount == 0:
            raise ValueError("Событие отсутствует")

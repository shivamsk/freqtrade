import sqlite3
from alert_engine import Alert, AlertType
from config import DB_PATH


def _conn():
    return sqlite3.connect(DB_PATH)


def init_db():
    with _conn() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS alerts (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol      TEXT    NOT NULL,
                alert_type  TEXT    NOT NULL,
                label       TEXT    NOT NULL,
                target      REAL    DEFAULT 0,
                trail_pct   REAL    DEFAULT 0,
                highest_price REAL  DEFAULT 0,
                active      INTEGER DEFAULT 1
            )
        """)


def add_alert(symbol: str, alert_type: AlertType, label: str,
              target: float = 0.0, trail_pct: float = 0.0,
              entry_price: float = 0.0) -> int:
    with _conn() as con:
        cur = con.execute(
            "INSERT INTO alerts (symbol, alert_type, label, target, trail_pct, highest_price) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (symbol, alert_type.value, label, target, trail_pct, entry_price)
        )
        return cur.lastrowid


def load_active_alerts() -> list[Alert]:
    with _conn() as con:
        rows = con.execute(
            "SELECT id, symbol, alert_type, label, target, trail_pct, highest_price, active "
            "FROM alerts WHERE active = 1"
        ).fetchall()
    alerts = []
    for row in rows:
        alerts.append(Alert(
            id=row[0],
            symbol=row[1],
            alert_type=AlertType(row[2]),
            label=row[3],
            target=row[4],
            trail_pct=row[5],
            highest_price=row[6],
            active=bool(row[7]),
        ))
    return alerts


def deactivate_alert(alert_id: int):
    with _conn() as con:
        con.execute("UPDATE alerts SET active = 0 WHERE id = ?", (alert_id,))


def list_alerts():
    with _conn() as con:
        return con.execute(
            "SELECT id, symbol, alert_type, label, target, trail_pct, active FROM alerts"
        ).fetchall()

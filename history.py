"""Store numeric system metrics only, in five-second slots."""
import sqlite3
from contextlib import closing

DAY = 86400
ADDED = ("read", "write", "gpu_watts", "gpu_fan")
COLUMNS = ("cpu", "ram", "disk", "down", "up", "cpu_temp", "gpu", "gpu_temp") + ADDED


def save(path, sample):
    slot = sample["ts"] // 5 * 5
    with closing(sqlite3.connect(path, timeout=1)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS metrics (
            ts INTEGER PRIMARY KEY, cpu REAL, ram REAL, disk REAL,
            down REAL, up REAL, cpu_temp REAL, gpu REAL, gpu_temp REAL)""")
        if db.execute("PRAGMA user_version").fetchone()[0] == 0:
            existing = {row[1] for row in db.execute("PRAGMA table_info(metrics)")}
            for name in ADDED:
                if name not in existing:
                    db.execute(f"ALTER TABLE metrics ADD COLUMN {name} REAL")
            db.execute("PRAGMA user_version=1")
        fields = ", ".join(("ts", *COLUMNS))
        placeholders = ", ".join(["?"] * (1 + len(COLUMNS)))
        db.execute(f"INSERT OR REPLACE INTO metrics ({fields}) VALUES ({placeholders})",
                   [slot] + [sample[key] for key in COLUMNS])
        db.execute("DELETE FROM metrics WHERE ts <= ?", (slot - DAY,))


def read(path, seconds, now):
    step = 5 if seconds == 900 else 300
    fields = ", ".join(f"AVG({col}) AS {col}" for col in COLUMNS)
    with closing(sqlite3.connect(path, timeout=1)) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute(f"""SELECT ts / ? * ? AS bucket, {fields}
            FROM metrics WHERE ts > ? AND ts <= ? GROUP BY bucket ORDER BY bucket""",
                          (step, step, now - seconds, now))
        return [dict(row) for row in rows]

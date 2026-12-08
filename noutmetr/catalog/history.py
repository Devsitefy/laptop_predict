import sqlite3
from contextlib import closing


def save_history(path, rows):
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS prices(
            store TEXT NOT NULL, region TEXT NOT NULL, sku TEXT NOT NULL,
            observed_at TEXT NOT NULL, price_rub INTEGER NOT NULL,
            PRIMARY KEY(store, region, sku, observed_at))""")
        db.executemany("INSERT OR IGNORE INTO prices VALUES (:store, :region, :sku, :observed_at, :price_rub)", rows)


def observations(path, store, region, sku):
    if not path.exists():
        return []
    with closing(sqlite3.connect(path)) as db:
        return db.execute("""SELECT observed_at, price_rub FROM prices
            WHERE store = ? AND region = ? AND sku = ? ORDER BY observed_at DESC LIMIT 60""",
            (store, region, sku)).fetchall()[::-1]

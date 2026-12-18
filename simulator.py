import argparse
import time
from contextlib import closing
from datetime import datetime, timedelta, timezone

from model import connect, initialize, record

START = datetime(2026, 12, 1, 8, tzinfo=timezone.utc)
STEP = 10
CODES = ("TT-101", "PT-101", "FT-101")
FRAMES = [
    (70, 0.30, 15), (78, 0.32, 14),
    (82, 0.34, 13), (84, 0.41, 12),
    (80, 0.40, 11), (76, 0.30, 10),
    (60, 0.20, 12), (68, 0.28, 15),
]


def advance(db):
    with db:
        db.execute("BEGIN IMMEDIATE")
        count = db.execute(
            "SELECT COUNT(*) FROM reading WHERE sensor_code=?",
            (CODES[0],)
        ).fetchone()[0]
        if count >= len(FRAMES):
            return False
        moment = START + timedelta(seconds=count * STEP)
        stamp = moment.strftime("%Y-%m-%d %H:%M:%S")
        for code, value in zip(CODES, FRAMES[count]):
            record(db, code, stamp, value)
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--interval", type=float, default=10)
    args = parser.parse_args()
    if args.interval < 0:
        parser.error("Интервал должен быть неотрицательным")
    with closing(connect()) as db:
        initialize(db)
        while advance(db):
            if args.interval:
                time.sleep(args.interval)
        print("Сценарий завершён.")

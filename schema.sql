PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS sensor (
    code TEXT PRIMARY KEY NOT NULL,
    name TEXT NOT NULL,
    unit TEXT NOT NULL,
    low REAL NOT NULL,
    high REAL NOT NULL,
    CHECK (low < high)
);

CREATE TABLE IF NOT EXISTS reading (
    sensor_code TEXT NOT NULL REFERENCES sensor(code),
    stamp TEXT NOT NULL,
    value REAL NOT NULL,
    PRIMARY KEY (sensor_code, stamp)
);

CREATE TABLE IF NOT EXISTS event (
    id INTEGER PRIMARY KEY,
    sensor_code TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('LOW', 'HIGH')),
    started TEXT NOT NULL,
    ended TEXT,
    acknowledged INTEGER NOT NULL DEFAULT 0
        CHECK (acknowledged IN (0, 1)),
    CHECK (ended IS NULL OR ended >= started),
    UNIQUE (sensor_code, started),
    FOREIGN KEY (sensor_code, started)
        REFERENCES reading(sensor_code, stamp),
    FOREIGN KEY (sensor_code, ended)
        REFERENCES reading(sensor_code, stamp)
);
CREATE UNIQUE INDEX IF NOT EXISTS one_open_per_sensor
    ON event(sensor_code) WHERE ended IS NULL;

INSERT OR IGNORE INTO sensor VALUES
    ('TT-101', 'Температура воды', '°C', 60, 80),
    ('PT-101', 'Давление воды', 'МПа', 0.20, 0.40),
    ('FT-101', 'Расход воды', 'л/мин', 12, 18);

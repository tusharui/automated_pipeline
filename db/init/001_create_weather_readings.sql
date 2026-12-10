CREATE TABLE IF NOT EXISTS weather_readings (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    fetched_at TIMESTAMPTZ NOT NULL,
    source TEXT NOT NULL,
    latitude DOUBLE PRECISION,
    longitude DOUBLE PRECISION,
    timezone TEXT,
    temperature_c DOUBLE PRECISION,
    humidity_percent INTEGER,
    wind_kmh DOUBLE PRECISION,
    raw JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS weather_readings_fetched_at_idx
    ON weather_readings (fetched_at DESC);

CREATE UNIQUE INDEX IF NOT EXISTS weather_readings_source_fetched_at_key
    ON weather_readings (source, fetched_at);

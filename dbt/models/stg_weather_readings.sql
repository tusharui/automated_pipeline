select
    id,
    fetched_at,
    latitude,
    longitude,
    timezone,
    temperature_c,
    humidity_percent,
    wind_kmh
from {{ source('raw', 'weather_readings') }}

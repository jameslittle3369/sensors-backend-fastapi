from pydantic import BaseModel


class PropaneTankLogRequest(BaseModel):
    """What sensors-apps/mopeka-esp/propane.yaml POSTs. ESPHome sends every
    sensor as a float (12.0); they're all whole numbers, so int coerces
    them. A value the ESP doesn't know yet is left out and lands as null."""

    name: str
    mac: str | None = None
    tank_type: str | None = None

    level_pct: int | None = None
    distance_mm: int | None = None
    temperature_c: int | None = None
    battery_pct: int | None = None
    signal_quality: int | None = None
    ignored_reads: int | None = None
    rssi_dbm: int | None = None
    wifi_rssi_dbm: int | None = None

    raw: str | None = None  # newest manufacturer-data advertisement, hex
    raw_age_s: int | None = None


class PropaneTankLogResponse(BaseModel):
    external_id: str
    created: bool  # False when skipped due to dedup (nothing changed)

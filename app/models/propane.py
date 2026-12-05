from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import Column
from sqlalchemy import DateTime as SADateTime
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel


class PropaneTank(SQLModel, table=True):
    __tablename__ = "propane_tanks"

    external_id: str = Field(max_length=50, primary_key=True)  # ESPHome node name
    name: str = Field(max_length=200)
    mac: str | None = Field(default=None, max_length=17)
    # ESPHome mopeka_pro_check tank type, e.g. "20LB_V" -- sets the
    # empty/full distances behind level_pct.
    tank_type: str | None = Field(default=None, max_length=20)


class PropaneTankLog(SQLModel, table=True):
    """Everything the Mopeka Pro reports, as decoded by ESPHome's
    mopeka_pro_check on the AtomS3 (sensors-apps/mopeka-esp), plus the
    fields ESPHome doesn't expose, decoded here from the raw advertisement.
    One row per change."""

    __tablename__ = "propane_tank_logs"

    id: int | None = Field(default=None, primary_key=True)
    propane_tank_id: str = Field(
        foreign_key="propane_tanks.external_id", max_length=50, index=True
    )
    recorded_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        sa_column=Column(SADateTime(timezone=True), nullable=False, index=True),
    )

    level_pct: int | None = Field(default=None)
    distance_mm: int | None = Field(default=None)
    temperature_c: int | None = Field(default=None)
    battery_pct: int | None = Field(default=None)
    signal_quality: int | None = Field(default=None)  # 0 (none) .. 3 (high)
    ignored_reads: int | None = Field(default=None)

    # Decoded from the raw advertisement.
    sensor_type: int | None = Field(default=None)  # byte 0: 0x03 Pro, 0x0C Universal, ...
    battery_v: Decimal | None = Field(default=None, max_digits=4, decimal_places=3)
    sync_pressed: bool | None = Field(default=None)
    accel_x: int | None = Field(default=None)  # raw byte 0..255
    accel_y: int | None = Field(default=None)

    # Stored but left out of dedup: they move on nearly every post.
    rssi_dbm: int | None = Field(default=None)
    wifi_rssi_dbm: int | None = Field(default=None)


# Same convention as WATER_HEATER_LOG_METRIC_FIELDS: dedup compares these.
PROPANE_TANK_LOG_METRIC_FIELDS: tuple[str, ...] = (
    "level_pct",
    "distance_mm",
    "temperature_c",
    "battery_pct",
    "signal_quality",
    "ignored_reads",
    "sensor_type",
    "battery_v",
    "sync_pressed",
    "accel_x",
    "accel_y",
)


class PropaneTankPacket(SQLModel, table=True):
    """Every post from the ESP, appended as-is (one per minute, carrying the
    newest advertisement): raw bytes and signal levels, never deduplicated,
    same idea as rtl433_packets."""

    __tablename__ = "propane_tank_packets"

    id: int | None = Field(default=None, primary_key=True)
    propane_tank_id: str = Field(
        foreign_key="propane_tanks.external_id", max_length=50, index=True
    )
    received_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        sa_column=Column(SADateTime(timezone=True), nullable=False, index=True),
    )
    raw: str | None = Field(default=None, max_length=64)  # manufacturer data, hex
    raw_age_s: int | None = Field(default=None)  # seconds since that advert was heard
    rssi_dbm: int | None = Field(default=None)
    payload: dict[str, Any] = Field(sa_column=Column(JSONB, nullable=False))

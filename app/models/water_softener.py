from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import Column, UniqueConstraint
from sqlalchemy import DateTime as SADateTime
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel


def _now() -> datetime:
    return datetime.now(UTC)


class WaterSoftener(SQLModel, table=True):
    """One iQua-connected softener (sensors-apps/iqua-softener), keyed by
    its product serial number."""

    __tablename__ = "water_softeners"

    external_id: str = Field(max_length=50, primary_key=True)  # product serial
    device_id: str | None = Field(default=None, max_length=50)  # iQua device uuid
    name: str = Field(max_length=200)  # iQua nickname
    model: str | None = Field(default=None, max_length=100)
    system_type: str | None = Field(default=None, max_length=50)
    control_version: str | None = Field(default=None, max_length=50)
    wifi_module_version: str | None = Field(default=None, max_length=50)
    # Current iQua settings (hardness, regen time, ...), name -> value.
    settings: dict[str, Any] | None = Field(default=None, sa_column=Column(JSONB, nullable=True))


class WaterSoftenerLog(SQLModel, table=True):
    """The softener's readings, scaled to real units (see
    routers/water_softener.py extract_readings). One row per change."""

    __tablename__ = "water_softener_logs"

    id: int | None = Field(default=None, primary_key=True)
    water_softener_id: str = Field(
        foreign_key="water_softeners.external_id", max_length=50, index=True
    )
    recorded_at: datetime = Field(
        default_factory=_now,
        sa_column=Column(SADateTime(timezone=True), nullable=False, index=True),
    )

    is_online: bool | None = Field(default=None)

    # Salt
    salt_level_pct: int | None = Field(default=None)
    out_of_salt_days: int | None = Field(default=None)
    total_salt_used_lbs: Decimal | None = Field(default=None, max_digits=9, decimal_places=1)
    avg_salt_per_regen_lbs: Decimal | None = Field(default=None, max_digits=8, decimal_places=4)
    salt_efficiency_grains_per_lb: int | None = Field(default=None)

    # Capacity / hardness
    treated_water_avail_gal: int | None = Field(default=None)
    capacity_remaining_pct: Decimal | None = Field(default=None, max_digits=5, decimal_places=1)
    average_exhaustion_pct: Decimal | None = Field(default=None, max_digits=5, decimal_places=1)
    operating_capacity_grains: int | None = Field(default=None)
    hardness_gpg: int | None = Field(default=None)
    total_hardness_removed_lbs: Decimal | None = Field(default=None, max_digits=9, decimal_places=1)
    daily_avg_hardness_removed_lbs: Decimal | None = Field(default=None, max_digits=8, decimal_places=4)

    # Water
    gallons_used_today: int | None = Field(default=None)
    avg_daily_use_gal: int | None = Field(default=None)
    total_outlet_water_gal: int | None = Field(default=None)
    total_treated_water_gal: int | None = Field(default=None)
    total_untreated_water_gal: int | None = Field(default=None)
    peak_flow_gpm: Decimal | None = Field(default=None, max_digits=5, decimal_places=1)

    # Regeneration
    regen_state: str | None = Field(default=None, max_length=30)  # ready / regenerating / ...
    valve_state: str | None = Field(default=None, max_length=30)  # Service, Backwash, ...
    regen_time_remaining_s: int | None = Field(default=None)
    days_since_last_regen: int | None = Field(default=None)
    avg_days_between_regens: Decimal | None = Field(default=None, max_digits=6, decimal_places=2)
    total_regens: int | None = Field(default=None)
    manual_regens: int | None = Field(default=None)

    # Health
    days_in_operation: int | None = Field(default=None)
    power_outage_count: int | None = Field(default=None)
    time_lost_events: int | None = Field(default=None)
    error_code: int | None = Field(default=None)
    alert_badge_count: int | None = Field(default=None)
    low_salt_alert: bool | None = Field(default=None)
    salt_level_alert: bool | None = Field(default=None)
    resin_alert: bool | None = Field(default=None)
    flow_monitor_alert: bool | None = Field(default=None)
    water_usage_alert: bool | None = Field(default=None)
    excessive_water_use_alert: bool | None = Field(default=None)
    error_code_alert: bool | None = Field(default=None)
    connection_alert: bool | None = Field(default=None)

    # Stored but left out of dedup: they move on nearly every poll.
    rf_signal_dbm: int | None = Field(default=None)
    rf_signal_bars: int | None = Field(default=None)
    current_flow_gpm: Decimal | None = Field(default=None, max_digits=5, decimal_places=2)


WATER_SOFTENER_LOG_UNDEDUPED: tuple[str, ...] = ("rf_signal_dbm", "rf_signal_bars", "current_flow_gpm")

WATER_SOFTENER_LOG_METRIC_FIELDS: tuple[str, ...] = tuple(
    name
    for name in WaterSoftenerLog.model_fields
    if name not in ("id", "water_softener_id", "recorded_at", *WATER_SOFTENER_LOG_UNDEDUPED)
)


class WaterSoftenerPacket(SQLModel, table=True):
    """Every poll, appended as-is: all ~120 raw controller properties
    (name -> value, unscaled) and iQua's enriched water_treatment block.
    Never deduplicated, same idea as rtl433_packets."""

    __tablename__ = "water_softener_packets"

    id: int | None = Field(default=None, primary_key=True)
    water_softener_id: str = Field(
        foreign_key="water_softeners.external_id", max_length=50, index=True
    )
    received_at: datetime = Field(
        default_factory=_now,
        sa_column=Column(SADateTime(timezone=True), nullable=False, index=True),
    )
    properties: dict[str, Any] = Field(sa_column=Column(JSONB, nullable=False))
    enriched: dict[str, Any] = Field(sa_column=Column(JSONB, nullable=False))


class WaterSoftenerRegeneration(SQLModel, table=True):
    """iQua's regeneration history; upserted by event id."""

    __tablename__ = "water_softener_regenerations"
    __table_args__ = (UniqueConstraint("water_softener_id", "event_id"),)

    id: int | None = Field(default=None, primary_key=True)
    water_softener_id: str = Field(
        foreign_key="water_softeners.external_id", max_length=50, index=True
    )
    event_id: str = Field(max_length=50)
    started_at: datetime | None = Field(
        default=None, sa_column=Column(SADateTime(timezone=True), nullable=True, index=True)
    )
    ended_at: datetime | None = Field(
        default=None, sa_column=Column(SADateTime(timezone=True), nullable=True)
    )
    duration_s: int | None = Field(default=None)


class WaterSoftenerAlert(SQLModel, table=True):
    """iQua's alert history (flow monitor, salt, disconnects, ...);
    upserted by alert id."""

    __tablename__ = "water_softener_alerts"
    __table_args__ = (UniqueConstraint("water_softener_id", "alert_id"),)

    id: int | None = Field(default=None, primary_key=True)
    water_softener_id: str = Field(
        foreign_key="water_softeners.external_id", max_length=50, index=True
    )
    alert_id: str = Field(max_length=50)
    alerted_at: datetime = Field(
        sa_column=Column(SADateTime(timezone=True), nullable=False, index=True)
    )
    type: str = Field(max_length=60, index=True)
    level: str | None = Field(default=None, max_length=20)
    title: str | None = Field(default=None, max_length=200)
    message: str | None = Field(default=None, max_length=1000)
    details: str | None = Field(default=None, max_length=1000)
    is_read: bool | None = Field(default=None)

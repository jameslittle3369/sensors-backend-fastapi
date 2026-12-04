from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Column
from sqlalchemy import DateTime as SADateTime
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel


class AlarmZone(SQLModel, table=True):
    __tablename__ = "alarm_zones"

    external_id: str = Field(max_length=10, primary_key=True)  # DSC zone number, as str
    name: str = Field(max_length=200)
    zone_type: str = Field(max_length=20)  # door, window, motion, smoke, heat, other
    current_open: bool | None = Field(default=None)
    current_fault: bool | None = Field(default=None)
    current_alarm: bool | None = Field(default=None)
    current_tamper: bool | None = Field(default=None)
    current_low_battery: bool | None = Field(default=None)


class AlarmZoneLog(SQLModel, table=True):
    __tablename__ = "alarm_zone_logs"

    id: int | None = Field(default=None, primary_key=True)
    zone_id: str = Field(foreign_key="alarm_zones.external_id", max_length=10, index=True)
    event: str = Field(max_length=20)
    recorded_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        sa_column=Column(SADateTime(timezone=True), nullable=False, index=True),
    )


class AlarmPartition(SQLModel, table=True):
    __tablename__ = "alarm_partitions"

    external_id: str = Field(max_length=10, primary_key=True)  # DSC partition number, as str
    name: str = Field(max_length=200)
    current_status: str | None = Field(default=None, max_length=20)


class AlarmPartitionLog(SQLModel, table=True):
    __tablename__ = "alarm_partition_logs"

    id: int | None = Field(default=None, primary_key=True)
    partition_id: str = Field(
        foreign_key="alarm_partitions.external_id", max_length=10, index=True
    )
    status: str = Field(max_length=20)
    recorded_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        sa_column=Column(SADateTime(timezone=True), nullable=False, index=True),
    )


class AlarmTroubleLog(SQLModel, table=True):
    """Panel-wide trouble conditions (AC loss, bell trouble, low battery,
    etc.) -- not tied to a specific zone or partition, so no dimension
    table, just an event log. A condition clearing is logged as
    "<condition>_restored" (e.g. "ac_trouble_restored")."""

    __tablename__ = "alarm_trouble_logs"

    id: int | None = Field(default=None, primary_key=True)
    condition: str = Field(max_length=30)
    recorded_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        sa_column=Column(SADateTime(timezone=True), nullable=False, index=True),
    )


class AlarmKeypadLog(SQLModel, table=True):
    """Every field of the TPI Virtual Keypad Update (command 00), one row
    per change for a partition. The icon bitfield is kept raw and also
    split into one column per documented bit."""

    __tablename__ = "alarm_keypad_logs"

    id: int | None = Field(default=None, primary_key=True)
    partition_id: str = Field(
        foreign_key="alarm_partitions.external_id", max_length=10, index=True
    )
    recorded_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        sa_column=Column(SADateTime(timezone=True), nullable=False, index=True),
    )

    icon_bits: int
    armed_stay: bool
    low_battery: bool
    fire: bool
    ready: bool
    check_trouble: bool
    armed_zero_entry: bool
    chime: bool
    bypass: bool
    ac_present: bool
    armed_away: bool
    alarm_memory: bool
    alarm: bool
    # Raw field text as the panel sends it; the TPI doc doesn't pin down
    # whether it's a zone or a user number, or its radix.
    zone_or_user: str | None = Field(default=None, max_length=10)
    beep: int | None = Field(default=None)
    display_text: str | None = Field(default=None, max_length=64)


# Same convention as WATER_HEATER_LOG_METRIC_FIELDS: dedup compares these.
ALARM_KEYPAD_LOG_METRIC_FIELDS: tuple[str, ...] = (
    "icon_bits",
    "armed_stay",
    "low_battery",
    "fire",
    "ready",
    "check_trouble",
    "armed_zero_entry",
    "chime",
    "bypass",
    "ac_present",
    "armed_away",
    "alarm_memory",
    "alarm",
    "zone_or_user",
    "beep",
    "display_text",
)


class AlarmCidEvent(SQLModel, table=True):
    """Realtime Contact ID events (TPI command 03): arm/disarm by user,
    alarm and trouble causes. Append-only -- each is a distinct event."""

    __tablename__ = "alarm_cid_events"

    id: int | None = Field(default=None, primary_key=True)
    recorded_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        sa_column=Column(SADateTime(timezone=True), nullable=False, index=True),
    )
    # 1 = new event / opening (disarm), 3 = restore / closing (arm),
    # 6 = previously reported condition still present.
    qualifier: int
    code: int = Field(index=True)  # 3-digit Contact ID event code
    description: str | None = Field(default=None, max_length=100)
    partition: int | None = Field(default=None)
    zone_or_user: int | None = Field(default=None)
    raw: str = Field(max_length=20)


class AlarmTpiMessage(SQLModel, table=True):
    """Every TPI line the EnvisaLink sends after login, appended as-is,
    same idea as rtl433_packets: nothing is lost, including commands the
    app doesn't parse yet."""

    __tablename__ = "alarm_tpi_messages"

    id: int | None = Field(default=None, primary_key=True)
    received_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        sa_column=Column(SADateTime(timezone=True), nullable=False, index=True),
    )
    command: str = Field(max_length=2, index=True)
    data: str
    # Fields the app parsed out of this line ({} for unhandled commands).
    payload: dict[str, Any] = Field(sa_column=Column(JSONB, nullable=False))

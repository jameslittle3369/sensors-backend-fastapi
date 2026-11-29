from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Column, Index
from sqlalchemy import DateTime as SADateTime
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel


class Rtl433Packet(SQLModel, table=True):
    """Every line rtl_433 decodes, appended as-is -- no dedup, unlike the
    typed *_logs tables, since the per-packet signal levels (rssi/snr/
    noise from rtl_433's -M level) differ on every packet anyway. Covers
    every decoded model, neighbours' devices included, not just the
    Acurite sensors the typed endpoints handle.

    The commonly-queried fields are pulled out into real columns; the
    full original line is kept in payload so any other field a decoder
    emits stays queryable without a migration."""

    __tablename__ = "rtl433_packets"
    __table_args__ = (Index("ix_rtl433_packets_sensor_id_received_at", "sensor_id", "received_at"),)

    id: int | None = Field(default=None, primary_key=True)
    received_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        sa_column=Column(SADateTime(timezone=True), nullable=False, index=True),
    )
    model: str = Field(max_length=100, index=True)
    # Nullable: some rtl_433 decoders emit no id at all.
    sensor_id: str | None = Field(default=None, max_length=50)
    channel: str | None = Field(default=None, max_length=20)
    protocol: int | None = Field(default=None)  # from -M protocol
    message_type: int | None = Field(default=None)
    sequence_num: int | None = Field(default=None)
    battery_ok: bool | None = Field(default=None)
    # Signal levels, from -M level. rssi/snr/noise are in dB.
    rssi: float | None = Field(default=None)
    snr: float | None = Field(default=None)
    noise: float | None = Field(default=None)
    freq_mhz: float | None = Field(default=None)
    mod: str | None = Field(default=None, max_length=10)
    payload: dict[str, Any] = Field(sa_column=Column(JSONB, nullable=False))

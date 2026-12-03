from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import Column
from sqlalchemy import DateTime as SADateTime
from sqlmodel import Field, SQLModel


class WaterHeater(SQLModel, table=True):
    __tablename__ = "water_heaters"

    external_id: str = Field(max_length=50, primary_key=True)  # ESPHome node name
    name: str = Field(max_length=200)
    # Read once per ESP boot by esphome-econet (request_once), so they're
    # kept here rather than repeated on every log row; only overwritten
    # when a post actually carries them.
    model_number: str | None = Field(default=None, max_length=100)
    serial_number: str | None = Field(default=None, max_length=100)
    sw_version: str | None = Field(default=None, max_length=100)


class WaterHeaterLog(SQLModel, table=True):
    """Every entity esphome-econet's electric tank package exposes over the
    heater's RS-485 bus (sensors-apps/econet-esp), POSTed by the ESP itself.
    Enum-ish values are stored as the text esphome-econet reports (e.g.
    "Energy Saver", "Off: No Demand"), same convention as spa_logs."""

    __tablename__ = "water_heater_logs"

    id: int | None = Field(default=None, primary_key=True)
    water_heater_id: str = Field(
        foreign_key="water_heaters.external_id", max_length=50, index=True
    )
    recorded_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        sa_column=Column(SADateTime(timezone=True), nullable=False, index=True),
    )

    upper_tank_temp_f: Decimal | None = Field(default=None, max_digits=5, decimal_places=1)
    lower_tank_temp_f: Decimal | None = Field(default=None, max_digits=5, decimal_places=1)
    setpoint_f: Decimal | None = Field(default=None, max_digits=5, decimal_places=1)
    power_w: Decimal | None = Field(default=None, max_digits=7, decimal_places=1)
    # Lifetime element runtimes; esphome-econet reports 6 decimals.
    upper_element_runtime_h: Decimal | None = Field(default=None, max_digits=12, decimal_places=6)
    lower_element_runtime_h: Decimal | None = Field(default=None, max_digits=12, decimal_places=6)
    hot_water_pct: int | None = Field(default=None)

    enabled: bool | None = Field(default=None)  # WHTRENAB
    preset: str | None = Field(default=None, max_length=50)  # WHTRCNFG
    action: str | None = Field(default=None, max_length=20)  # HEATING / IDLE / OFF
    heating_element_state: str | None = Field(default=None, max_length=50)  # HEATCTRL
    mode: str | None = Field(default=None, max_length=50)  # WHTRMODE
    vacation: str | None = Field(default=None, max_length=20)  # VACA_NET

    active_alerts: int | None = Field(default=None)
    alarm_1: str | None = Field(default=None, max_length=200)
    alarm_2: str | None = Field(default=None, max_length=200)
    alarm_3: str | None = Field(default=None, max_length=200)
    alarm_4: str | None = Field(default=None, max_length=200)
    alarm_history_1: str | None = Field(default=None, max_length=200)
    alarm_history_2: str | None = Field(default=None, max_length=200)

    mcu_connected: bool | None = Field(default=None)
    beep_on_alarm: bool | None = Field(default=None)
    screen_lock: bool | None = Field(default=None)
    display_celsius: bool | None = Field(default=None)

    # Stored but left out of dedup: it moves on nearly every post, so
    # comparing it would turn dedup off.
    wifi_rssi_dbm: int | None = Field(default=None)


# Field names shared between WaterHeaterLogRequest and WaterHeaterLog that
# participate in dedup comparison, same convention as SPA_LOG_METRIC_FIELDS.
# Must stay in sync (by JSON key) with sensors-apps/econet-esp/waterheater.yaml.
WATER_HEATER_LOG_METRIC_FIELDS: tuple[str, ...] = (
    "upper_tank_temp_f",
    "lower_tank_temp_f",
    "setpoint_f",
    "power_w",
    "upper_element_runtime_h",
    "lower_element_runtime_h",
    "hot_water_pct",
    "enabled",
    "preset",
    "action",
    "heating_element_state",
    "mode",
    "vacation",
    "active_alerts",
    "alarm_1",
    "alarm_2",
    "alarm_3",
    "alarm_4",
    "alarm_history_1",
    "alarm_history_2",
    "mcu_connected",
    "beep_on_alarm",
    "screen_lock",
    "display_celsius",
)

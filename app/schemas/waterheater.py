from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated

from pydantic import AfterValidator, BaseModel


def _scale(places: int):
    """Round to the column's scale before dedup compares against the last
    stored row -- the ESP sends float values, and an unrounded 120.30000305
    would never equal the 120.3 Postgres stored, so every post would insert."""
    exponent = Decimal(1).scaleb(-places)

    def quantize(value: Decimal | None) -> Decimal | None:
        return None if value is None else value.quantize(exponent, rounding=ROUND_HALF_UP)

    return AfterValidator(quantize)


Decimal1 = Annotated[Decimal | None, _scale(1)]
Decimal6 = Annotated[Decimal | None, _scale(6)]


class WaterHeaterLogRequest(BaseModel):
    name: str
    model_number: str | None = None
    serial_number: str | None = None
    sw_version: str | None = None

    upper_tank_temp_f: Decimal1 = None
    lower_tank_temp_f: Decimal1 = None
    setpoint_f: Decimal1 = None
    power_w: Decimal1 = None
    upper_element_runtime_h: Decimal6 = None
    lower_element_runtime_h: Decimal6 = None
    hot_water_pct: int | None = None

    enabled: bool | None = None
    preset: str | None = None
    action: str | None = None
    heating_element_state: str | None = None
    mode: str | None = None
    vacation: str | None = None

    active_alerts: int | None = None
    alarm_1: str | None = None
    alarm_2: str | None = None
    alarm_3: str | None = None
    alarm_4: str | None = None
    alarm_history_1: str | None = None
    alarm_history_2: str | None = None

    mcu_connected: bool | None = None
    beep_on_alarm: bool | None = None
    screen_lock: bool | None = None
    display_celsius: bool | None = None

    wifi_rssi_dbm: int | None = None


class WaterHeaterLogResponse(BaseModel):
    external_id: str
    created: bool  # False when skipped due to dedup (nothing changed)

from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends
from sqlmodel import Session, col, select

from app.deps.db import get_session
from app.models.propane import (
    PROPANE_TANK_LOG_METRIC_FIELDS,
    PropaneTank,
    PropaneTankLog,
    PropaneTankPacket,
)
from app.schemas.propane import PropaneTankLogRequest, PropaneTankLogResponse

router = APIRouter(tags=["propane"])

MOPEKA_DATA_LENGTH = 10


def decode_mopeka_raw(raw: str | None) -> dict[str, Any]:
    """Fields of the Mopeka Pro manufacturer data that ESPHome's
    mopeka_pro_check doesn't expose. Layout (same as ESPHome's parser):
    b0 sensor type, b1 battery (/32 V), b2 bit7 sync button + temperature,
    b3-b4 level and read quality, b5-b7 MAC tail, b8/b9 accelerometer X/Y.
    Returns {} for anything that isn't a 10-byte payload."""
    try:
        data = bytes.fromhex(raw or "")
    except ValueError:
        return {}
    if len(data) != MOPEKA_DATA_LENGTH:
        return {}
    return {
        "sensor_type": data[0],
        "battery_v": (Decimal(data[1] & 0x7F) / 32).quantize(Decimal("0.001")),
        "sync_pressed": bool(data[2] & 0x80),
        "accel_x": data[8],
        "accel_y": data[9],
    }


@router.post("/propane-tanks/{external_id}/log", response_model=PropaneTankLogResponse)
def log_propane_tank(
    external_id: str,
    payload: PropaneTankLogRequest,
    session: Session = Depends(get_session),
) -> PropaneTankLogResponse:
    tank = session.get(PropaneTank, external_id)
    if tank is None:
        tank = PropaneTank(external_id=external_id, name=payload.name)
    tank.name = payload.name
    if payload.mac:
        tank.mac = payload.mac
    if payload.tank_type:
        tank.tank_type = payload.tank_type
    session.add(tank)
    session.commit()

    # Every post is kept raw, before dedup.
    session.add(
        PropaneTankPacket(
            propane_tank_id=external_id,
            raw=payload.raw,
            raw_age_s=payload.raw_age_s,
            rssi_dbm=payload.rssi_dbm,
            payload=payload.model_dump(mode="json"),
        )
    )
    session.commit()

    decoded = decode_mopeka_raw(payload.raw)
    values = {
        field: decoded[field] if field in decoded else getattr(payload, field, None)
        for field in PROPANE_TANK_LOG_METRIC_FIELDS
    }

    last_log = session.exec(
        select(PropaneTankLog)
        .where(PropaneTankLog.propane_tank_id == external_id)
        .order_by(col(PropaneTankLog.id).desc())
    ).first()
    if last_log is not None and all(
        getattr(last_log, field) == value for field, value in values.items()
    ):
        return PropaneTankLogResponse(external_id=external_id, created=False)

    session.add(
        PropaneTankLog(
            propane_tank_id=external_id,
            rssi_dbm=payload.rssi_dbm,
            wifi_rssi_dbm=payload.wifi_rssi_dbm,
            **values,
        )
    )
    session.commit()
    return PropaneTankLogResponse(external_id=external_id, created=True)

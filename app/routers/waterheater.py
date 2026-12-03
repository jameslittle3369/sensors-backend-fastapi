from fastapi import APIRouter, Depends
from sqlmodel import Session, col, select

from app.deps.db import get_session
from app.models.waterheater import WATER_HEATER_LOG_METRIC_FIELDS, WaterHeater, WaterHeaterLog
from app.schemas.waterheater import WaterHeaterLogRequest, WaterHeaterLogResponse

router = APIRouter(tags=["waterheaters"])

# Read once per ESP boot, so absent from most posts -- a missing value
# leaves the stored one alone rather than clearing it.
DEVICE_INFO_FIELDS = ("model_number", "serial_number", "sw_version")


@router.post("/waterheaters/{external_id}/log", response_model=WaterHeaterLogResponse)
def log_water_heater(
    external_id: str,
    payload: WaterHeaterLogRequest,
    session: Session = Depends(get_session),
) -> WaterHeaterLogResponse:
    heater = session.get(WaterHeater, external_id)
    if heater is None:
        heater = WaterHeater(external_id=external_id, name=payload.name)
    heater.name = payload.name
    for field in DEVICE_INFO_FIELDS:
        value = getattr(payload, field)
        if value:
            setattr(heater, field, value)
    session.add(heater)
    session.commit()

    # Dedup across every metric field -- insert only if at least one
    # differs from the most recent log for this heater.
    last_log = session.exec(
        select(WaterHeaterLog)
        .where(WaterHeaterLog.water_heater_id == external_id)
        .order_by(col(WaterHeaterLog.id).desc())
    ).first()
    if last_log is not None and all(
        getattr(last_log, field) == getattr(payload, field)
        for field in WATER_HEATER_LOG_METRIC_FIELDS
    ):
        return WaterHeaterLogResponse(external_id=external_id, created=False)

    session.add(
        WaterHeaterLog(
            water_heater_id=external_id,
            wifi_rssi_dbm=payload.wifi_rssi_dbm,
            **{field: getattr(payload, field) for field in WATER_HEATER_LOG_METRIC_FIELDS},
        )
    )
    session.commit()
    return WaterHeaterLogResponse(external_id=external_id, created=True)

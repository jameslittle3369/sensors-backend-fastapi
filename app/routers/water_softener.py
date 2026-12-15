from decimal import Decimal, InvalidOperation
from typing import Any

from fastapi import APIRouter, Depends
from sqlmodel import Session, col, select

from app.deps.db import get_session
from app.models.water_softener import (
    WATER_SOFTENER_LOG_METRIC_FIELDS,
    WATER_SOFTENER_LOG_UNDEDUPED,
    WaterSoftener,
    WaterSoftenerAlert,
    WaterSoftenerLog,
    WaterSoftenerPacket,
    WaterSoftenerRegeneration,
)
from app.schemas.water_softener import (
    WaterSoftenerAlertsRequest,
    WaterSoftenerLogRequest,
    WaterSoftenerLogResponse,
    WaterSoftenerRegenerationsRequest,
    WaterSoftenerUpsertResponse,
)

router = APIRouter(tags=["water-softeners"])


def _int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _bool(value: Any) -> bool | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    number = _int(value)
    return None if number is None else number != 0


def _scaled(value: Any, divisor: int, places: int) -> Decimal | None:
    """The controller reports fractional values as scaled integers
    (tenths, hundredths, ten-thousandths)."""
    number = _int(value)
    if number is None:
        return None
    try:
        return (Decimal(number) / divisor).quantize(Decimal(1).scaleb(-places))
    except InvalidOperation:
        return None


def _dig(data: dict[str, Any], *path: str) -> Any:
    for key in path:
        if not isinstance(data, dict):
            return None
        data = data.get(key)  # type: ignore[assignment]
    return data


def extract_readings(properties: dict[str, Any], enriched: dict[str, Any]) -> dict[str, Any]:
    """WaterSoftenerLog fields from the raw iQua properties + enriched data.

    Scale factors were checked against each other on a Rheem RHW42
    (r4.5 MPC01155): avg_days_between_regens 560 = 5.60 d;
    total_salt_use_lbs 9403 = 940.3 lb over 253 regens = 3.72 lb each,
    matching avg_salt_per_regen_lbs 37166 = 3.7166; total_rock_removed_lbs
    5514 = 551.4 lb ~= 68k gal x 58 gpg / 7000; daily_avg_rock_removed_lbs
    3894 = 0.3894 lb ~= 47 gal/day x 58 gpg / 7000."""
    p = properties
    status = enriched.get("water_treatment_status") or {}
    salt_pct = _dig(enriched, "salt_level", "salt_level_percent")
    if salt_pct is None and p.get("salt_level_tenths") is not None:
        salt_pct = _int(p["salt_level_tenths"]) // 10  # type: ignore[operator]
    return {
        "salt_level_pct": _int(salt_pct),
        "out_of_salt_days": _int(p.get("out_of_salt_estimate_days")),
        "total_salt_used_lbs": _scaled(p.get("total_salt_use_lbs"), 10, 1),
        "avg_salt_per_regen_lbs": _scaled(p.get("avg_salt_per_regen_lbs"), 10000, 4),
        "salt_efficiency_grains_per_lb": _int(p.get("salt_effic_grains_per_lb")),
        "treated_water_avail_gal": _int(p.get("treated_water_avail_gals")),
        "capacity_remaining_pct": _scaled(p.get("capacity_remaining_percent"), 10, 1),
        "average_exhaustion_pct": _scaled(p.get("average_exhaustion_percent"), 10, 1),
        "operating_capacity_grains": _int(p.get("operating_capacity_grains")),
        "hardness_gpg": _int(p.get("hardness_grains")),
        "total_hardness_removed_lbs": _scaled(p.get("total_rock_removed_lbs"), 10, 1),
        "daily_avg_hardness_removed_lbs": _scaled(p.get("daily_avg_rock_removed_lbs"), 10000, 4),
        "gallons_used_today": _int(p.get("gallons_used_today")),
        "avg_daily_use_gal": _int(p.get("avg_daily_use_gals")),
        "total_outlet_water_gal": _int(p.get("total_outlet_water_gals")),
        "total_treated_water_gal": _int(_dig(enriched, "total_water_used", "value")),
        "total_untreated_water_gal": _int(p.get("total_untreated_water_gals")),
        "peak_flow_gpm": _scaled(p.get("peak_water_flow_gpm"), 10, 1),
        "regen_state": _dig(enriched, "recharge", "state"),
        "valve_state": _dig(enriched, "recharge", "current_valve_state"),
        "regen_time_remaining_s": _int(p.get("regen_time_rem_secs")),
        "days_since_last_regen": _int(p.get("days_since_last_regen")),
        "avg_days_between_regens": _scaled(p.get("avg_days_between_regens"), 100, 2),
        "total_regens": _int(p.get("total_regens")),
        "manual_regens": _int(p.get("manual_regens")),
        "days_in_operation": _int(p.get("days_in_operation")),
        "power_outage_count": _int(p.get("power_outage_count")),
        "time_lost_events": _int(p.get("time_lost_events")),
        "error_code": _int(p.get("error_code")),
        "alert_badge_count": _int(status.get("alert_badge_count")),
        "low_salt_alert": _bool(p.get("low_salt_alert")),
        "salt_level_alert": _bool(status.get("salt_level_alert")),
        "resin_alert": _bool(p.get("resin_alert", status.get("resin_alert"))),
        "flow_monitor_alert": _bool(p.get("flow_monitor_alert", status.get("flow_monitor_alert"))),
        "water_usage_alert": _bool(status.get("water_usage_alert")),
        "excessive_water_use_alert": _bool(p.get("excessive_water_use_alert")),
        "error_code_alert": _bool(p.get("error_code_alert", status.get("error_code_alert"))),
        "connection_alert": _bool(status.get("connection_alert")),
        "rf_signal_dbm": _int(p.get("rf_signal_strength_dbm", enriched.get("rf_signal_strength_dbm"))),
        "rf_signal_bars": _int(p.get("rf_signal_bars")),
        # Reported in tenths of a gpm (converted_value is value / 10).
        "current_flow_gpm": _scaled(p.get("current_water_flow_gpm"), 10, 2),
    }


def _get_softener(session: Session, external_id: str, name: str | None = None) -> WaterSoftener:
    softener = session.get(WaterSoftener, external_id)
    if softener is None:
        softener = WaterSoftener(external_id=external_id, name=name or external_id)
        session.add(softener)
        session.commit()
    return softener


@router.post("/water-softeners/{external_id}/log", response_model=WaterSoftenerLogResponse)
def log_water_softener(
    external_id: str,
    payload: WaterSoftenerLogRequest,
    session: Session = Depends(get_session),
) -> WaterSoftenerLogResponse:
    softener = _get_softener(session, external_id, payload.name)
    softener.name = payload.name
    enriched = payload.enriched
    props = payload.properties
    softener.device_id = payload.device_id or softener.device_id
    softener.system_type = payload.system_type or softener.system_type
    softener.model = enriched.get("model") or props.get("model_description") or softener.model
    softener.control_version = (
        enriched.get("control_version") or props.get("base_software_version") or softener.control_version
    )
    softener.wifi_module_version = enriched.get("wifi_module_version") or softener.wifi_module_version
    if payload.settings is not None:
        softener.settings = payload.settings
    session.add(softener)

    # Every poll is kept raw, before dedup.
    session.add(WaterSoftenerPacket(water_softener_id=external_id, properties=props, enriched=enriched))
    session.commit()

    readings = extract_readings(props, enriched)
    readings["is_online"] = payload.is_online
    values = {field: readings.get(field) for field in WATER_SOFTENER_LOG_METRIC_FIELDS}

    last_log = session.exec(
        select(WaterSoftenerLog)
        .where(WaterSoftenerLog.water_softener_id == external_id)
        .order_by(col(WaterSoftenerLog.id).desc())
    ).first()
    if last_log is not None and all(
        getattr(last_log, field) == value for field, value in values.items()
    ):
        return WaterSoftenerLogResponse(external_id=external_id, created=False)

    session.add(
        WaterSoftenerLog(
            water_softener_id=external_id,
            **values,
            **{field: readings.get(field) for field in WATER_SOFTENER_LOG_UNDEDUPED},
        )
    )
    session.commit()
    return WaterSoftenerLogResponse(external_id=external_id, created=True)


@router.post(
    "/water-softeners/{external_id}/regenerations", response_model=WaterSoftenerUpsertResponse
)
def upsert_regenerations(
    external_id: str,
    payload: WaterSoftenerRegenerationsRequest,
    session: Session = Depends(get_session),
) -> WaterSoftenerUpsertResponse:
    _get_softener(session, external_id)
    existing = {
        row.event_id: row
        for row in session.exec(
            select(WaterSoftenerRegeneration).where(
                WaterSoftenerRegeneration.water_softener_id == external_id,
                col(WaterSoftenerRegeneration.event_id).in_([e.id for e in payload.events]),
            )
        ).all()
    }
    inserted = updated = 0
    for event in payload.events:
        duration = (
            int((event.end_time - event.start_time).total_seconds())
            if event.start_time and event.end_time
            else None
        )
        row = existing.get(event.id)
        if row is None:
            row = WaterSoftenerRegeneration(water_softener_id=external_id, event_id=event.id)
            inserted += 1
        elif (row.ended_at, row.duration_s) != (event.end_time, duration):
            updated += 1  # an in-progress regen has finished
        else:
            continue
        row.started_at, row.ended_at, row.duration_s = event.start_time, event.end_time, duration
        session.add(row)
    session.commit()
    return WaterSoftenerUpsertResponse(external_id=external_id, inserted=inserted, updated=updated)


@router.post("/water-softeners/{external_id}/alerts", response_model=WaterSoftenerUpsertResponse)
def upsert_alerts(
    external_id: str,
    payload: WaterSoftenerAlertsRequest,
    session: Session = Depends(get_session),
) -> WaterSoftenerUpsertResponse:
    _get_softener(session, external_id)
    existing = {
        row.alert_id: row
        for row in session.exec(
            select(WaterSoftenerAlert).where(
                WaterSoftenerAlert.water_softener_id == external_id,
                col(WaterSoftenerAlert.alert_id).in_([a.id for a in payload.alerts]),
            )
        ).all()
    }
    inserted = updated = 0
    for alert in payload.alerts:
        row = existing.get(alert.id)
        if row is None:
            session.add(
                WaterSoftenerAlert(
                    water_softener_id=external_id,
                    alert_id=alert.id,
                    alerted_at=alert.timestamp,
                    type=alert.type,
                    level=alert.level,
                    title=alert.title,
                    message=(alert.message or "")[:1000] or None,
                    details=(alert.details or "")[:1000] or None,
                    is_read=alert.is_read,
                )
            )
            inserted += 1
        elif row.is_read != alert.is_read:
            row.is_read = alert.is_read
            session.add(row)
            updated += 1
    session.commit()
    return WaterSoftenerUpsertResponse(external_id=external_id, inserted=inserted, updated=updated)

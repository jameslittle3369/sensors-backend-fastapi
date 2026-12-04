from fastapi import APIRouter, Depends
from sqlmodel import Session, col, select

from app.deps.db import get_session
from app.models.alarm import (
    ALARM_KEYPAD_LOG_METRIC_FIELDS,
    AlarmCidEvent,
    AlarmKeypadLog,
    AlarmPartition,
    AlarmPartitionLog,
    AlarmTpiMessage,
    AlarmTroubleLog,
    AlarmZone,
    AlarmZoneLog,
)
from app.schemas.alarm import (
    AlarmCidEventRequest,
    AlarmCidEventResponse,
    AlarmKeypadLogRequest,
    AlarmKeypadLogResponse,
    AlarmPartitionLogRequest,
    AlarmPartitionLogResponse,
    AlarmTpiMessageRequest,
    AlarmTpiMessageResponse,
    AlarmTroubleLogRequest,
    AlarmTroubleLogResponse,
    AlarmZoneLogRequest,
    AlarmZoneLogResponse,
)

router = APIRouter(tags=["alarm"])

_ZONE_EVENT_FIELDS = {
    "open": ("current_open", "open"),
    "restored": ("current_open", "open"),
    "fault": ("current_fault", "fault"),
    "fault_restore": ("current_fault", "fault"),
    "alarm": ("current_alarm", "alarm"),
    "alarm_restore": ("current_alarm", "alarm"),
    "tamper": ("current_tamper", "tamper"),
    "tamper_restore": ("current_tamper", "tamper"),
    "low_battery": ("current_low_battery", "low_battery"),
    "low_battery_restore": ("current_low_battery", "low_battery"),
}


@router.post("/alarm-zones/{external_id}/log", response_model=AlarmZoneLogResponse)
def log_alarm_zone(
    external_id: str,
    payload: AlarmZoneLogRequest,
    session: Session = Depends(get_session),
) -> AlarmZoneLogResponse:
    zone = session.get(AlarmZone, external_id)
    if zone is None:
        zone = AlarmZone(external_id=external_id, name=payload.name, zone_type=payload.zone_type)
        session.add(zone)
        session.commit()

    last_log = session.exec(
        select(AlarmZoneLog)
        .where(AlarmZoneLog.zone_id == external_id)
        .order_by(col(AlarmZoneLog.id).desc())
    ).first()
    if last_log is not None and last_log.event == payload.event:
        return AlarmZoneLogResponse(external_id=external_id, created=False)

    zone.name = payload.name
    zone.zone_type = payload.zone_type
    field_name, active_value = _ZONE_EVENT_FIELDS.get(payload.event, (None, None))
    if field_name is not None:
        setattr(zone, field_name, payload.event == active_value)
    session.add(zone)

    session.add(AlarmZoneLog(zone_id=external_id, event=payload.event))
    session.commit()
    return AlarmZoneLogResponse(external_id=external_id, created=True)


@router.post("/alarm-partitions/{external_id}/log", response_model=AlarmPartitionLogResponse)
def log_alarm_partition(
    external_id: str,
    payload: AlarmPartitionLogRequest,
    session: Session = Depends(get_session),
) -> AlarmPartitionLogResponse:
    partition = session.get(AlarmPartition, external_id)
    if partition is None:
        partition = AlarmPartition(external_id=external_id, name=payload.name)
        session.add(partition)
        session.commit()

    last_log = session.exec(
        select(AlarmPartitionLog)
        .where(AlarmPartitionLog.partition_id == external_id)
        .order_by(col(AlarmPartitionLog.id).desc())
    ).first()
    if last_log is not None and last_log.status == payload.status:
        return AlarmPartitionLogResponse(external_id=external_id, created=False)

    partition.name = payload.name
    partition.current_status = payload.status
    session.add(partition)

    session.add(AlarmPartitionLog(partition_id=external_id, status=payload.status))
    session.commit()
    return AlarmPartitionLogResponse(external_id=external_id, created=True)


TROUBLE_RESTORED_SUFFIX = "_restored"


@router.post("/alarm-trouble/log", response_model=AlarmTroubleLogResponse)
def log_alarm_trouble(
    payload: AlarmTroubleLogRequest,
    session: Session = Depends(get_session),
) -> AlarmTroubleLogResponse:
    # Dedup per condition: "ac_trouble" and "ac_trouble_restored" share a
    # history, independent of other conditions, so two active troubles
    # don't alternate past each other's dedup.
    base = payload.condition.removesuffix(TROUBLE_RESTORED_SUFFIX)
    restored = base + TROUBLE_RESTORED_SUFFIX
    last_log = session.exec(
        select(AlarmTroubleLog)
        .where(col(AlarmTroubleLog.condition).in_([base, restored]))
        .order_by(col(AlarmTroubleLog.id).desc())
    ).first()
    if last_log is not None and last_log.condition == payload.condition:
        return AlarmTroubleLogResponse(created=False)
    # A restore with no trouble ever logged has nothing to restore. The app
    # sends one per clear condition after each reconnect, so this is common.
    if last_log is None and payload.condition == restored:
        return AlarmTroubleLogResponse(created=False)

    session.add(AlarmTroubleLog(condition=payload.condition))
    session.commit()
    return AlarmTroubleLogResponse(created=True)


@router.post(
    "/alarm-partitions/{external_id}/keypad", response_model=AlarmKeypadLogResponse
)
def log_alarm_keypad(
    external_id: str,
    payload: AlarmKeypadLogRequest,
    session: Session = Depends(get_session),
) -> AlarmKeypadLogResponse:
    partition = session.get(AlarmPartition, external_id)
    if partition is None:
        partition = AlarmPartition(external_id=external_id, name=payload.name)
    partition.name = payload.name
    session.add(partition)
    session.commit()

    last_log = session.exec(
        select(AlarmKeypadLog)
        .where(AlarmKeypadLog.partition_id == external_id)
        .order_by(col(AlarmKeypadLog.id).desc())
    ).first()
    if last_log is not None and all(
        getattr(last_log, field) == getattr(payload, field)
        for field in ALARM_KEYPAD_LOG_METRIC_FIELDS
    ):
        return AlarmKeypadLogResponse(external_id=external_id, created=False)

    session.add(
        AlarmKeypadLog(
            partition_id=external_id,
            **{field: getattr(payload, field) for field in ALARM_KEYPAD_LOG_METRIC_FIELDS},
        )
    )
    session.commit()
    return AlarmKeypadLogResponse(external_id=external_id, created=True)


# Standard Ademco Contact ID event codes (SIA DC-05). Codes not listed
# here are still stored, with a null description.
CID_DESCRIPTIONS: dict[int, str] = {
    100: "Medical", 101: "Personal emergency", 110: "Fire", 111: "Smoke",
    113: "Water flow", 114: "Heat", 120: "Panic", 121: "Duress",
    122: "Silent panic", 123: "Audible panic", 130: "Burglary",
    131: "Perimeter", 132: "Interior", 133: "24 hour burglary",
    134: "Entry/exit", 135: "Day/night", 137: "Tamper",
    139: "Burglary verified", 144: "Sensor tamper",
    145: "Expansion module tamper", 150: "24 hour non-burglary",
    154: "Water leakage", 158: "High temperature", 162: "Carbon monoxide",
    300: "System trouble", 301: "AC loss", 302: "Low system battery",
    305: "System reset", 306: "Panel program change",
    309: "Battery test failure", 321: "Bell 1 trouble",
    333: "Expansion module failure", 344: "RF receiver jam",
    350: "Communication trouble", 351: "Telco 1 fault",
    353: "Long range radio trouble", 354: "Failure to communicate",
    373: "Fire trouble", 380: "Sensor trouble",
    381: "Loss of RF supervision", 383: "Sensor tamper",
    384: "RF low battery", 400: "Open/close", 401: "Open/close by user",
    403: "Automatic open/close", 406: "Cancel", 407: "Remote arm/disarm",
    408: "Quick arm", 409: "Keyswitch open/close", 441: "Armed stay",
    442: "Keyswitch armed stay", 570: "Zone bypass", 571: "Fire bypass",
    573: "Burglary bypass", 574: "Group bypass", 601: "Manual test",
    602: "Periodic test", 607: "Walk test mode", 623: "Event log 80% full",
    625: "Time/date reset", 627: "Program mode entry",
    628: "Program mode exit",
}


@router.post("/alarm-cid/events", response_model=AlarmCidEventResponse)
def log_alarm_cid_event(
    payload: AlarmCidEventRequest,
    session: Session = Depends(get_session),
) -> AlarmCidEventResponse:
    event = AlarmCidEvent(
        **payload.model_dump(), description=CID_DESCRIPTIONS.get(payload.code)
    )
    session.add(event)
    session.commit()
    session.refresh(event)
    return AlarmCidEventResponse(id=event.id, description=event.description, created=True)


@router.post("/alarm-tpi/messages", response_model=AlarmTpiMessageResponse)
def log_alarm_tpi_message(
    payload: AlarmTpiMessageRequest,
    session: Session = Depends(get_session),
) -> AlarmTpiMessageResponse:
    message = AlarmTpiMessage(**payload.model_dump())
    session.add(message)
    session.commit()
    session.refresh(message)
    return AlarmTpiMessageResponse(id=message.id, created=True)

from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException
from sqlmodel import Session

from app.deps.db import get_session
from app.models.rtl433 import Rtl433Packet
from app.schemas.rtl433 import Rtl433PacketResponse

router = APIRouter(tags=["rtl433"])


def _as_int(value: Any) -> int | None:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _as_float(value: Any) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _as_str(value: Any) -> str | None:
    return str(value) if value is not None else None


@router.post("/rtl433/packets", response_model=Rtl433PacketResponse)
def log_rtl433_packet(
    # The raw rtl_433 JSON line, unmodified -- decoders vary too much in
    # which fields they emit to model as a fixed schema. Only "model" is
    # required; everything else is extracted best-effort below.
    payload: dict[str, Any] = Body(...),
    session: Session = Depends(get_session),
) -> Rtl433PacketResponse:
    if payload.get("model") is None:
        raise HTTPException(status_code=422, detail="rtl_433 packet has no model")
    battery_ok = payload.get("battery_ok")
    packet = Rtl433Packet(
        model=str(payload["model"]),
        sensor_id=_as_str(payload.get("id")),
        channel=_as_str(payload.get("channel")),
        protocol=_as_int(payload.get("protocol")),
        message_type=_as_int(payload.get("message_type")),
        sequence_num=_as_int(payload.get("sequence_num")),
        battery_ok=bool(battery_ok) if battery_ok is not None else None,
        rssi=_as_float(payload.get("rssi")),
        snr=_as_float(payload.get("snr")),
        noise=_as_float(payload.get("noise")),
        # FSK decoders report freq1/freq2 instead of a single freq.
        freq_mhz=_as_float(payload.get("freq", payload.get("freq1"))),
        mod=_as_str(payload.get("mod")),
        payload=payload,
    )
    session.add(packet)
    session.commit()
    session.refresh(packet)
    return Rtl433PacketResponse(id=packet.id, created=True)

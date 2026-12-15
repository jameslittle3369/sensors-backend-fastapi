from datetime import datetime
from typing import Any

from pydantic import BaseModel


class WaterSoftenerLogRequest(BaseModel):
    """What sensors-apps/iqua-softener posts every poll: iQua's raw data,
    unchanged. The backend picks out and scales the readings, so a scaling
    fix never needs a poller redeploy and the raw stays reprocessable."""

    name: str  # iQua nickname
    device_id: str | None = None
    system_type: str | None = None
    is_online: bool | None = None
    # GET /devices/{id}/properties, flattened to name -> value (unscaled).
    properties: dict[str, Any] = {}
    # GET /devices/{id}/enriched-data -> water_treatment.
    enriched: dict[str, Any] = {}
    # GET /devices/{id}/settings, flattened to name -> current_value.
    settings: dict[str, Any] | None = None


class WaterSoftenerLogResponse(BaseModel):
    external_id: str
    created: bool  # False when skipped due to dedup (nothing changed)


class WaterSoftenerRegenerationIn(BaseModel):
    id: str
    start_time: datetime | None = None
    end_time: datetime | None = None


class WaterSoftenerRegenerationsRequest(BaseModel):
    events: list[WaterSoftenerRegenerationIn]


class WaterSoftenerAlertIn(BaseModel):
    id: str
    timestamp: datetime
    type: str
    level: str | None = None
    title: str | None = None
    message: str | None = None
    details: str | None = None
    is_read: bool | None = None


class WaterSoftenerAlertsRequest(BaseModel):
    alerts: list[WaterSoftenerAlertIn]


class WaterSoftenerUpsertResponse(BaseModel):
    external_id: str
    inserted: int
    updated: int

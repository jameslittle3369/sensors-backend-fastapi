from typing import Any

from pydantic import BaseModel


class AlarmZoneLogRequest(BaseModel):
    name: str
    zone_type: str
    event: str


class AlarmZoneLogResponse(BaseModel):
    external_id: str
    created: bool  # False when skipped due to dedup (unchanged event)


class AlarmPartitionLogRequest(BaseModel):
    name: str
    status: str


class AlarmPartitionLogResponse(BaseModel):
    external_id: str
    created: bool  # False when skipped due to dedup (unchanged status)


class AlarmTroubleLogRequest(BaseModel):
    condition: str


class AlarmTroubleLogResponse(BaseModel):
    created: bool  # False when skipped due to dedup (unchanged condition)


class AlarmKeypadLogRequest(BaseModel):
    name: str  # partition name, upserted like the partition-status route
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
    zone_or_user: str | None = None
    beep: int | None = None
    display_text: str | None = None


class AlarmKeypadLogResponse(BaseModel):
    external_id: str
    created: bool  # False when skipped due to dedup (nothing changed)


class AlarmCidEventRequest(BaseModel):
    qualifier: int
    code: int
    partition: int | None = None
    zone_or_user: int | None = None
    raw: str


class AlarmCidEventResponse(BaseModel):
    id: int
    description: str | None
    created: bool  # always True -- CID events are never deduplicated


class AlarmTpiMessageRequest(BaseModel):
    command: str
    data: str
    payload: dict[str, Any] = {}


class AlarmTpiMessageResponse(BaseModel):
    id: int
    created: bool  # always True -- raw messages are never deduplicated

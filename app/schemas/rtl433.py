from pydantic import BaseModel


class Rtl433PacketResponse(BaseModel):
    id: int
    created: bool  # always True -- packets are never deduplicated

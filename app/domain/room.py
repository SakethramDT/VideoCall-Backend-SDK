from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class Room:
    id: str
    tenant_id: str
    created_by: str
    status: str
    max_participants: int
    created_at: datetime
    ended_at: Optional[datetime] = None


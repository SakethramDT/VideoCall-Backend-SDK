from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class Participant:
    id: str
    room_id: str
    tenant_id: str
    user_id: str
    role: str
    joined_at: datetime
    left_at: Optional[datetime] = None

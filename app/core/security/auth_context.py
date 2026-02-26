from typing import List
from pydantic import BaseModel


class AuthContext(BaseModel):
    tenant_id: str
    external_user_id: str
    role: str
    permissions: List[str]

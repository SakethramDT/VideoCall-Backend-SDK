from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    environment: str = "development"

    database_url: str
    redis_url: str

    video_jwt_issuer: str
    video_jwt_private_key: str
    video_jwt_public_key: str

    stun_servers: str = "stun:stun.l.google.com:19302,stun:stun1.l.google.com:19302"
    turn_url: str | None = None
    turn_username_secret: str | None = None
    turn_ttl_seconds: int = 600    

    auth_disabled : bool =False
    media_base_url: str = "http://127.0.0.1:3000"
    web_static_dir: str = "./web"
    chat_enabled: bool = True
    chat_use_redis: bool = True
    chat_redis_channel_prefix: str = "vc:chat:room:"
    chat_max_message_length: int = 2000

    @property
    def stun_server_list(self) -> list[str]:
        servers = [s.strip() for s in self.stun_servers.split(",") if s.strip()]
        if servers:
            return servers
        return ["stun:stun.l.google.com:19302"]

    class Config:
        env_file = ".env"
        extra = "forbid"


settings = Settings()

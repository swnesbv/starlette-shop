import jwt

from starlette.authentication import (
    AuthenticationBackend,
    AuthCredentials,
    BaseUser,
)


class JwtUser(BaseUser):
    def __init__(self, username: str, user_id: int, email: str) -> None:
        self.username = username
        self.user_id = user_id
        self.email = email

    @property
    def is_authenticated(self) -> bool:
        return True

    @property
    def display_name(self) -> str:
        return self.username

    def __str__(self) -> str:
        return f"user: username={self.username}, id={self.user_id}, email={self.email}"


class JwtBackend(AuthenticationBackend):
    def __init__(self, key: str, algorithm: str):
        self.key = key
        self.algorithm = algorithm

    async def authenticate(self, conn):
        token = conn.cookies.get("visited")
        if not token:
            return None
        try:
            payload = jwt.decode(token, key=str(self.key), algorithms=[self.algorithm])
        except jwt.InvalidTokenError:
            return None
        # принимаем только сессионные токены
        if payload.get("scope") != "visited" or not payload.get("user_id"):
            return None
        return (
            AuthCredentials(["authenticated"]),
            JwtUser(
                username=payload.get("name", ""),
                user_id=payload["user_id"],
                email=payload.get("email", ""),
            ),
        )

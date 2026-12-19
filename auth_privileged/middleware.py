import jwt

from starlette.authentication import AuthenticationError, AuthCredentials, BaseUser

from .auth import AuthenticationBackend


class PrivilegedUser(BaseUser):
    def __init__(self, prv_key: str) -> None:
        self.prv_key = prv_key

    @property
    def is_authenticated(self) -> bool:
        return True

    @property
    def display_name(self) -> str:
        return str(self.prv_key)

    @property
    def identity(self) -> str:
        return str(self.prv_key)

    def __str__(self) -> str:
        return f"prv: prv_key={self.prv_key}"


class PrivilegedBackend(AuthenticationBackend):
    def __init__(self, key: str, algorithm: str):
        self.key = key
        self.algorithm = algorithm

    async def auth_privileged(self, conn):
        token = conn.cookies.get("privileged")
        if not token:
            return None
        try:
            payload = jwt.decode(token, key=self.key, algorithms=[self.algorithm])
        except jwt.InvalidTokenError:
            return None
        if not payload.get("prv_key"):
            return None
        return (
            AuthCredentials(["auth_prv"]),
            PrivilegedUser(prv_key=payload["prv_key"]),
        )

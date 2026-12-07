import time

import jwt
from pwdlib import PasswordHash

from app.core.config import settings

ALGORITHM = "HS256"
password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return password_hash.verify(password, hashed)


def create_access_token(id_of_users: int) -> str:
    # exp в JWT — это число секунд с 1 января 1970 года (UTC)
    expire = int(time.time()) + settings.access_token_expire_minutes * 60
    payload = {"sub": str(id_of_users), "exp": expire}
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def decode_access_token(token: str) -> int | None:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return None
    sub = payload.get("sub")
    if not isinstance(sub, str) or not sub:
        return None
    id_of_users = 0
    for char in sub:
        if char < "0" or char > "9":
            return None
        id_of_users = id_of_users * 10 + (ord(char) - ord("0"))
    return id_of_users if id_of_users > 0 else None

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError

ph = PasswordHasher()

def hash_password(raw_password: str) -> str:
    return ph.hash(raw_password)

def verify_password(*, hash: str, raw_password: str) -> bool:
    try:
        return ph.verify(hash, raw_password)
    except:
        return False

DUMMY_HASH = ph.hash("dummy")
import hashlib
import hmac
import secrets


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    result = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600_000)
    return f"{salt.hex()}:{result.hex()}"


def verify_password(password: str, expected: str) -> bool:
    try:
        salt, _ = expected.split(":")
        return hmac.compare_digest(hash_password(password, bytes.fromhex(salt)), expected)
    except ValueError:
        return False


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()

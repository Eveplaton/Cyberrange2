"""密码哈希、JWT、flag 加解密与脱敏。"""
import base64
import hashlib
import hmac
import secrets
import time

import jwt


# --------------------------------------------------------------------------- 密码
def hash_password(password: str, salt: str | None = None) -> str:
    """scrypt + 随机 16 字节盐，返回「盐:摘要」。"""
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1).hex()
    return f'{salt}:{digest}'


def verify_password(password: str, stored: str) -> bool:
    """取出旧盐重算并常量时间比较。"""
    salt = stored.partition(':')[0]
    return hmac.compare_digest(hash_password(password, salt), stored)


# --------------------------------------------------------------------------- JWT
def create_token(user_id: int, token_version: int, session_key: str) -> str:
    now = int(time.time())
    return jwt.encode(
        {'sub': str(user_id), 'ver': int(token_version or 0), 'iat': now, 'exp': now + 28800},
        session_key, algorithm='HS256')


def decode_token(token: str, session_key: str) -> tuple[int, int] | None:
    try:
        payload = jwt.decode(token, session_key, algorithms=['HS256'])
        return int(payload['sub']), int(payload.get('ver', 0))
    except Exception:
        return None


# --------------------------------------------------------------------------- Flag
def _flag_key(challenge_id: int, session_key: str) -> bytes:
    return hmac.new(session_key.encode(), f'flag-key:{challenge_id}'.encode(), hashlib.sha256).digest()


def _keystream(key: bytes, nonce: bytes, length: int) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < length:
        out.extend(hmac.new(key, nonce + counter.to_bytes(4, 'big'), hashlib.sha256).digest())
        counter += 1
    return bytes(out[:length])


def encrypt_flag(plain: str, challenge_id: int, session_key: str) -> str:
    key = _flag_key(challenge_id, session_key)
    nonce = secrets.token_bytes(12)
    data = plain.encode('utf-8')
    cipher = bytes(a ^ b for a, b in zip(data, _keystream(key, nonce, len(data))))
    return base64.urlsafe_b64encode(nonce + cipher).decode()


def decrypt_flag(stored: str, challenge_id: int, session_key: str) -> str:
    raw = base64.urlsafe_b64decode(stored.encode())
    nonce, cipher = raw[:12], raw[12:]
    key = _flag_key(challenge_id, session_key)
    data = bytes(a ^ b for a, b in zip(cipher, _keystream(key, nonce, len(cipher))))
    return data.decode('utf-8')


def flag_hash(plain: str) -> str:
    """静态 flag 只存摘要（sha256）。"""
    return hashlib.sha256(plain.encode('utf-8')).hexdigest()


def mask_value(value: str) -> str:
    """提交日志脱敏：仅保留首尾。"""
    if len(value) <= 6:
        return '***'
    return f'{value[:3]}***{value[-2:]}'

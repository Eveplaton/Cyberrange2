"""security：密码哈希、JWT、flag 加解密、脱敏。"""
from app.security import (
    create_token,
    decode_token,
    decrypt_flag,
    encrypt_flag,
    flag_hash,
    hash_password,
    mask_value,
    verify_password,
)

SESSION_KEY = 'test-session-key-0123456789abcdef0123456789abcdef'


def test_password_hash_unique_and_verifies():
    h1 = hash_password('secret123')
    h2 = hash_password('secret123')
    assert h1 != h2  # 相同明文 → 不同盐 → 不同密文
    assert ':' in h1
    assert verify_password('secret123', h1)
    assert verify_password('secret123', h2)
    assert not verify_password('wrong', h1)


def test_token_roundtrip_and_reject():
    token = create_token(7, 3, SESSION_KEY)
    assert decode_token(token, SESSION_KEY) == (7, 3)
    assert decode_token('bad-token', SESSION_KEY) is None
    assert decode_token(token, 'another-key') is None


def test_flag_encrypt_roundtrip():
    plain = 'flag{hello-world}'
    cipher = encrypt_flag(plain, 5, SESSION_KEY)
    assert plain not in cipher  # 密文不含明文
    assert decrypt_flag(cipher, 5, SESSION_KEY) == plain


def test_flag_hash_and_mask():
    assert flag_hash('a') == flag_hash('a')
    assert flag_hash('a') != flag_hash('b')
    assert mask_value('flag{secret-value}') == 'fla***e}'
    assert mask_value('abc') == '***'

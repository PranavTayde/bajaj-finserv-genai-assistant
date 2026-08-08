from __future__ import annotations
import base64, hashlib, hmac, json, os, time
from fastapi import HTTPException

SECRET = os.getenv('SESSION_SECRET', 'prototype-only-change-me')
DEMO_PASSCODE = os.getenv('DEMO_PASSCODE', 'demo123')


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip('=')

def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + '=' * (-len(s) % 4))

def issue(mobile: str, ttl: int = 3600) -> str:
    payload = {'mobile': str(mobile), 'exp': int(time.time()) + ttl}
    body = _b64(json.dumps(payload, separators=(',', ':')).encode())
    sig = _b64(hmac.new(SECRET.encode(), body.encode(), hashlib.sha256).digest())
    return f'{body}.{sig}'

def verify(token: str) -> str:
    try:
        body, sig = token.split('.', 1)
        expected = _b64(hmac.new(SECRET.encode(), body.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, expected):
            raise ValueError
        payload = json.loads(_unb64(body))
        if payload['exp'] < time.time():
            raise ValueError
        return str(payload['mobile'])
    except Exception:
        raise HTTPException(401, 'Invalid or expired session')

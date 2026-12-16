"""Minimal Cube REST client: sign a token with the API secret, run a query, return rows."""

import base64
import hashlib
import hmac
import json
import os
import time
import urllib.request


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def token(secret: str | None = None) -> str:
    secret = secret or os.getenv("CUBEJS_API_SECRET", "local-dev-secret")
    header = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    payload = _b64(json.dumps({"iat": int(time.time()), "exp": int(time.time()) + 3600}).encode())
    signature = hmac.new(secret.encode(), f"{header}.{payload}".encode(), hashlib.sha256).digest()
    return f"{header}.{payload}.{_b64(signature)}"


def load(query: dict, url: str | None = None, timeout: int = 60) -> list[dict]:
    """Run a Cube query. Cube answers 'Continue wait' while it works; poll until data."""
    url = url or os.getenv("CUBE_URL", "http://localhost:4000")
    body = json.dumps({"query": query}).encode()
    deadline = time.time() + timeout
    while True:
        req = urllib.request.Request(
            f"{url}/cubejs-api/v1/load",
            data=body,
            headers={"Authorization": token(), "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            result = json.load(resp)
        if result.get("error") == "Continue wait" and time.time() < deadline:
            time.sleep(0.5)
            continue
        if "error" in result:
            raise RuntimeError(result["error"])
        return result["data"]

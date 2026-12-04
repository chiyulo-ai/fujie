"""anthropic_api
用途：Anthropic API 呼叫的共用零件：讀金鑰檔、送 1 次 HTTP 請求（不重試，錯誤訊息遮掉金鑰）、算花費；不含任何業務數字。
用法：import anthropic_api as AA; key = AA.read_key(path); AA.request("POST", url, key, version, body, timeout); AA.cost(tin, tout, pin, pout, factor)
結束碼：零件，不單獨執行（無 CLI）
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from pathlib import Path


class ApiError(Exception):
    pass


def scrub(text: str, key: str) -> str:
    return text.replace(key, "***") if key else text


def read_key(path: Path) -> str:
    """Key file content, stripped. Caller checks existence first and never prints the value."""
    return Path(path).read_text(encoding="utf-8-sig").strip()


def headers(key: str, version: str, auth: str = "x-api-key") -> dict:
    """auth: 'x-api-key' (API key, per official curl examples) or 'bearer'."""
    h = {"anthropic-version": version, "content-type": "application/json"}
    if auth == "bearer":
        h["Authorization"] = "Bearer " + key
    else:
        h["x-api-key"] = key
    return h


def request_raw(method: str, url: str, key: str, version: str, body: dict | None = None,
                timeout: float = 120, auth: str = "x-api-key") -> bytes:
    """Exactly one request; no retry. Raises ApiError whose text never contains the key."""
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers=headers(key, version, auth))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        raise ApiError(scrub(f"HTTP {e.code} {e.read().decode('utf-8', 'replace')[:300]}", key)) from None
    except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError) as e:
        raise ApiError(scrub(f"{type(e).__name__} {e}", key)) from None


def request(method: str, url: str, key: str, version: str, body: dict | None = None,
            timeout: float = 120, auth: str = "x-api-key") -> dict:
    raw = request_raw(method, url, key, version, body, timeout, auth)
    try:
        return json.loads(raw.decode("utf-8"))
    except ValueError as e:
        raise ApiError(f"回應不是 JSON：{e}") from None


def cost(in_tok: int, out_tok: int, price_in: float, price_out: float, factor: float = 1.0) -> float:
    """USD; prices are per million tokens; factor 0.5 for the batch discount."""
    return (in_tok * float(price_in) + out_tok * float(price_out)) * factor / 1e6

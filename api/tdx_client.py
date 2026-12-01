
import os
import time
import requests

from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

TOKEN_URL = (
    "https://tdx.transportdata.tw/auth/realms/"
    "TDXConnect/protocol/openid-connect/token"
)

BASE_URL = "https://tdx.transportdata.tw/api/basic"

_access_token = None
_expire_time = 0


def get_access_token():

    global _access_token, _expire_time

    # Token 尚未過期，直接重複使用
    if _access_token and time.monotonic() < _expire_time:
        return _access_token

    client_id = os.getenv("TDX_CLIENT_ID")
    client_secret = os.getenv("TDX_CLIENT_SECRET")

    if not client_id or not client_secret:
        raise RuntimeError("找不到 TDX API 金鑰")

    response = requests.post(
        TOKEN_URL,
        data={
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret
        },
        timeout=30
    )

    response.raise_for_status()

    data = response.json()

    _access_token = data["access_token"]

    _expire_time = (
        time.monotonic()
        + int(data.get("expires_in", 300))
        - 30
    )

    return _access_token


def tdx_get(endpoint, params=None):

    global _access_token

    url = f"{BASE_URL}/{endpoint.lstrip('/')}"

    query = {"$format": "JSON"}
    query.update(params or {})

    for attempt in range(2):

        headers = {
            "Authorization": f"Bearer {get_access_token()}"
        }

        response = requests.get(
            url,
            headers=headers,
            params=query,
            timeout=60
        )

        # Token 失效時重新取得一次
        if response.status_code == 401 and attempt == 0:
            _access_token = None
            continue

        response.raise_for_status()

        return response.json()

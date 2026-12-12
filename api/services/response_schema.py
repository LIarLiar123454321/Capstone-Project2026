"""Shared JSON contract. Missing values remain None (JSON null)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, JsonValue, model_validator

TAIWAN_TZ = timezone(timedelta(hours=8))


class APIError(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    code: str
    message: str


class APIResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    success: bool
    source: Literal["CWA", "Google Routes", "TDX", "OSM"]
    data_type: Literal["weather", "route", "youbike", "place"]
    fetched_at: str
    data: JsonValue = None
    error: APIError | None = None

    @model_validator(mode="after")
    def check_contract(self):
        dt = datetime.fromisoformat(self.fetched_at.replace("Z", "+00:00"))
        if dt.tzinfo is None or dt.utcoffset() is None:
            raise ValueError("fetched_at requires a timezone")
        if self.success:
            if self.error is not None or self.data is None:
                raise ValueError("success requires data and no error")
        elif self.error is None or self.data is not None:
            raise ValueError("failure requires error and null data")
        return self


def success_response(source: str, data_type: str, data: JsonValue) -> dict:
    return APIResponse(success=True, source=source, data_type=data_type,
                       fetched_at=datetime.now(TAIWAN_TZ).isoformat(),
                       data=data).model_dump(mode="json")


def error_response(source: str, data_type: str, code: str, message: str) -> dict:
    # On failure this is the time the query attempt completed, not source freshness.
    return APIResponse(success=False, source=source, data_type=data_type,
                       fetched_at=datetime.now(TAIWAN_TZ).isoformat(),
                       error=APIError(code=code, message=message)).model_dump(mode="json")

"""Profile router."""
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ..auth import get_current_user
from ..db import (connect, get_profile_row, profile_is_complete, profile_to_dict,
                  upsert_profile)
from ..site_settings import get_site_settings

router = APIRouter(prefix="/api/profile", tags=["profile"])


_Short = Annotated[str, Field(max_length=100)]
_Tag = Annotated[str, Field(max_length=100)]


class ProfileIn(BaseModel):
    name: _Short | None = None
    goal: Annotated[str, Field(max_length=200)] | None = None
    level: Annotated[str, Field(max_length=50)] | None = None
    skills: Annotated[list[_Tag], Field(max_length=50)] | None = None
    time_per_day: Annotated[str, Field(max_length=50)] | None = None
    duration: Annotated[str, Field(max_length=50)] | None = None
    learning_style: _Short | None = None
    language: Annotated[str, Field(max_length=50)] | None = None
    interests: Annotated[list[_Tag], Field(max_length=50)] | None = None
    experience: Annotated[str, Field(max_length=1000)] | None = None
    summary: Annotated[str, Field(max_length=2000)] | None = None


@router.get("")
def get_profile(user: dict = Depends(get_current_user)):
    conn = connect()
    try:
        p = profile_to_dict(get_profile_row(conn, user["id"]))
        site = get_site_settings(conn)
    finally:
        conn.close()
    if not p or not p.get("goal"):
        # Admin-set defaults pre-fill the Complete Profile form.
        return {"complete": False, "language": site["default_language"],
                "duration": site["default_duration"],
                "time_per_day": site["default_time_per_day"]}
    p["complete"] = profile_is_complete(p)
    return p


@router.post("")
def save_profile(body: ProfileIn, user: dict = Depends(get_current_user)):
    fields = {k: v for k, v in body.model_dump().items() if v is not None}
    conn = connect()
    try:
        saved = upsert_profile(conn, user["id"], fields)
    finally:
        conn.close()
    saved["complete"] = profile_is_complete(saved)
    return saved

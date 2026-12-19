"""Profile router."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ..auth import get_current_user
from ..db import (connect, get_profile_row, profile_is_complete, profile_to_dict,
                  upsert_profile)
from ..site_settings import get_site_settings

router = APIRouter(prefix="/api/profile", tags=["profile"])


class ProfileIn(BaseModel):
    name: str | None = None
    goal: str | None = None
    level: str | None = None
    skills: list[str] | None = None
    time_per_day: str | None = None
    duration: str | None = None
    learning_style: str | None = None
    language: str | None = None
    interests: list[str] | None = None
    experience: str | None = None
    summary: str | None = None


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

"""Roadmaps router: library list/detail, generate, current."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..auth import get_current_user
from ..db import (connect, get_roadmap, get_user_roadmap_slug, roadmap_row_to_dict)
from ..search import clean_roadmap_links
from ..services import generate_roadmap_for_user

router = APIRouter(tags=["roadmaps"])


@router.get("/api/roadmaps")
def list_roadmaps(user: dict = Depends(get_current_user)):
    conn = connect()
    try:
        rows = conn.execute(
            "SELECT * FROM roadmaps WHERE is_library = 1 ORDER BY title").fetchall()
        return [{
            "slug": r["slug"], "title": r["title"], "goal": r["goal"],
            "level": r["level"], "duration": r["duration"],
            "total_days": r["total_days"], "description": r["description"],
        } for r in rows]
    finally:
        conn.close()


@router.get("/api/roadmaps/{slug}")
def get_one(slug: str, user: dict = Depends(get_current_user)):
    conn = connect()
    try:
        rm = get_roadmap(conn, slug)
    finally:
        conn.close()
    if not rm:
        raise HTTPException(status_code=404, detail="Roadmap not found")
    # Already-saved roadmaps clean up on read too: no wrong-field,
    # homepage/channel or duplicate links ever reach the page.
    return clean_roadmap_links(rm)


class GenerateIn(BaseModel):
    goal: str | None = Field(default=None, max_length=500)
    duration: str | None = Field(default=None, max_length=50)


@router.post("/api/roadmap/generate")
async def generate(body: GenerateIn, user: dict = Depends(get_current_user)):
    conn = connect()
    try:
        status, roadmap = await generate_roadmap_for_user(conn, user["id"], body.goal, duration=body.duration)
    finally:
        conn.close()
    out = {"status": status, "roadmap": roadmap}
    if status == "template":
        out["template"] = True
    return out


@router.get("/api/roadmap")
def current_roadmap(user: dict = Depends(get_current_user)):
    conn = connect()
    try:
        cur = get_user_roadmap_slug(conn, user["id"])
        if not cur or not cur.get("roadmap_slug"):
            return {"roadmap": None}
        return {"roadmap": clean_roadmap_links(
            get_roadmap(conn, cur["roadmap_slug"]))}
    finally:
        conn.close()

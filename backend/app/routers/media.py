"""Serves stored images at /media/{key}. The bucket stays private; this route streams the (already small) object. Keys
are random and content never changes, so the response is cached for a year. Public on purpose — an image URL is a
capability: only someone given the unguessable link can fetch it."""
from fastapi import APIRouter, HTTPException, Response

from .. import storage

router = APIRouter(tags=["media"])


@router.get("/media/{key:path}")
def media(key: str):
    got = storage.get(key)
    if not got:
        raise HTTPException(404, "Not found")
    data, content_type = got
    return Response(content=data, media_type=content_type,
                    headers={"Cache-Control": "public, max-age=31536000, immutable"})

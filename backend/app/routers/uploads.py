"""Image uploads (F15 banner, logos, avatars, ID-card photos, gallery, selfies). The image is resized + compressed
server-side and stored; this returns its /media URL, which the caller then saves on the relevant record. Keeping it
generic means one small, well-tested path handles every image in the app."""
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from .. import storage
from ..auth import audit, require
from ..db import get_db
from ..deps import get_school
from ..models import Role, User

router = APIRouter(prefix="/uploads", tags=["uploads"])

# Teachers and above may upload; students/parents don't need to in this phase (avoids anonymous storage fill).
UPLOADERS = (Role.principal, Role.vice_principal, Role.coordinator, Role.teacher)
# /media is public-by-capability (an unguessable key), so this endpoint only accepts images that are meant to be shown
# openly in the app. ID-card photos and check-in selfies are personal; they ship with their own features (F21/F22),
# which will serve them behind authentication — their resize specs stay in storage.SPECS, ready for that.
KINDS = {"banner", "logo", "avatar", "gallery"}


@router.get("/hint")
def hint(kind: str = "banner", user: User = Depends(require(*UPLOADERS))):
    k = kind if kind in KINDS else "banner"
    return {"kind": k, "recommended": storage.recommended(k)}


@router.post("/image")
def upload_image(kind: str = Form("banner"), file: UploadFile = File(...),
                 user: User = Depends(require(*UPLOADERS)), db: Session = Depends(get_db)):
    if kind not in KINDS:
        raise HTTPException(400, "Unknown image type")
    data = file.file.read()
    try:
        url = storage.store_image(get_school(db, user).code, kind, data)
    except ValueError as e:
        raise HTTPException(400, str(e))
    audit(db, user, "image.uploaded", kind)
    db.commit()
    return {"url": url, "recommended": storage.recommended(kind)}

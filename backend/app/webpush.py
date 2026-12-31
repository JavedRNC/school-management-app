"""Web Push (VAPID) for the installable PWA — the browser counterpart of the FCM path in push.py.

Needs VAPID_PRIVATE_KEY (PEM), VAPID_PUBLIC_KEY (base64url application-server key, handed to the browser) and
VAPID_SUBJECT (e.g. mailto:you@example.com) in the environment. Without them every send is a quiet no-op, exactly
like FCM, so the app never depends on push being configured."""
import json
import logging
import os

from sqlalchemy import delete, select

log = logging.getLogger("webpush")
# A push service that stops answering must not hold the sending thread forever (the same idea as push.py's 8 s for FCM).
PUSH_TIMEOUT_S = 10


def public_key() -> str:
    """The VAPID application-server key the browser needs to subscribe. Empty string when not configured."""
    return os.getenv("VAPID_PUBLIC_KEY", "").strip()


def configured() -> bool:
    return bool(os.getenv("VAPID_PRIVATE_KEY", "").strip() and os.getenv("VAPID_SUBJECT", "").strip())


def deliver(user_ids: list[int], title: str, body: str, data: dict) -> None:
    """Send a Web Push to every PWA subscription of these users. Prunes subscriptions the push service has dropped."""
    if not configured() or not user_ids:
        return
    from pywebpush import WebPushException, webpush

    from .db import SessionLocal
    from .models import WebPushSubscription
    priv = os.getenv("VAPID_PRIVATE_KEY")
    claims = {"sub": os.getenv("VAPID_SUBJECT", "").strip()}
    payload = json.dumps({"title": title[:120], "body": body[:400], **({"url": data["url"]} if data.get("url") else {})})
    try:
        with SessionLocal() as db:                 # read the rows, then release the connection before the slow sending
            subs = list(db.scalars(select(WebPushSubscription).where(WebPushSubscription.user_id.in_(user_ids)).limit(500)))
        if not subs:
            return
        gone: list[int] = []
        for s in subs:
            try:
                webpush(subscription_info={"endpoint": s.endpoint, "keys": {"p256dh": s.p256dh, "auth": s.auth}},
                        data=payload, vapid_private_key=priv, vapid_claims=dict(claims), ttl=3600,
                        timeout=PUSH_TIMEOUT_S)
            except WebPushException as e:
                if getattr(e.response, "status_code", None) in (404, 410):      # subscription no longer exists
                    gone.append(s.id)
                else:
                    log.warning("web push send failed: %s", e)
            except Exception:  # noqa: BLE001
                log.exception("web push send error")
        if gone:
            with SessionLocal() as db:
                db.execute(delete(WebPushSubscription).where(WebPushSubscription.id.in_(gone)))
                db.commit()
    except Exception:  # noqa: BLE001 — a notification must never break the request that caused it
        log.exception("web push delivery failed")

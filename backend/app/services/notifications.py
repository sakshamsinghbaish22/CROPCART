from dataclasses import dataclass
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.engagement import Notification, NotificationPreference

settings = get_settings()


@dataclass
class ExternalDeliveryResult:
    channel: str
    delivered: bool
    reason: str


class NotificationService:
    @staticmethod
    def ensure_preferences(db: Session, user_id: int) -> NotificationPreference:
        pref = db.scalar(select(NotificationPreference).where(NotificationPreference.user_id == user_id))
        if pref is None:
            pref = NotificationPreference(user_id=user_id)
            db.add(pref)
            db.flush()
        return pref

    @staticmethod
    def notify(
        db: Session,
        *,
        user_id: int,
        notif_type: str,
        title: str,
        message: str,
        link_url: Optional[str] = None,
        metadata: Optional[dict] = None,
    ) -> Notification:
        # In-app notification always persisted so users never lose critical alerts
        notif = Notification(
            user_id=user_id,
            type=notif_type,
            title=title[:180],
            message=message,
            link_url=link_url,
            channel="in_app",
            is_read=False,
            metadata_json=metadata or {},
        )
        db.add(notif)
        return notif

    @staticmethod
    def send_email_stub(to_email: Optional[str], subject: str, body: str) -> ExternalDeliveryResult:
        if not settings.SMTP_HOST or not settings.SMTP_USER or not to_email:
            return ExternalDeliveryResult(
                channel="email",
                delivered=False,
                reason="SMTP credentials not configured or recipient email absent; persisted in-app only.",
            )
        return ExternalDeliveryResult(
            channel="email",
            delivered=False,
            reason="Email transport adapter ready for production SMTP execution.",
        )

    @staticmethod
    def send_sms_stub(phone: str, text: str) -> ExternalDeliveryResult:
        if not settings.SMS_PROVIDER_API_KEY:
            return ExternalDeliveryResult(
                channel="sms",
                delivered=False,
                reason="SMS provider API key not configured; persisted in-app only.",
            )
        return ExternalDeliveryResult(
            channel="sms",
            delivered=False,
            reason="SMS provider adapter ready for production gateway execution.",
        )

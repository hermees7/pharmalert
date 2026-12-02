"""Construction et envoi des alertes de retour en stock.

Le canal email est le seul du MVP ; `channel` permet d'ajouter SMS ou push plus tard.
"""

import html
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.config import get_settings
from app.connectors import get_connector
from app.models import Notification, User, Watch, utcnow
from app.services.email import send_email
from app.statuses import LABELS_FR, Availability

log = logging.getLogger(__name__)
PARIS = ZoneInfo("Europe/Paris")


def format_paris(dt: datetime) -> str:
    return dt.astimezone(PARIS).strftime("%d/%m/%Y à %H:%M")


def build_message(watch: Watch, previous: str, new: str, at: datetime) -> tuple[str, str, str]:
    med = watch.medication
    connector = get_connector(watch.wholesaler_code)
    wholesaler = connector.name if connector else watch.wholesaler_code
    demo_prefix = "[DÉMO] " if watch.is_demo else ""
    title = "Stock de nouveau disponible" if previous == Availability.STOCK_LIMITE else "Retour en stock"
    subject = f"{demo_prefix}{title} : {med.name.upper()} – CIP {med.cip13}"

    lines = []
    if watch.is_demo:
        lines += [
            "ATTENTION : ALERTE DE DÉMONSTRATION.",
            "Ce statut provient du grossiste DÉMO et est FICTIF. Ne pas en tenir compte pour commander.",
            "",
        ]
    lines += [
        f"Médicament : {med.name}",
        f"Présentation : {med.presentation}",
        f"Code CIP13 : {med.cip13}" + (f" (CIP7 {med.cip7})" if med.cip7 else ""),
        f"Grossiste : {wholesaler}",
        f"Statut précédent : {LABELS_FR[Availability(previous)]}",
        f"Nouveau statut : {LABELS_FR[Availability(new)]}",
        f"Retour en stock constaté le {format_paris(at)}",
    ]
    if watch.order_url:
        lines.append(f"Commander : {watch.order_url}")
    app_url = get_settings().public_app_url
    lines += ["", f"Historique : {app_url}/medicaments/{watch.id}", "",
              "Vous recevez cet email car les alertes sont activées pour ce médicament.",
              f"Gérer vos alertes : {app_url}/tableau-de-bord"]
    text = "\n".join(lines)
    body = "<br>".join(html.escape(line) for line in lines)
    html_body = f"<div style=\"font-family:Arial,sans-serif;font-size:14px;color:#0f172a\">{body}</div>"
    return subject, text, html_body


def notify_back_in_stock(db: Session, watch: Watch, previous: str, new: str, at: datetime) -> Notification | None:
    if not watch.notifications_enabled:
        return None
    user = db.query(User).filter(User.pharmacy_id == watch.pharmacy_id).order_by(User.id).first()
    if user is None:
        return None
    subject, text, html_body = build_message(watch, previous, new, at)
    notification = Notification(
        watch_id=watch.id,
        pharmacy_id=watch.pharmacy_id,
        channel="email",
        recipient=user.notification_email,
        subject=subject,
        previous_status=previous,
        new_status=new,
        is_demo=watch.is_demo,
    )
    db.add(notification)
    try:
        send_email(user.notification_email, subject, text, html_body)
        notification.sent_at = utcnow()
    except Exception as exc:  # l'échec d'envoi ne doit pas bloquer la surveillance
        notification.error = f"{type(exc).__name__}: {exc}"
        log.warning("Échec d'envoi de l'alerte %s : %s", watch.id, type(exc).__name__)
    return notification

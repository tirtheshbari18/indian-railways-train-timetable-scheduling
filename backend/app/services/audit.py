import json
from typing import Any

from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.models.user import User


def record_audit(
    db: Session,
    actor: User | None,
    action: str,
    entity_type: str,
    entity_id: str | None,
    summary: str,
    version_id: int | None = None,
    diff: dict[str, Any] | None = None,
) -> AuditLog:
    entry = AuditLog(
        actor_id=actor.id if actor else None,
        actor_email=actor.email if actor else "system",
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        version_id=version_id,
        summary=summary,
        diff_json=json.dumps(diff, default=str) if diff is not None else None,
    )
    db.add(entry)
    return entry

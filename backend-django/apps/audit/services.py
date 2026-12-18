from apps.audit.models import AuditLog


def record_event(actor, action: str, entity_type: str, entity_id, summary: str, metadata: dict = None) -> AuditLog:
    """Write one audit entry. Called from service layers, inside the same transaction as the change."""
    return AuditLog.objects.create(
        actor=actor if getattr(actor, "pk", None) else None,
        actor_email=getattr(actor, "email", "") or "",
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        summary=summary[:500],
        metadata=metadata or {},
    )

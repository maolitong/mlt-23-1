from datetime import datetime
from sqlalchemy import event
from sqlalchemy.orm import Session
import json

from app.models import AuditLog
from app.database import SessionLocal


AUDIT_TRACKED_TABLES = {
    "collections": [
        "insert",
        "update",
        "delete",
    ],
    "loan_contracts": [
        "insert",
        "update",
        "delete",
    ],
    "exhibitions": [
        "insert",
        "update",
        "delete",
    ],
    "transport_records": [
        "insert",
        "update",
        "delete",
    ],
    "restoration_orders": [
        "insert",
        "update",
        "delete",
    ],
    "warehouse_locations": [
        "update",
    ],
    "dual_signatures": [
        "insert",
        "update",
    ],
}


def get_old_values(mapper, connection, target):
    state = target._sa_instance_state
    old_values = {}
    for attr in mapper.attrs:
        history = state.get_history(attr.key, True)
        if history.has_changes():
            old_value = history.deleted[0] if history.deleted else None
            if hasattr(old_value, "value"):
                old_value = old_value.value
            old_values[attr.key] = str(old_value) if old_value is not None else None
    return old_values


def get_new_values(mapper, connection, target):
    new_values = {}
    for attr in mapper.attrs:
        value = getattr(target, attr.key)
        if hasattr(value, "value"):
            value = value.value
        new_values[attr.key] = str(value) if value is not None else None
    return new_values


def create_audit_log(
    db,
    user_id,
    action,
    table_name,
    record_id,
    old_values,
    new_values,
    ip_address=None,
    user_agent=None,
):
    previous_signature = AuditLog.get_last_signature(db)
    signature = AuditLog.generate_signature(
        user_id, action, table_name, record_id, new_values, previous_signature
    )
    block_hash = AuditLog.generate_signature(
        user_id, action, table_name, record_id, new_values, signature
    )

    audit_log = AuditLog(
        user_id=user_id,
        action=action,
        table_name=table_name,
        record_id=record_id,
        old_values=old_values,
        new_values=new_values,
        ip_address=ip_address,
        user_agent=user_agent,
        signature=signature,
        previous_signature=previous_signature,
        block_hash=block_hash,
    )
    db.add(audit_log)
    db.flush()
    return audit_log


def setup_audit_listeners():
    from app.models import (
        Collection,
        LoanContract,
        Exhibition,
        TransportRecord,
        RestorationOrder,
        WarehouseLocation,
        DualSignature,
        User,
    )
    from app.database import engine

    model_table_map = {
        Collection: "collections",
        LoanContract: "loan_contracts",
        Exhibition: "exhibitions",
        TransportRecord: "transport_records",
        RestorationOrder: "restoration_orders",
        WarehouseLocation: "warehouse_locations",
        DualSignature: "dual_signatures",
    }

    _audit_state = {"last_signature": "genesis"}

    def get_last_signature():
        return _audit_state["last_signature"]

    def set_last_signature(sig):
        _audit_state["last_signature"] = sig

    def init_last_signature():
        from sqlalchemy import text

        with engine.connect() as conn:
            try:
                result = conn.execute(
                    text(
                        "SELECT block_hash FROM audit_logs ORDER BY id DESC LIMIT 1"
                    )
                )
                row = result.fetchone()
                if row:
                    _audit_state["last_signature"] = row[0]
            except Exception:
                pass

    init_last_signature()

    def get_system_user_id():
        from sqlalchemy import text

        with engine.connect() as conn:
            try:
                result = conn.execute(
                    text("SELECT id FROM users WHERE username = 'system' LIMIT 1")
                )
                row = result.fetchone()
                if row:
                    return row[0]
                result = conn.execute(text("SELECT id FROM users ORDER BY id LIMIT 1"))
                row = result.fetchone()
                return row[0] if row else 1
            except Exception:
                return 1

    def insert_audit_log(
        connection,
        user_id,
        action,
        table_name,
        record_id,
        old_values,
        new_values,
    ):
        from sqlalchemy import text
        import json as json_lib

        previous_signature = get_last_signature()
        signature = AuditLog.generate_signature(
            user_id, action, table_name, record_id, new_values, previous_signature
        )
        block_hash = AuditLog.generate_signature(
            user_id, action, table_name, record_id, new_values, signature
        )

        now = datetime.utcnow().isoformat()

        old_json = (
            json_lib.dumps(old_values, default=str) if old_values is not None else None
        )
        new_json = (
            json_lib.dumps(new_values, default=str) if new_values is not None else None
        )

        connection.execute(
            text(
                """
                INSERT INTO audit_logs (
                    user_id, action, table_name, record_id, old_values, new_values,
                    signature, previous_signature, block_hash, created_at, updated_at
                ) VALUES (
                    :user_id, :action, :table_name, :record_id, :old_values, :new_values,
                    :signature, :previous_signature, :block_hash, :created_at, :updated_at
                )
                """
            ),
            {
                "user_id": user_id,
                "action": action,
                "table_name": table_name,
                "record_id": record_id,
                "old_values": old_json,
                "new_values": new_json,
                "signature": signature,
                "previous_signature": previous_signature,
                "block_hash": block_hash,
                "created_at": now,
                "updated_at": now,
            },
        )

        set_last_signature(block_hash)

    for model, table_name in model_table_map.items():
        tracked_actions = AUDIT_TRACKED_TABLES.get(table_name, [])

        if "insert" in tracked_actions:

            @event.listens_for(model, "after_insert")
            def receive_after_insert(mapper, connection, target):
                table = mapper.class_.__tablename__
                new_values = get_new_values(mapper, connection, target)
                user_id = get_system_user_id()
                insert_audit_log(
                    connection, user_id, "insert", table, target.id, None, new_values
                )

        if "update" in tracked_actions:

            @event.listens_for(model, "before_update")
            def receive_before_update(mapper, connection, target):
                target._old_values = get_old_values(mapper, connection, target)

            @event.listens_for(model, "after_update")
            def receive_after_update(mapper, connection, target):
                table = mapper.class_.__tablename__
                old_values = getattr(target, "_old_values", None)
                new_values = get_new_values(mapper, connection, target)
                user_id = get_system_user_id()
                insert_audit_log(
                    connection, user_id, "update", table, target.id, old_values, new_values
                )

        if "delete" in tracked_actions:

            @event.listens_for(model, "before_delete")
            def receive_before_delete(mapper, connection, target):
                target._old_values = get_new_values(mapper, connection, target)

            @event.listens_for(model, "after_delete")
            def receive_after_delete(mapper, connection, target):
                table = mapper.class_.__tablename__
                old_values = getattr(target, "_old_values", None)
                user_id = get_system_user_id()
                insert_audit_log(
                    connection, user_id, "delete", table, target.id, old_values, None
                )


def verify_audit_chain(db) -> dict:
    logs = db.query(AuditLog).order_by(AuditLog.id).all()
    if not logs:
        return {"valid": True, "message": "No audit records"}

    errors = []
    for i, log in enumerate(logs):
        if i == 0:
            if log.previous_signature != "genesis":
                pass
        else:
            if log.previous_signature != logs[i - 1].block_hash:
                errors.append(
                    f"Log {log.id}: Previous signature mismatch with log {logs[i-1].id}"
                )

        expected_signature = AuditLog.generate_signature(
            log.user_id,
            log.action,
            log.table_name,
            log.record_id,
            log.new_values,
            log.previous_signature,
        )
        if log.signature != expected_signature:
            errors.append(f"Log {log.id}: Signature verification failed")

        expected_block_hash = AuditLog.generate_signature(
            log.user_id,
            log.action,
            log.table_name,
            log.record_id,
            log.new_values,
            log.signature,
        )
        if log.block_hash != expected_block_hash:
            errors.append(f"Log {log.id}: Block hash verification failed")

    return {
        "valid": len(errors) == 0,
        "total_records": len(logs),
        "errors": errors,
    }

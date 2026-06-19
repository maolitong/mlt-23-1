from typing import List, Optional, Tuple
from datetime import datetime
from sqlalchemy.orm import Session
from fastapi import HTTPException

from app.models import (
    TransportRecord,
    TransportItem,
    TransportNode,
    TransportException,
    Collection,
)
from app.schemas.common import (
    TransportRecordCreate,
    TransportRecordUpdate,
    TransportNodeCreate,
    TransportExceptionCreate,
    TransportExceptionResolve,
    Pagination,
)
from app.enums import TransportStatus, TransportExceptionType, CollectionStatus
from app.services.collection_service import CollectionService
from app.services.loan_service import LoanService


class TransportService:
    @staticmethod
    def create(db: Session, obj_in: TransportRecordCreate, user_id: int) -> TransportRecord:
        existing = (
            db.query(TransportRecord)
            .filter(TransportRecord.tracking_number == obj_in.tracking_number)
            .first()
        )
        if existing:
            raise HTTPException(
                status_code=400,
                detail=f"运单号 {obj_in.tracking_number} 已存在",
            )

        if obj_in.contract_id:
            contract = LoanService.get(db, obj_in.contract_id)
            if not contract:
                raise HTTPException(status_code=404, detail="借展合同不存在")

        transport_data = obj_in.model_dump(exclude={"collection_ids"})
        db_obj = TransportRecord(**transport_data)
        db.add(db_obj)
        db.flush()

        for collection_id in obj_in.collection_ids:
            collection = CollectionService.get(db, collection_id)
            if not collection:
                db.rollback()
                raise HTTPException(
                    status_code=404, detail=f"藏品ID {collection_id} 不存在"
                )

            transport_item = TransportItem(
                transport_id=db_obj.id,
                collection_id=collection_id,
            )
            db.add(transport_item)

        db.commit()
        db.refresh(db_obj)
        return db_obj

    @staticmethod
    def get(db: Session, id: int) -> Optional[TransportRecord]:
        return db.query(TransportRecord).filter(TransportRecord.id == id).first()

    @staticmethod
    def list(
        db: Session,
        pagination: Pagination,
        status: Optional[TransportStatus] = None,
        transport_type: Optional[str] = None,
        contract_id: Optional[int] = None,
    ) -> Tuple[List[TransportRecord], int]:
        query = db.query(TransportRecord)

        if status:
            query = query.filter(TransportRecord.status == status)
        if transport_type:
            query = query.filter(TransportRecord.transport_type == transport_type)
        if contract_id:
            query = query.filter(TransportRecord.contract_id == contract_id)

        total = query.count()
        items = (
            query.order_by(TransportRecord.id.desc())
            .offset((pagination.page - 1) * pagination.page_size)
            .limit(pagination.page_size)
            .all()
        )
        return items, total

    @staticmethod
    def update(
        db: Session,
        db_obj: TransportRecord,
        obj_in: TransportRecordUpdate,
        user_id: int,
    ) -> TransportRecord:
        update_data = obj_in.model_dump(exclude_unset=True)

        if "status" in update_data:
            new_status = update_data["status"]
            if new_status == TransportStatus.IN_TRANSIT and db_obj.status in [
                TransportStatus.PENDING,
                TransportStatus.PICKED_UP,
            ]:
                db_obj.actual_departure = datetime.utcnow()
                for item in db_obj.items:
                    if item.collection.status == CollectionStatus.IN_STOCK:
                        if db_obj.transport_type == "outbound":
                            CollectionService.transition_status(
                                db,
                                item.collection_id,
                                type("Transition", (), {
                                    "to_status": CollectionStatus.ON_LOAN,
                                    "reason": f"运输出库: {db_obj.tracking_number}",
                                })(),
                                user_id,
                                db_obj.id,
                                "transport",
                            )
            elif new_status == TransportStatus.DELIVERED:
                db_obj.actual_arrival = datetime.utcnow()
                if db_obj.transport_type == "return":
                    for item in db_obj.items:
                        if item.collection.status == CollectionStatus.ON_LOAN:
                            CollectionService.transition_status(
                                db,
                                item.collection_id,
                                type("Transition", (), {
                                    "to_status": CollectionStatus.IN_STOCK,
                                    "reason": f"运输归还: {db_obj.tracking_number}",
                                })(),
                                user_id,
                                db_obj.id,
                                "transport",
                            )

        for field, value in update_data.items():
            setattr(db_obj, field, value)

        db.commit()
        db.refresh(db_obj)
        return db_obj

    @staticmethod
    def get_items(db: Session, transport_id: int) -> List[TransportItem]:
        return (
            db.query(TransportItem)
            .filter(TransportItem.transport_id == transport_id)
            .all()
        )

    @staticmethod
    def add_node(
        db: Session, obj_in: TransportNodeCreate, user_id: int
    ) -> TransportNode:
        transport = TransportService.get(db, obj_in.transport_id)
        if not transport:
            raise HTTPException(status_code=404, detail="运输记录不存在")

        db_obj = TransportNode(**obj_in.model_dump())
        db.add(db_obj)
        db.commit()
        db.refresh(db_obj)
        return db_obj

    @staticmethod
    def get_nodes(db: Session, transport_id: int) -> List[TransportNode]:
        return (
            db.query(TransportNode)
            .filter(TransportNode.transport_id == transport_id)
            .order_by(TransportNode.id)
            .all()
        )

    @staticmethod
    def add_exception(
        db: Session, obj_in: TransportExceptionCreate, user_id: int
    ) -> TransportException:
        transport = TransportService.get(db, obj_in.transport_id)
        if not transport:
            raise HTTPException(status_code=404, detail="运输记录不存在")

        db_obj = TransportException(**obj_in.model_dump())
        db.add(db_obj)

        transport.status = TransportStatus.EXCEPTION

        db.commit()
        db.refresh(db_obj)
        return db_obj

    @staticmethod
    def get_exceptions(
        db: Session,
        transport_id: Optional[int] = None,
        is_resolved: Optional[bool] = None,
    ) -> List[TransportException]:
        query = db.query(TransportException)
        if transport_id:
            query = query.filter(TransportException.transport_id == transport_id)
        if is_resolved is not None:
            query = query.filter(TransportException.is_resolved == is_resolved)

        return query.order_by(TransportException.id.desc()).all()

    @staticmethod
    def resolve_exception(
        db: Session,
        exception_id: int,
        obj_in: TransportExceptionResolve,
        user_id: int,
    ) -> TransportException:
        exception = (
            db.query(TransportException)
            .filter(TransportException.id == exception_id)
            .first()
        )
        if not exception:
            raise HTTPException(status_code=404, detail="异常记录不存在")

        if exception.is_resolved:
            raise HTTPException(status_code=400, detail="该异常已处理")

        exception.resolution = obj_in.resolution
        exception.resolved_by = obj_in.resolved_by
        exception.resolved_at = datetime.utcnow()
        exception.is_resolved = True

        unresolved_count = (
            db.query(TransportException)
            .filter(
                TransportException.transport_id == exception.transport_id,
                TransportException.is_resolved == False,
            )
            .count()
        )

        if unresolved_count == 0:
            transport = exception.transport
            if transport.status == TransportStatus.EXCEPTION:
                transport.status = TransportStatus.IN_TRANSIT

        db.commit()
        db.refresh(exception)
        return exception

    @staticmethod
    def get_transport_summary(db: Session, transport_id: int) -> dict:
        transport = TransportService.get(db, transport_id)
        if not transport:
            raise HTTPException(status_code=404, detail="运输记录不存在")

        nodes = TransportService.get_nodes(db, transport_id)
        exceptions = TransportService.get_exceptions(db, transport_id)

        current_node = nodes[-1] if nodes else None
        progress = 0
        if transport.planned_departure and transport.planned_arrival:
            if transport.actual_arrival:
                progress = 100
            elif current_node and current_node.departure_time:
                total_duration = (
                    transport.planned_arrival - transport.planned_departure
                ).total_seconds()
                elapsed = (
                    current_node.departure_time - transport.planned_departure
                ).total_seconds()
                progress = min(100, int((elapsed / total_duration * 100)))

        return {
            "transport_id": transport.id,
            "tracking_number": transport.tracking_number,
            "status": transport.status,
            "origin": transport.origin,
            "destination": transport.destination,
            "progress_percent": progress,
            "current_location": current_node.node_name if current_node else "待出发",
            "node_count": len(nodes),
            "exception_count": len(exceptions),
            "unresolved_exception_count": sum(
                1 for e in exceptions if not e.is_resolved
            ),
            "estimated_arrival": transport.planned_arrival,
            "actual_arrival": transport.actual_arrival,
        }

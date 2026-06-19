from typing import List, Optional, Tuple
from datetime import datetime, date, timedelta
from sqlalchemy.orm import Session
from fastapi import HTTPException

from app.models import (
    RestorationOrder,
    RestorationLog,
    Collection,
)
from app.schemas.common import (
    RestorationOrderCreate,
    RestorationOrderUpdate,
    RestorationLogCreate,
    Pagination,
)
from app.enums import RestorationStatus, CollectionStatus
from app.services.collection_service import CollectionService


class RestorationService:
    @staticmethod
    def create(
        db: Session, obj_in: RestorationOrderCreate, user_id: int
    ) -> RestorationOrder:
        existing = (
            db.query(RestorationOrder)
            .filter(RestorationOrder.order_number == obj_in.order_number)
            .first()
        )
        if existing:
            raise HTTPException(
                status_code=400,
                detail=f"修复工单编号 {obj_in.order_number} 已存在",
            )

        collection = CollectionService.get(db, obj_in.collection_id)
        if not collection:
            raise HTTPException(status_code=404, detail="藏品不存在")

        if collection.status not in [
            CollectionStatus.IN_STOCK,
            CollectionStatus.ON_EXHIBITION,
            CollectionStatus.ON_LOAN,
        ]:
            raise HTTPException(
                status_code=400,
                detail=f"藏品当前状态 {collection.status.value} 无法修复",
            )

        db_obj = RestorationOrder(**obj_in.model_dump())
        db.add(db_obj)
        db.flush()

        if obj_in.is_quarantine_required and obj_in.quarantine_days > 0:
            collection.is_quarantined = True
            collection.quarantine_reason = f"修复隔离: {obj_in.title}"

        db.commit()
        db.refresh(db_obj)
        return db_obj

    @staticmethod
    def get(db: Session, id: int) -> Optional[RestorationOrder]:
        return db.query(RestorationOrder).filter(RestorationOrder.id == id).first()

    @staticmethod
    def list(
        db: Session,
        pagination: Pagination,
        status: Optional[RestorationStatus] = None,
        collection_id: Optional[int] = None,
        restorer_id: Optional[int] = None,
        priority: Optional[int] = None,
        is_quarantine_required: Optional[bool] = None,
    ) -> Tuple[List[RestorationOrder], int]:
        query = db.query(RestorationOrder)

        if status:
            query = query.filter(RestorationOrder.status == status)
        if collection_id:
            query = query.filter(RestorationOrder.collection_id == collection_id)
        if restorer_id:
            query = query.filter(RestorationOrder.restorer_id == restorer_id)
        if priority:
            query = query.filter(RestorationOrder.priority == priority)
        if is_quarantine_required is not None:
            query = query.filter(
                RestorationOrder.is_quarantine_required == is_quarantine_required
            )

        total = query.count()
        items = (
            query.order_by(RestorationOrder.priority, RestorationOrder.id.desc())
            .offset((pagination.page - 1) * pagination.page_size)
            .limit(pagination.page_size)
            .all()
        )
        return items, total

    @staticmethod
    def update(
        db: Session,
        db_obj: RestorationOrder,
        obj_in: RestorationOrderUpdate,
        user_id: int,
    ) -> RestorationOrder:
        update_data = obj_in.model_dump(exclude_unset=True)

        if "status" in update_data:
            new_status = update_data["status"]
            if new_status == RestorationStatus.IN_PROGRESS and db_obj.status in [
                RestorationStatus.PENDING,
            ]:
                db_obj.actual_start_date = date.today()
                if db_obj.collection.status == CollectionStatus.IN_STOCK:
                    CollectionService.transition_status(
                        db,
                        db_obj.collection_id,
                        type("Transition", (), {
                            "to_status": CollectionStatus.IN_RESTORATION,
                            "reason": f"开始修复: {db_obj.title}",
                        })(),
                        user_id,
                        db_obj.id,
                        "restoration",
                    )

                if db_obj.is_quarantine_required and db_obj.quarantine_days > 0:
                    db_obj.quarantine_start_date = date.today()
                    db_obj.quarantine_end_date = date.today() + timedelta(
                        days=db_obj.quarantine_days
                    )
                    db_obj.collection.is_quarantined = True
                    db_obj.collection.quarantine_reason = f"修复隔离: {db_obj.title}"

            elif new_status == RestorationStatus.COMPLETED and db_obj.status in [
                RestorationStatus.IN_PROGRESS,
                RestorationStatus.REVIEW,
            ]:
                db_obj.actual_end_date = date.today()
                if db_obj.collection.status == CollectionStatus.IN_RESTORATION:
                    CollectionService.transition_status(
                        db,
                        db_obj.collection_id,
                        type("Transition", (), {
                            "to_status": CollectionStatus.IN_STOCK,
                            "reason": f"修复完成: {db_obj.title}",
                        })(),
                        user_id,
                        db_obj.id,
                        "restoration",
                    )

                if db_obj.is_quarantine_required:
                    db_obj.collection.is_quarantined = False
                    db_obj.collection.quarantine_reason = None

        for field, value in update_data.items():
            setattr(db_obj, field, value)

        db.commit()
        db.refresh(db_obj)
        return db_obj

    @staticmethod
    def add_log(
        db: Session, obj_in: RestorationLogCreate, user_id: int
    ) -> RestorationLog:
        order = RestorationService.get(db, obj_in.order_id)
        if not order:
            raise HTTPException(status_code=404, detail="修复工单不存在")

        log_data = obj_in.model_dump()
        log_data["operator_id"] = user_id
        db_obj = RestorationLog(**log_data)
        db.add(db_obj)
        db.commit()
        db.refresh(db_obj)
        return db_obj

    @staticmethod
    def get_logs(db: Session, order_id: int) -> List[RestorationLog]:
        return (
            db.query(RestorationLog)
            .filter(RestorationLog.order_id == order_id)
            .order_by(RestorationLog.timestamp.desc())
            .all()
        )

    @staticmethod
    def update_quarantine_status(db: Session) -> List[RestorationOrder]:
        today = date.today()
        orders_ending_quarantine = (
            db.query(RestorationOrder)
            .filter(
                RestorationOrder.is_quarantine_required == True,
                RestorationOrder.quarantine_end_date <= today,
                RestorationOrder.collection.has(is_quarantined=True),
            )
            .all()
        )

        for order in orders_ending_quarantine:
            order.collection.is_quarantined = False
            order.collection.quarantine_reason = None

            log = RestorationLog(
                order_id=order.id,
                log_type="quarantine_end",
                description="修复隔离期结束",
                operator_id=None,
            )
            db.add(log)

        db.commit()
        return orders_ending_quarantine

    @staticmethod
    def get_quarantine_summary(db: Session) -> dict:
        today = date.today()

        quarantined_collections = (
            db.query(Collection)
            .filter(Collection.is_quarantined == True)
            .all()
        )

        active_quarantines = []
        for collection in quarantined_collections:
            active_order = (
                db.query(RestorationOrder)
                .filter(
                    RestorationOrder.collection_id == collection.id,
                    RestorationOrder.status.in_(
                        [
                            RestorationStatus.IN_PROGRESS,
                            RestorationStatus.REVIEW,
                        ]
                    ),
                    RestorationOrder.is_quarantine_required == True,
                )
                .first()
            )

            days_remaining = 0
            if active_order and active_order.quarantine_end_date:
                days_remaining = (
                    active_order.quarantine_end_date - today
                ).days

            active_quarantines.append(
                {
                    "collection_id": collection.id,
                    "collection_name": collection.name,
                    "accession_number": collection.accession_number,
                    "order_id": active_order.id if active_order else None,
                    "order_title": active_order.title if active_order else None,
                    "quarantine_start": active_order.quarantine_start_date
                    if active_order
                    else None,
                    "quarantine_end": active_order.quarantine_end_date
                    if active_order
                    else None,
                    "days_remaining": max(0, days_remaining),
                    "reason": collection.quarantine_reason,
                }
            )

        return {
            "total_quarantined": len(quarantined_collections),
            "active_quarantines": active_quarantines,
            "quarantine_end_soon": [
                q
                for q in active_quarantines
                if 0 < q["days_remaining"] <= 7
            ],
        }

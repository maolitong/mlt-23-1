from typing import List, Optional, Tuple, Dict
from datetime import datetime, date
from sqlalchemy.orm import Session
from fastapi import HTTPException

from app.models import (
    Exhibition,
    ExhibitionItem,
    VisitorReservation,
    Collection,
    User,
)
from app.schemas.common import (
    ExhibitionCreate,
    ExhibitionUpdate,
    ExhibitionItemCreate,
    VisitorReservationCreate,
    Pagination,
)
from app.enums import ExhibitionStatus, CollectionStatus
from app.services.collection_service import CollectionService
from app.services.loan_service import LoanService


class ExhibitionService:
    @staticmethod
    def create(db: Session, obj_in: ExhibitionCreate, user_id: int) -> Exhibition:
        existing = db.query(Exhibition).filter(Exhibition.code == obj_in.code).first()
        if existing:
            raise HTTPException(
                status_code=400, detail=f"展览编码 {obj_in.code} 已存在"
            )

        if obj_in.start_date >= obj_in.end_date:
            raise HTTPException(status_code=400, detail="展览开始日期必须早于结束日期")

        db_obj = Exhibition(**obj_in.model_dump())
        db.add(db_obj)
        db.commit()
        db.refresh(db_obj)
        return db_obj

    @staticmethod
    def get(db: Session, id: int) -> Optional[Exhibition]:
        return db.query(Exhibition).filter(Exhibition.id == id).first()

    @staticmethod
    def list(
        db: Session,
        pagination: Pagination,
        status: Optional[ExhibitionStatus] = None,
        start_date_from: Optional[date] = None,
        start_date_to: Optional[date] = None,
        keyword: Optional[str] = None,
    ) -> Tuple[List[Exhibition], int]:
        query = db.query(Exhibition)

        if status:
            query = query.filter(Exhibition.status == status)
        if start_date_from:
            query = query.filter(Exhibition.start_date >= start_date_from)
        if start_date_to:
            query = query.filter(Exhibition.start_date <= start_date_to)
        if keyword:
            query = query.filter(
                Exhibition.name.contains(keyword)
                | Exhibition.code.contains(keyword)
                | Exhibition.venue.contains(keyword)
            )

        total = query.count()
        items = (
            query.order_by(Exhibition.start_date.desc())
            .offset((pagination.page - 1) * pagination.page_size)
            .limit(pagination.page_size)
            .all()
        )
        return items, total

    @staticmethod
    def update(
        db: Session, db_obj: Exhibition, obj_in: ExhibitionUpdate, user_id: int
    ) -> Exhibition:
        update_data = obj_in.model_dump(exclude_unset=True)

        if "start_date" in update_data and "end_date" in update_data:
            if update_data["start_date"] >= update_data["end_date"]:
                raise HTTPException(status_code=400, detail="展览开始日期必须早于结束日期")
        elif "start_date" in update_data:
            if update_data["start_date"] >= db_obj.end_date:
                raise HTTPException(status_code=400, detail="展览开始日期必须早于结束日期")
        elif "end_date" in update_data:
            if db_obj.start_date >= update_data["end_date"]:
                raise HTTPException(status_code=400, detail="展览开始日期必须早于结束日期")

        for field, value in update_data.items():
            setattr(db_obj, field, value)

        db.commit()
        db.refresh(db_obj)
        return db_obj

    @staticmethod
    def add_item(
        db: Session, obj_in: ExhibitionItemCreate, user_id: int
    ) -> ExhibitionItem:
        exhibition = ExhibitionService.get(db, obj_in.exhibition_id)
        if not exhibition:
            raise HTTPException(status_code=404, detail="展览不存在")

        collection = CollectionService.get(db, obj_in.collection_id)
        if not collection:
            raise HTTPException(status_code=404, detail="藏品不存在")

        if collection.status != CollectionStatus.IN_STOCK:
            raise HTTPException(
                status_code=400,
                detail=f"藏品当前状态为 {collection.status.value}，无法展出",
            )

        if collection.is_quarantined:
            raise HTTPException(status_code=400, detail="藏品处于隔离状态，无法展出")

        existing = (
            db.query(ExhibitionItem)
            .filter(
                ExhibitionItem.exhibition_id == obj_in.exhibition_id,
                ExhibitionItem.collection_id == obj_in.collection_id,
            )
            .first()
        )
        if existing:
            raise HTTPException(status_code=400, detail="该藏品已添加到此展览")

        conflicts = LoanService.check_time_conflict(
            db, [obj_in.collection_id], exhibition.start_date, exhibition.end_date
        )
        if conflicts["has_conflict"]:
            raise HTTPException(
                status_code=400,
                detail=f"藏品在展览期间有其他安排: {conflicts['conflicts']}",
            )

        db_obj = ExhibitionItem(**obj_in.model_dump())
        db.add(db_obj)
        db.commit()
        db.refresh(db_obj)

        CollectionService.transition_status(
            db,
            obj_in.collection_id,
            type("Transition", (), {
                "to_status": CollectionStatus.ON_EXHIBITION,
                "reason": f"参加展览: {exhibition.name}",
            })(),
            user_id,
            exhibition.id,
            "exhibition",
        )

        return db_obj

    @staticmethod
    def remove_item(db: Session, item_id: int, user_id: int) -> None:
        item = (
            db.query(ExhibitionItem).filter(ExhibitionItem.id == item_id).first()
        )
        if not item:
            raise HTTPException(status_code=404, detail="展览项不存在")

        collection = item.collection
        db.delete(item)
        db.commit()

        if collection.status == CollectionStatus.ON_EXHIBITION:
            has_other_exhibitions = (
                db.query(ExhibitionItem)
                .join(Exhibition)
                .filter(
                    ExhibitionItem.collection_id == collection.id,
                    Exhibition.status.in_(
                        [ExhibitionStatus.PREPARING, ExhibitionStatus.ONGOING]
                    ),
                )
                .count()
            )
            if has_other_exhibitions == 0:
                CollectionService.transition_status(
                    db,
                    collection.id,
                    type("Transition", (), {
                        "to_status": CollectionStatus.IN_STOCK,
                        "reason": "展览结束，返回库房",
                    })(),
                    user_id,
                )

    @staticmethod
    def get_items(db: Session, exhibition_id: int) -> List[ExhibitionItem]:
        return (
            db.query(ExhibitionItem)
            .filter(ExhibitionItem.exhibition_id == exhibition_id)
            .order_by(ExhibitionItem.display_sequence, ExhibitionItem.id)
            .all()
        )

    @staticmethod
    def create_reservation(
        db: Session, obj_in: VisitorReservationCreate
    ) -> VisitorReservation:
        exhibition = ExhibitionService.get(db, obj_in.exhibition_id)
        if not exhibition:
            raise HTTPException(status_code=404, detail="展览不存在")

        if obj_in.visit_date < exhibition.start_date or obj_in.visit_date > exhibition.end_date:
            raise HTTPException(
                status_code=400,
                detail=f"参观日期必须在展览期间 ({exhibition.start_date} 至 {exhibition.end_date})",
            )

        if exhibition.status not in [
            ExhibitionStatus.PREPARING,
            ExhibitionStatus.ONGOING,
        ]:
            raise HTTPException(status_code=400, detail="展览未开放预约")

        if obj_in.visitor_count <= 0:
            raise HTTPException(status_code=400, detail="参观人数必须大于0")

        today_reservations = (
            db.query(VisitorReservation)
            .filter(
                VisitorReservation.exhibition_id == obj_in.exhibition_id,
                VisitorReservation.visit_date == obj_in.visit_date,
                VisitorReservation.status == "confirmed",
            )
            .all()
        )

        total_visitors = sum(r.visitor_count for r in today_reservations)
        if total_visitors + obj_in.visitor_count > exhibition.daily_quota:
            remaining = exhibition.daily_quota - total_visitors
            raise HTTPException(
                status_code=400,
                detail=f"当日预约已满，剩余名额: {remaining} 人",
            )

        db_obj = VisitorReservation(**obj_in.model_dump())
        db.add(db_obj)
        db.commit()
        db.refresh(db_obj)
        return db_obj

    @staticmethod
    def get_reservations(
        db: Session,
        exhibition_id: int,
        pagination: Pagination,
        visit_date: Optional[date] = None,
        status: Optional[str] = None,
    ) -> Tuple[List[VisitorReservation], int]:
        query = db.query(VisitorReservation).filter(
            VisitorReservation.exhibition_id == exhibition_id
        )

        if visit_date:
            query = query.filter(VisitorReservation.visit_date == visit_date)
        if status:
            query = query.filter(VisitorReservation.status == status)

        total = query.count()
        items = (
            query.order_by(VisitorReservation.visit_date.desc())
            .offset((pagination.page - 1) * pagination.page_size)
            .limit(pagination.page_size)
            .all()
        )
        return items, total

    @staticmethod
    def get_daily_quota_status(
        db: Session, exhibition_id: int, visit_date: date
    ) -> Dict:
        exhibition = ExhibitionService.get(db, exhibition_id)
        if not exhibition:
            raise HTTPException(status_code=404, detail="展览不存在")

        reservations = (
            db.query(VisitorReservation)
            .filter(
                VisitorReservation.exhibition_id == exhibition_id,
                VisitorReservation.visit_date == visit_date,
                VisitorReservation.status == "confirmed",
            )
            .all()
        )

        reserved_count = sum(r.visitor_count for r in reservations)
        return {
            "exhibition_id": exhibition_id,
            "exhibition_name": exhibition.name,
            "visit_date": visit_date,
            "daily_quota": exhibition.daily_quota,
            "reserved_count": reserved_count,
            "remaining_count": exhibition.daily_quota - reserved_count,
            "is_available": reserved_count < exhibition.daily_quota,
            "reservation_count": len(reservations),
        }

    @staticmethod
    def checkin_reservation(db: Session, reservation_id: int) -> VisitorReservation:
        reservation = (
            db.query(VisitorReservation)
            .filter(VisitorReservation.id == reservation_id)
            .first()
        )
        if not reservation:
            raise HTTPException(status_code=404, detail="预约不存在")

        if reservation.status != "confirmed":
            raise HTTPException(status_code=400, detail="预约状态无效")

        reservation.status = "checked_in"
        reservation.check_in_time = datetime.utcnow()
        db.commit()
        db.refresh(reservation)
        return reservation

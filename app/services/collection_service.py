from typing import List, Optional, Tuple
from datetime import datetime
from sqlalchemy.orm import Session
from fastapi import HTTPException

from app.models import (
    Collection,
    CollectionStatusHistory,
    DigitalAsset,
    User,
    WarehouseLocation,
)
from app.schemas.common import (
    CollectionCreate,
    CollectionUpdate,
    CollectionStatusTransition,
    DigitalAssetCreate,
    Pagination,
)
from app.enums import CollectionStatus
from app.audit import create_audit_log


class CollectionService:
    @staticmethod
    def create(db: Session, obj_in: CollectionCreate, user_id: int) -> Collection:
        existing = (
            db.query(Collection)
            .filter(Collection.accession_number == obj_in.accession_number)
            .first()
        )
        if existing:
            raise HTTPException(
                status_code=400,
                detail=f"藏品登记号 {obj_in.accession_number} 已存在",
            )

        if obj_in.location_id:
            location = (
                db.query(WarehouseLocation)
                .filter(WarehouseLocation.id == obj_in.location_id)
                .first()
            )
            if not location:
                raise HTTPException(status_code=404, detail="库位不存在")
            if location.current_count >= location.max_capacity:
                raise HTTPException(status_code=400, detail="库位已满")

        db_obj = Collection(**obj_in.model_dump())
        db.add(db_obj)
        db.flush()

        if obj_in.location_id:
            location.current_count += 1

        db.commit()
        db.refresh(db_obj)
        return db_obj

    @staticmethod
    def get(db: Session, id: int) -> Optional[Collection]:
        return db.query(Collection).filter(Collection.id == id).first()

    @staticmethod
    def get_by_accession(db: Session, accession_number: str) -> Optional[Collection]:
        return (
            db.query(Collection)
            .filter(Collection.accession_number == accession_number)
            .first()
        )

    @staticmethod
    def list(
        db: Session,
        pagination: Pagination,
        status: Optional[CollectionStatus] = None,
        value_level: Optional[str] = None,
        material: Optional[str] = None,
        keyword: Optional[str] = None,
        is_quarantined: Optional[bool] = None,
    ) -> Tuple[List[Collection], int]:
        query = db.query(Collection)

        if status:
            query = query.filter(Collection.status == status)
        if value_level:
            query = query.filter(Collection.value_level == value_level)
        if material:
            query = query.filter(Collection.material == material)
        if keyword:
            query = query.filter(
                Collection.name.contains(keyword)
                | Collection.accession_number.contains(keyword)
                | Collection.era.contains(keyword)
            )
        if is_quarantined is not None:
            query = query.filter(Collection.is_quarantined == is_quarantined)

        total = query.count()
        items = (
            query.order_by(Collection.id.desc())
            .offset((pagination.page - 1) * pagination.page_size)
            .limit(pagination.page_size)
            .all()
        )
        return items, total

    @staticmethod
    def update(
        db: Session, db_obj: Collection, obj_in: CollectionUpdate, user_id: int
    ) -> Collection:
        update_data = obj_in.model_dump(exclude_unset=True)

        if "location_id" in update_data and update_data["location_id"] != db_obj.location_id:
            if db_obj.location_id:
                old_location = (
                    db.query(WarehouseLocation)
                    .filter(WarehouseLocation.id == db_obj.location_id)
                    .first()
                )
                if old_location and old_location.current_count > 0:
                    old_location.current_count -= 1

            if update_data["location_id"]:
                new_location = (
                    db.query(WarehouseLocation)
                    .filter(WarehouseLocation.id == update_data["location_id"])
                    .first()
                )
                if not new_location:
                    raise HTTPException(status_code=404, detail="新库位不存在")
                if new_location.current_count >= new_location.max_capacity:
                    raise HTTPException(status_code=400, detail="新库位已满")
                new_location.current_count += 1

        for field, value in update_data.items():
            setattr(db_obj, field, value)

        db.commit()
        db.refresh(db_obj)
        return db_obj

    @staticmethod
    def transition_status(
        db: Session,
        collection_id: int,
        transition: CollectionStatusTransition,
        user_id: int,
        reference_id: Optional[int] = None,
        reference_type: Optional[str] = None,
    ) -> Collection:
        collection = CollectionService.get(db, collection_id)
        if not collection:
            raise HTTPException(status_code=404, detail="藏品不存在")

        if not collection.can_transition_to(transition.to_status):
            raise HTTPException(
                status_code=400,
                detail=f"无法从 {collection.status} 状态转换到 {transition.to_status}",
            )

        if transition.to_status == CollectionStatus.IN_STOCK and not collection.location_id:
            raise HTTPException(status_code=400, detail="入库前必须指定库位")

        from_status = collection.status
        collection.status = transition.to_status

        history = CollectionStatusHistory(
            collection_id=collection_id,
            from_status=from_status,
            to_status=transition.to_status,
            reason=transition.reason,
            operator_id=user_id,
            reference_id=reference_id,
            reference_type=reference_type,
        )
        db.add(history)

        db.commit()
        db.refresh(collection)
        return collection

    @staticmethod
    def get_status_history(
        db: Session, collection_id: int
    ) -> List[CollectionStatusHistory]:
        return (
            db.query(CollectionStatusHistory)
            .filter(CollectionStatusHistory.collection_id == collection_id)
            .order_by(CollectionStatusHistory.id.desc())
            .all()
        )

    @staticmethod
    def add_digital_asset(
        db: Session, obj_in: DigitalAssetCreate, user_id: int
    ) -> DigitalAsset:
        collection = CollectionService.get(db, obj_in.collection_id)
        if not collection:
            raise HTTPException(status_code=404, detail="藏品不存在")

        if obj_in.is_primary:
            (
                db.query(DigitalAsset)
                .filter(DigitalAsset.collection_id == obj_in.collection_id)
                .update({"is_primary": False})
            )

        db_obj = DigitalAsset(**obj_in.model_dump())
        db.add(db_obj)
        db.commit()
        db.refresh(db_obj)
        return db_obj

    @staticmethod
    def get_digital_assets(db: Session, collection_id: int) -> List[DigitalAsset]:
        return (
            db.query(DigitalAsset)
            .filter(DigitalAsset.collection_id == collection_id)
            .order_by(DigitalAsset.is_primary.desc(), DigitalAsset.id.desc())
            .all()
        )

    @staticmethod
    def delete_digital_asset(db: Session, asset_id: int, user_id: int) -> None:
        asset = db.query(DigitalAsset).filter(DigitalAsset.id == asset_id).first()
        if not asset:
            raise HTTPException(status_code=404, detail="数字资产不存在")
        db.delete(asset)
        db.commit()

    @staticmethod
    def set_quarantine(
        db: Session, collection_id: int, is_quarantined: bool, reason: str, user_id: int
    ) -> Collection:
        collection = CollectionService.get(db, collection_id)
        if not collection:
            raise HTTPException(status_code=404, detail="藏品不存在")

        collection.is_quarantined = is_quarantined
        collection.quarantine_reason = reason if is_quarantined else None
        db.commit()
        db.refresh(collection)
        return collection

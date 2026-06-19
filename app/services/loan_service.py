from typing import List, Optional, Tuple, Dict
from datetime import datetime, date, timedelta
from sqlalchemy.orm import Session
from fastapi import HTTPException
import hashlib

from app.models import (
    LoanContract,
    LoanItem,
    HandoverChecklist,
    Collection,
    Exhibition,
    ExhibitionItem,
    DualSignature,
    User,
)
from app.schemas.common import (
    LoanContractCreate,
    LoanContractUpdate,
    HandoverChecklistCreate,
    ConflictCheckRequest,
    ConflictCheckResponse,
    OutboundApprovalRequest,
    StockOutResponse,
    Pagination,
)
from app.enums import (
    LoanStatus,
    CollectionStatus,
    ExhibitionStatus,
    UserRole,
)
from app.services.collection_service import CollectionService
from app.config import settings


class LoanService:
    @staticmethod
    def create(db: Session, obj_in: LoanContractCreate, user_id: int) -> LoanContract:
        existing = (
            db.query(LoanContract)
            .filter(LoanContract.contract_number == obj_in.contract_number)
            .first()
        )
        if existing:
            raise HTTPException(
                status_code=400, detail=f"合同编号 {obj_in.contract_number} 已存在"
            )

        if obj_in.start_date >= obj_in.end_date:
            raise HTTPException(status_code=400, detail="借展开始日期必须早于结束日期")

        conflict = LoanService.check_time_conflict(
            db, obj_in.collection_ids, obj_in.start_date, obj_in.end_date
        )
        if conflict["has_conflict"]:
            raise HTTPException(
                status_code=400,
                detail=f"存在时间冲突: {conflict['conflicts']}",
            )

        contract_data = obj_in.model_dump(exclude={"collection_ids"})
        db_obj = LoanContract(**contract_data)
        db.add(db_obj)
        db.flush()

        for collection_id in obj_in.collection_ids:
            collection = CollectionService.get(db, collection_id)
            if not collection:
                db.rollback()
                raise HTTPException(
                    status_code=404, detail=f"藏品ID {collection_id} 不存在"
                )
            if collection.status != CollectionStatus.IN_STOCK:
                db.rollback()
                raise HTTPException(
                    status_code=400,
                    detail=f"藏品 {collection.name} 当前状态为 {collection.status.value}，无法借出",
                )
            if collection.is_quarantined:
                db.rollback()
                raise HTTPException(
                    status_code=400, detail=f"藏品 {collection.name} 处于隔离状态"
                )

            loan_item = LoanItem(
                contract_id=db_obj.id,
                collection_id=collection_id,
            )
            db.add(loan_item)

        db.commit()
        db.refresh(db_obj)
        return db_obj

    @staticmethod
    def get(db: Session, id: int) -> Optional[LoanContract]:
        return db.query(LoanContract).filter(LoanContract.id == id).first()

    @staticmethod
    def list(
        db: Session,
        pagination: Pagination,
        status: Optional[LoanStatus] = None,
        start_date_from: Optional[date] = None,
        start_date_to: Optional[date] = None,
        borrower_name: Optional[str] = None,
    ) -> Tuple[List[LoanContract], int]:
        query = db.query(LoanContract)

        if status:
            query = query.filter(LoanContract.status == status)
        if start_date_from:
            query = query.filter(LoanContract.start_date >= start_date_from)
        if start_date_to:
            query = query.filter(LoanContract.start_date <= start_date_to)
        if borrower_name:
            query = query.filter(LoanContract.borrower_name.contains(borrower_name))

        total = query.count()
        items = (
            query.order_by(LoanContract.start_date.desc())
            .offset((pagination.page - 1) * pagination.page_size)
            .limit(pagination.page_size)
            .all()
        )
        return items, total

    @staticmethod
    def update(
        db: Session, db_obj: LoanContract, obj_in: LoanContractUpdate, user_id: int
    ) -> LoanContract:
        update_data = obj_in.model_dump(exclude_unset=True)

        if "start_date" in update_data and "end_date" in update_data:
            if update_data["start_date"] >= update_data["end_date"]:
                raise HTTPException(status_code=400, detail="借展开始日期必须早于结束日期")
        elif "start_date" in update_data:
            if update_data["start_date"] >= db_obj.end_date:
                raise HTTPException(status_code=400, detail="借展开始日期必须早于结束日期")
        elif "end_date" in update_data:
            if db_obj.start_date >= update_data["end_date"]:
                raise HTTPException(status_code=400, detail="借展开始日期必须早于结束日期")

        if "status" in update_data:
            if update_data["status"] == LoanStatus.BORROWED and db_obj.status in [
                LoanStatus.DRAFT,
                LoanStatus.APPROVED,
                LoanStatus.IN_TRANSIT_OUT,
            ]:
                for item in db_obj.items:
                    if item.collection.status == CollectionStatus.IN_STOCK:
                        CollectionService.transition_status(
                            db,
                            item.collection_id,
                            type("Transition", (), {
                                "to_status": CollectionStatus.ON_LOAN,
                                "reason": f"借展: {db_obj.title}",
                            })(),
                            user_id,
                            db_obj.id,
                            "loan_contract",
                        )
            elif update_data["status"] == LoanStatus.RETURNED and db_obj.status in [
                LoanStatus.BORROWED,
                LoanStatus.IN_TRANSIT_RETURN,
            ]:
                for item in db_obj.items:
                    if item.collection.status == CollectionStatus.ON_LOAN:
                        CollectionService.transition_status(
                            db,
                            item.collection_id,
                            type("Transition", (), {
                                "to_status": CollectionStatus.IN_STOCK,
                                "reason": f"借展归还: {db_obj.title}",
                            })(),
                            user_id,
                            db_obj.id,
                            "loan_contract",
                        )

        for field, value in update_data.items():
            setattr(db_obj, field, value)

        db.commit()
        db.refresh(db_obj)
        return db_obj

    @staticmethod
    def check_time_conflict(
        db: Session,
        collection_ids: List[int],
        start_date: date,
        end_date: date,
        exclude_contract_id: Optional[int] = None,
    ) -> Dict:
        conflicts = []

        for collection_id in collection_ids:
            loan_conflicts = (
                db.query(LoanContract)
                .join(LoanItem)
                .filter(
                    LoanItem.collection_id == collection_id,
                    LoanContract.status.in_(
                        [
                            LoanStatus.APPROVED,
                            LoanStatus.IN_TRANSIT_OUT,
                            LoanStatus.BORROWED,
                            LoanStatus.IN_TRANSIT_RETURN,
                        ]
                    ),
                    LoanContract.start_date <= end_date,
                    LoanContract.end_date >= start_date,
                )
            )
            if exclude_contract_id:
                loan_conflicts = loan_conflicts.filter(
                    LoanContract.id != exclude_contract_id
                )

            for contract in loan_conflicts.all():
                conflicts.append(
                    {
                        "collection_id": collection_id,
                        "conflict_type": "loan",
                        "conflict_id": contract.id,
                        "conflict_title": contract.title,
                        "conflict_period": f"{contract.start_date} 至 {contract.end_date}",
                    }
                )

            exhibition_conflicts = (
                db.query(Exhibition)
                .join(ExhibitionItem)
                .filter(
                    ExhibitionItem.collection_id == collection_id,
                    Exhibition.status.in_(
                        [
                            ExhibitionStatus.PLANNED,
                            ExhibitionStatus.PREPARING,
                            ExhibitionStatus.ONGOING,
                        ]
                    ),
                    Exhibition.start_date <= end_date,
                    Exhibition.end_date >= start_date,
                )
                .all()
            )

            for exhibition in exhibition_conflicts:
                conflicts.append(
                    {
                        "collection_id": collection_id,
                        "conflict_type": "exhibition",
                        "conflict_id": exhibition.id,
                        "conflict_title": exhibition.name,
                        "conflict_period": f"{exhibition.start_date} 至 {exhibition.end_date}",
                    }
                )

        return {"has_conflict": len(conflicts) > 0, "conflicts": conflicts}

    @staticmethod
    def get_items(db: Session, contract_id: int) -> List[LoanItem]:
        return (
            db.query(LoanItem)
            .filter(LoanItem.contract_id == contract_id)
            .all()
        )

    @staticmethod
    def add_item(db: Session, contract_id: int, collection_id: int, user_id: int) -> LoanItem:
        contract = LoanService.get(db, contract_id)
        if not contract:
            raise HTTPException(status_code=404, detail="合同不存在")

        if contract.status not in [LoanStatus.DRAFT, LoanStatus.APPROVED]:
            raise HTTPException(status_code=400, detail="合同状态不允许添加藏品")

        collection = CollectionService.get(db, collection_id)
        if not collection:
            raise HTTPException(status_code=404, detail="藏品不存在")

        conflict = LoanService.check_time_conflict(
            db, [collection_id], contract.start_date, contract.end_date, contract_id
        )
        if conflict["has_conflict"]:
            raise HTTPException(
                status_code=400,
                detail=f"藏品在借展期间有其他安排: {conflict['conflicts']}",
            )

        existing = (
            db.query(LoanItem)
            .filter(
                LoanItem.contract_id == contract_id,
                LoanItem.collection_id == collection_id,
            )
            .first()
        )
        if existing:
            raise HTTPException(status_code=400, detail="该藏品已添加到此合同")

        db_obj = LoanItem(contract_id=contract_id, collection_id=collection_id)
        db.add(db_obj)
        db.commit()
        db.refresh(db_obj)
        return db_obj

    @staticmethod
    def remove_item(db: Session, item_id: int, user_id: int) -> None:
        item = db.query(LoanItem).filter(LoanItem.id == item_id).first()
        if not item:
            raise HTTPException(status_code=404, detail="借展项不存在")

        contract = item.contract
        if contract.status not in [LoanStatus.DRAFT, LoanStatus.APPROVED]:
            raise HTTPException(status_code=400, detail="合同状态不允许移除藏品")

        db.delete(item)
        db.commit()

    @staticmethod
    def create_handover_checklist(
        db: Session, obj_in: HandoverChecklistCreate, user_id: int
    ) -> HandoverChecklist:
        contract = LoanService.get(db, obj_in.contract_id)
        if not contract:
            raise HTTPException(status_code=404, detail="合同不存在")

        db_obj = HandoverChecklist(**obj_in.model_dump())
        db.add(db_obj)
        db.commit()
        db.refresh(db_obj)
        return db_obj

    @staticmethod
    def get_handover_checklist(
        db: Session, contract_id: int
    ) -> List[HandoverChecklist]:
        return (
            db.query(HandoverChecklist)
            .filter(HandoverChecklist.contract_id == contract_id)
            .order_by(HandoverChecklist.id)
            .all()
        )

    @staticmethod
    def verify_handover_item(
        db: Session, checklist_id: int, user_id: int
    ) -> HandoverChecklist:
        item = (
            db.query(HandoverChecklist)
            .filter(HandoverChecklist.id == checklist_id)
            .first()
        )
        if not item:
            raise HTTPException(status_code=404, detail="点交项不存在")

        item.is_verified = True
        item.verified_by = user_id
        item.verified_at = datetime.utcnow()
        db.commit()
        db.refresh(item)
        return item

    @staticmethod
    def request_stock_out(
        db: Session, obj_in: OutboundApprovalRequest, user_id: int
    ) -> StockOutResponse:
        for collection_id in obj_in.collection_ids:
            collection = CollectionService.get(db, collection_id)
            if not collection:
                raise HTTPException(
                    status_code=404, detail=f"藏品ID {collection_id} 不存在"
                )
            if collection.status != CollectionStatus.IN_STOCK:
                raise HTTPException(
                    status_code=400,
                    detail=f"藏品 {collection.name} 不在库，无法出库",
                )
            if collection.is_quarantined:
                raise HTTPException(
                    status_code=400, detail=f"藏品 {collection.name} 处于隔离状态"
                )

        sig_str = (
            f"stock_out:{obj_in.reference_id}:{user_id}:{datetime.utcnow().isoformat()}"
        )
        first_signature = hashlib.sha256(sig_str.encode()).hexdigest()

        signature = DualSignature(
            operation_type="stock_out",
            reference_id=obj_in.reference_id,
            reference_table=obj_in.reference_type,
            expires_at=datetime.utcnow() + timedelta(days=7),
        )
        db.add(signature)
        signature.sign(user_id, first_signature, is_first=True)
        db.flush()

        db.commit()
        db.refresh(signature)

        required_count = 2 if settings.DUAL_SIGNATURE_REQUIRED else 1
        return StockOutResponse(
            success=True,
            message="出库申请已提交，等待第二人审核" if settings.DUAL_SIGNATURE_REQUIRED else "出库已完成",
            dual_signature_id=signature.id,
            signed_count=1,
            required_count=required_count,
        )

    @staticmethod
    def approve_stock_out(
        db: Session, dual_signature_id: int, user_id: int
    ) -> StockOutResponse:
        signature = (
            db.query(DualSignature)
            .filter(DualSignature.id == dual_signature_id)
            .first()
        )
        if not signature:
            raise HTTPException(status_code=404, detail="审批记录不存在")

        if signature.is_approved:
            raise HTTPException(status_code=400, detail="已完成审批")

        if signature.is_rejected:
            raise HTTPException(status_code=400, detail="申请已被拒绝")

        if signature.first_signer_id == user_id:
            raise HTTPException(
                status_code=400, detail="同一人不能重复审核"
            )

        sig_str = f"approve:{dual_signature_id}:{user_id}:{datetime.utcnow().isoformat()}"
        second_signature = hashlib.sha256(sig_str.encode()).hexdigest()
        signature.sign(user_id, second_signature, is_first=False)

        db.commit()

        return StockOutResponse(
            success=True,
            message="双人审核完成，出库已批准",
            dual_signature_id=dual_signature_id,
            signed_count=2,
            required_count=2,
        )

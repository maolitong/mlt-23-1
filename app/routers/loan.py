from typing import List, Optional
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas.common import (
    LoanContractCreate,
    LoanContractUpdate,
    LoanContractResponse,
    LoanItemResponse,
    HandoverChecklistCreate,
    HandoverChecklistResponse,
    ConflictCheckRequest,
    ConflictCheckResponse,
    OutboundApprovalRequest,
    StockOutResponse,
    DualSignatureResponse,
    Pagination,
    PaginatedResponse,
)
from app.services.loan_service import LoanService
from app.security import get_current_user, require_roles
from app.enums import LoanStatus, UserRole

router = APIRouter(prefix="/loans", tags=["借展合同"])


@router.post("", response_model=LoanContractResponse)
async def create_loan_contract(
    obj_in: LoanContractCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles([UserRole.ADMIN, UserRole.CURATOR])
    ),
):
    return LoanService.create(db, obj_in, current_user.id)


@router.get("", response_model=PaginatedResponse[LoanContractResponse])
async def list_loan_contracts(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[LoanStatus] = None,
    start_date_from: Optional[date] = None,
    start_date_to: Optional[date] = None,
    borrower_name: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pagination = Pagination(page=page, page_size=page_size)
    items, total = LoanService.list(
        db, pagination, status, start_date_from, start_date_to, borrower_name
    )
    return PaginatedResponse(
        items=items,
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=(total + pagination.page_size - 1) // pagination.page_size,
    )


@router.get("/{contract_id}", response_model=LoanContractResponse)
async def get_loan_contract(
    contract_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    contract = LoanService.get(db, contract_id)
    if not contract:
        raise HTTPException(status_code=404, detail="借展合同不存在")
    return contract


@router.put("/{contract_id}", response_model=LoanContractResponse)
async def update_loan_contract(
    contract_id: int,
    obj_in: LoanContractUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles([UserRole.ADMIN, UserRole.CURATOR])
    ),
):
    contract = LoanService.get(db, contract_id)
    if not contract:
        raise HTTPException(status_code=404, detail="借展合同不存在")
    return LoanService.update(db, contract, obj_in, current_user.id)


@router.get("/{contract_id}/items", response_model=List[LoanItemResponse])
async def get_loan_items(
    contract_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    contract = LoanService.get(db, contract_id)
    if not contract:
        raise HTTPException(status_code=404, detail="借展合同不存在")
    return LoanService.get_items(db, contract_id)


@router.post("/{contract_id}/items/{collection_id}", response_model=LoanItemResponse)
async def add_loan_item(
    contract_id: int,
    collection_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles([UserRole.ADMIN, UserRole.CURATOR])
    ),
):
    return LoanService.add_item(db, contract_id, collection_id, current_user.id)


@router.delete("/items/{item_id}")
async def remove_loan_item(
    item_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles([UserRole.ADMIN, UserRole.CURATOR])
    ),
):
    LoanService.remove_item(db, item_id, current_user.id)
    return {"message": "借展项已移除"}


@router.post("/check-conflict", response_model=ConflictCheckResponse)
async def check_time_conflict(
    request: ConflictCheckRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return LoanService.check_time_conflict(
        db,
        request.collection_ids,
        request.start_date,
        request.end_date,
        request.exclude_contract_id,
    )


@router.post("/handover-checklist", response_model=HandoverChecklistResponse)
async def create_handover_checklist(
    obj_in: HandoverChecklistCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            [
                UserRole.ADMIN,
                UserRole.CURATOR,
                UserRole.WAREHOUSE_KEEPER,
            ]
        )
    ),
):
    return LoanService.create_handover_checklist(db, obj_in, current_user.id)


@router.get(
    "/{contract_id}/handover-checklist",
    response_model=List[HandoverChecklistResponse],
)
async def get_handover_checklist(
    contract_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    contract = LoanService.get(db, contract_id)
    if not contract:
        raise HTTPException(status_code=404, detail="借展合同不存在")
    return LoanService.get_handover_checklist(db, contract_id)


@router.put(
    "/handover-checklist/{checklist_id}/verify",
    response_model=HandoverChecklistResponse,
)
async def verify_handover_item(
    checklist_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            [
                UserRole.ADMIN,
                UserRole.CURATOR,
                UserRole.WAREHOUSE_KEEPER,
            ]
        )
    ),
):
    return LoanService.verify_handover_item(db, checklist_id, current_user.id)


@router.post("/stock-out/request", response_model=StockOutResponse)
async def request_stock_out(
    obj_in: OutboundApprovalRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            [
                UserRole.ADMIN,
                UserRole.CURATOR,
                UserRole.WAREHOUSE_KEEPER,
            ]
        )
    ),
):
    return LoanService.request_stock_out(db, obj_in, current_user.id)


@router.post("/stock-out/approve/{dual_signature_id}", response_model=StockOutResponse)
async def approve_stock_out(
    dual_signature_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            [
                UserRole.ADMIN,
                UserRole.CURATOR,
                UserRole.WAREHOUSE_KEEPER,
            ]
        )
    ),
):
    return LoanService.approve_stock_out(db, dual_signature_id, current_user.id)

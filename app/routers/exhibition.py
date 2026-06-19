from typing import List, Optional
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas.common import (
    ExhibitionCreate,
    ExhibitionUpdate,
    ExhibitionResponse,
    ExhibitionItemCreate,
    ExhibitionItemResponse,
    VisitorReservationCreate,
    VisitorReservationResponse,
    ConflictCheckRequest,
    ConflictCheckResponse,
    Pagination,
    PaginatedResponse,
)
from app.services.exhibition_service import ExhibitionService
from app.services.loan_service import LoanService
from app.security import get_current_user, require_roles
from app.enums import ExhibitionStatus, UserRole

router = APIRouter(prefix="/exhibitions", tags=["展览计划"])


@router.post("", response_model=ExhibitionResponse)
async def create_exhibition(
    obj_in: ExhibitionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles([UserRole.ADMIN, UserRole.CURATOR, UserRole.EXHIBITION_STAFF])
    ),
):
    return ExhibitionService.create(db, obj_in, current_user.id)


@router.get("", response_model=PaginatedResponse[ExhibitionResponse])
async def list_exhibitions(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[ExhibitionStatus] = None,
    start_date_from: Optional[date] = None,
    start_date_to: Optional[date] = None,
    keyword: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pagination = Pagination(page=page, page_size=page_size)
    items, total = ExhibitionService.list(
        db, pagination, status, start_date_from, start_date_to, keyword
    )
    return PaginatedResponse(
        items=items,
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=(total + pagination.page_size - 1) // pagination.page_size,
    )


@router.get("/{exhibition_id}", response_model=ExhibitionResponse)
async def get_exhibition(
    exhibition_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    exhibition = ExhibitionService.get(db, exhibition_id)
    if not exhibition:
        raise HTTPException(status_code=404, detail="展览不存在")
    return exhibition


@router.put("/{exhibition_id}", response_model=ExhibitionResponse)
async def update_exhibition(
    exhibition_id: int,
    obj_in: ExhibitionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles([UserRole.ADMIN, UserRole.CURATOR, UserRole.EXHIBITION_STAFF])
    ),
):
    exhibition = ExhibitionService.get(db, exhibition_id)
    if not exhibition:
        raise HTTPException(status_code=404, detail="展览不存在")
    return ExhibitionService.update(db, exhibition, obj_in, current_user.id)


@router.post("/items", response_model=ExhibitionItemResponse)
async def add_exhibition_item(
    obj_in: ExhibitionItemCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles([UserRole.ADMIN, UserRole.CURATOR, UserRole.EXHIBITION_STAFF])
    ),
):
    return ExhibitionService.add_item(db, obj_in, current_user.id)


@router.get("/{exhibition_id}/items", response_model=List[ExhibitionItemResponse])
async def get_exhibition_items(
    exhibition_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    exhibition = ExhibitionService.get(db, exhibition_id)
    if not exhibition:
        raise HTTPException(status_code=404, detail="展览不存在")
    return ExhibitionService.get_items(db, exhibition_id)


@router.delete("/items/{item_id}")
async def remove_exhibition_item(
    item_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles([UserRole.ADMIN, UserRole.CURATOR, UserRole.EXHIBITION_STAFF])
    ),
):
    ExhibitionService.remove_item(db, item_id, current_user.id)
    return {"message": "展品已从展览中移除"}


@router.post("/reservations", response_model=VisitorReservationResponse)
async def create_reservation(
    obj_in: VisitorReservationCreate,
    db: Session = Depends(get_db),
):
    return ExhibitionService.create_reservation(db, obj_in)


@router.get("/{exhibition_id}/reservations", response_model=PaginatedResponse[VisitorReservationResponse])
async def get_reservations(
    exhibition_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    visit_date: Optional[date] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            [
                UserRole.ADMIN,
                UserRole.CURATOR,
                UserRole.EXHIBITION_STAFF,
                UserRole.SECURITY,
            ]
        )
    ),
):
    pagination = Pagination(page=page, page_size=page_size)
    exhibition = ExhibitionService.get(db, exhibition_id)
    if not exhibition:
        raise HTTPException(status_code=404, detail="展览不存在")
    items, total = ExhibitionService.get_reservations(
        db, exhibition_id, pagination, visit_date, status
    )
    return PaginatedResponse(
        items=items,
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=(total + pagination.page_size - 1) // pagination.page_size,
    )


@router.get("/{exhibition_id}/quota/{visit_date}")
async def get_daily_quota_status(
    exhibition_id: int,
    visit_date: date,
    db: Session = Depends(get_db),
):
    return ExhibitionService.get_daily_quota_status(db, exhibition_id, visit_date)


@router.post("/reservations/{reservation_id}/checkin", response_model=VisitorReservationResponse)
async def checkin_reservation(
    reservation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            [
                UserRole.ADMIN,
                UserRole.EXHIBITION_STAFF,
                UserRole.SECURITY,
            ]
        )
    ),
):
    return ExhibitionService.checkin_reservation(db, reservation_id)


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

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas.common import (
    RestorationOrderCreate,
    RestorationOrderUpdate,
    RestorationOrderResponse,
    RestorationLogCreate,
    RestorationLogResponse,
    Pagination,
    PaginatedResponse,
)
from app.services.restoration_service import RestorationService
from app.security import get_current_user, require_roles
from app.enums import RestorationStatus, UserRole

router = APIRouter(prefix="/restoration", tags=["修复管理"])


@router.post("", response_model=RestorationOrderResponse)
async def create_restoration_order(
    obj_in: RestorationOrderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            [
                UserRole.ADMIN,
                UserRole.CURATOR,
                UserRole.RESTORER,
            ]
        )
    ),
):
    return RestorationService.create(db, obj_in, current_user.id)


@router.get("", response_model=PaginatedResponse[RestorationOrderResponse])
async def list_restoration_orders(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[RestorationStatus] = None,
    collection_id: Optional[int] = None,
    restorer_id: Optional[int] = None,
    priority: Optional[int] = None,
    is_quarantine_required: Optional[bool] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pagination = Pagination(page=page, page_size=page_size)
    items, total = RestorationService.list(
        db,
        pagination,
        status,
        collection_id,
        restorer_id,
        priority,
        is_quarantine_required,
    )
    return PaginatedResponse(
        items=items,
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=(total + pagination.page_size - 1) // pagination.page_size,
    )


@router.get("/{order_id}", response_model=RestorationOrderResponse)
async def get_restoration_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    order = RestorationService.get(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="修复工单不存在")
    return order


@router.put("/{order_id}", response_model=RestorationOrderResponse)
async def update_restoration_order(
    order_id: int,
    obj_in: RestorationOrderUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            [
                UserRole.ADMIN,
                UserRole.CURATOR,
                UserRole.RESTORER,
            ]
        )
    ),
):
    order = RestorationService.get(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="修复工单不存在")
    return RestorationService.update(db, order, obj_in, current_user.id)


@router.post("/logs", response_model=RestorationLogResponse)
async def add_restoration_log(
    obj_in: RestorationLogCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            [
                UserRole.ADMIN,
                UserRole.CURATOR,
                UserRole.RESTORER,
            ]
        )
    ),
):
    return RestorationService.add_log(db, obj_in, current_user.id)


@router.get("/{order_id}/logs", response_model=List[RestorationLogResponse])
async def get_restoration_logs(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    order = RestorationService.get(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="修复工单不存在")
    return RestorationService.get_logs(db, order_id)


@router.post("/update-quarantine")
async def update_quarantine_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            [
                UserRole.ADMIN,
                UserRole.CURATOR,
                UserRole.RESTORER,
                UserRole.WAREHOUSE_KEEPER,
            ]
        )
    ),
):
    orders = RestorationService.update_quarantine_status(db)
    return {"updated_count": len(orders)}


@router.get("/quarantine/summary")
async def get_quarantine_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return RestorationService.get_quarantine_summary(db)

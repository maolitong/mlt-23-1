from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas.common import (
    TransportRecordCreate,
    TransportRecordUpdate,
    TransportRecordResponse,
    TransportItemResponse,
    TransportNodeCreate,
    TransportNodeResponse,
    TransportExceptionCreate,
    TransportExceptionResponse,
    TransportExceptionResolve,
    Pagination,
    PaginatedResponse,
)
from app.services.transport_service import TransportService
from app.security import get_current_user, require_roles
from app.enums import TransportStatus, TransportExceptionType, UserRole

router = APIRouter(prefix="/transport", tags=["运输追踪"])


@router.post("", response_model=TransportRecordResponse)
async def create_transport(
    obj_in: TransportRecordCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles([UserRole.ADMIN, UserRole.CURATOR, UserRole.WAREHOUSE_KEEPER])
    ),
):
    return TransportService.create(db, obj_in, current_user.id)


@router.get("", response_model=PaginatedResponse[TransportRecordResponse])
async def list_transports(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[TransportStatus] = None,
    transport_type: Optional[str] = None,
    contract_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pagination = Pagination(page=page, page_size=page_size)
    items, total = TransportService.list(
        db, pagination, status, transport_type, contract_id
    )
    return PaginatedResponse(
        items=items,
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=(total + pagination.page_size - 1) // pagination.page_size,
    )


@router.get("/{transport_id}", response_model=TransportRecordResponse)
async def get_transport(
    transport_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    transport = TransportService.get(db, transport_id)
    if not transport:
        raise HTTPException(status_code=404, detail="运输记录不存在")
    return transport


@router.put("/{transport_id}", response_model=TransportRecordResponse)
async def update_transport(
    transport_id: int,
    obj_in: TransportRecordUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles([UserRole.ADMIN, UserRole.CURATOR, UserRole.WAREHOUSE_KEEPER])
    ),
):
    transport = TransportService.get(db, transport_id)
    if not transport:
        raise HTTPException(status_code=404, detail="运输记录不存在")
    return TransportService.update(db, transport, obj_in, current_user.id)


@router.get("/{transport_id}/items", response_model=List[TransportItemResponse])
async def get_transport_items(
    transport_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    transport = TransportService.get(db, transport_id)
    if not transport:
        raise HTTPException(status_code=404, detail="运输记录不存在")
    return TransportService.get_items(db, transport_id)


@router.post("/nodes", response_model=TransportNodeResponse)
async def add_transport_node(
    obj_in: TransportNodeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles([UserRole.ADMIN, UserRole.CURATOR, UserRole.WAREHOUSE_KEEPER])
    ),
):
    return TransportService.add_node(db, obj_in, current_user.id)


@router.get("/{transport_id}/nodes", response_model=List[TransportNodeResponse])
async def get_transport_nodes(
    transport_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    transport = TransportService.get(db, transport_id)
    if not transport:
        raise HTTPException(status_code=404, detail="运输记录不存在")
    return TransportService.get_nodes(db, transport_id)


@router.post("/exceptions", response_model=TransportExceptionResponse)
async def add_transport_exception(
    obj_in: TransportExceptionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles([UserRole.ADMIN, UserRole.CURATOR, UserRole.WAREHOUSE_KEEPER])
    ),
):
    return TransportService.add_exception(db, obj_in, current_user.id)


@router.get("/exceptions", response_model=List[TransportExceptionResponse])
async def list_transport_exceptions(
    transport_id: Optional[int] = None,
    is_resolved: Optional[bool] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return TransportService.get_exceptions(db, transport_id, is_resolved)


@router.put(
    "/exceptions/{exception_id}/resolve",
    response_model=TransportExceptionResponse,
)
async def resolve_exception(
    exception_id: int,
    obj_in: TransportExceptionResolve,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles([UserRole.ADMIN, UserRole.CURATOR])
    ),
):
    return TransportService.resolve_exception(
        db, exception_id, obj_in, current_user.id
    )


@router.get("/{transport_id}/summary")
async def get_transport_summary(
    transport_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return TransportService.get_transport_summary(db, transport_id)

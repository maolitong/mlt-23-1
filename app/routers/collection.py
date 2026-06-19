from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas.common import (
    CollectionCreate,
    CollectionUpdate,
    CollectionResponse,
    CollectionStatusTransition,
    CollectionStatusHistoryResponse,
    DigitalAssetCreate,
    DigitalAssetResponse,
    Pagination,
    PaginatedResponse,
)
from app.services.collection_service import CollectionService
from app.security import get_current_user, require_roles
from app.enums import CollectionStatus, ValueLevel, MaterialType, UserRole

router = APIRouter(prefix="/collections", tags=["藏品档案"])


@router.post("", response_model=CollectionResponse)
async def create_collection(
    obj_in: CollectionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles([UserRole.ADMIN, UserRole.CURATOR])
    ),
):
    return CollectionService.create(db, obj_in, current_user.id)


@router.get("", response_model=PaginatedResponse[CollectionResponse])
async def list_collections(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    status: Optional[CollectionStatus] = None,
    value_level: Optional[ValueLevel] = None,
    material: Optional[MaterialType] = None,
    keyword: Optional[str] = None,
    is_quarantined: Optional[bool] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pagination = Pagination(page=page, page_size=page_size)
    items, total = CollectionService.list(
        db, pagination, status, value_level, material, keyword, is_quarantined
    )
    return PaginatedResponse(
        items=items,
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=(total + pagination.page_size - 1) // pagination.page_size,
    )


@router.get("/{collection_id}", response_model=CollectionResponse)
async def get_collection(
    collection_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    collection = CollectionService.get(db, collection_id)
    if not collection:
        raise HTTPException(status_code=404, detail="藏品不存在")
    return collection


@router.get("/accession/{accession_number}", response_model=CollectionResponse)
async def get_collection_by_accession(
    accession_number: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    collection = CollectionService.get_by_accession(db, accession_number)
    if not collection:
        raise HTTPException(status_code=404, detail="藏品不存在")
    return collection


@router.put("/{collection_id}", response_model=CollectionResponse)
async def update_collection(
    collection_id: int,
    obj_in: CollectionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles([UserRole.ADMIN, UserRole.CURATOR])
    ),
):
    collection = CollectionService.get(db, collection_id)
    if not collection:
        raise HTTPException(status_code=404, detail="藏品不存在")
    return CollectionService.update(db, collection, obj_in, current_user.id)


@router.post("/{collection_id}/status", response_model=CollectionResponse)
async def transition_status(
    collection_id: int,
    transition: CollectionStatusTransition,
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
    return CollectionService.transition_status(
        db, collection_id, transition, current_user.id
    )


@router.get(
    "/{collection_id}/status-history",
    response_model=List[CollectionStatusHistoryResponse],
)
async def get_status_history(
    collection_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    collection = CollectionService.get(db, collection_id)
    if not collection:
        raise HTTPException(status_code=404, detail="藏品不存在")
    return CollectionService.get_status_history(db, collection_id)


@router.post(
    "/{collection_id}/quarantine", response_model=CollectionResponse
)
async def set_quarantine(
    collection_id: int,
    is_quarantined: bool,
    reason: str = "",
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
    return CollectionService.set_quarantine(
        db, collection_id, is_quarantined, reason, current_user.id
    )


@router.post("/digital-assets", response_model=DigitalAssetResponse)
async def add_digital_asset(
    obj_in: DigitalAssetCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles([UserRole.ADMIN, UserRole.CURATOR])
    ),
):
    return CollectionService.add_digital_asset(db, obj_in, current_user.id)


@router.get(
    "/{collection_id}/digital-assets", response_model=List[DigitalAssetResponse]
)
async def get_digital_assets(
    collection_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    collection = CollectionService.get(db, collection_id)
    if not collection:
        raise HTTPException(status_code=404, detail="藏品不存在")
    return CollectionService.get_digital_assets(db, collection_id)


@router.delete("/digital-assets/{asset_id}")
async def delete_digital_asset(
    asset_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles([UserRole.ADMIN, UserRole.CURATOR])
    ),
):
    CollectionService.delete_digital_asset(db, asset_id, current_user.id)
    return {"message": "数字资产已删除"}

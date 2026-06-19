from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas.common import (
    WarehouseCreate,
    WarehouseUpdate,
    WarehouseResponse,
    WarehouseLocationCreate,
    WarehouseLocationUpdate,
    WarehouseLocationResponse,
    SensorCreate,
    SensorResponse,
    SensorReadingResponse,
    Pagination,
    PaginatedResponse,
)
from app.services.warehouse_service import WarehouseService
from app.security import get_current_user, require_roles
from app.enums import UserRole

router = APIRouter(prefix="/warehouse", tags=["库房环境"])


@router.post("/warehouses", response_model=WarehouseResponse)
async def create_warehouse(
    obj_in: WarehouseCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.WAREHOUSE_KEEPER])),
):
    return WarehouseService.create_warehouse(db, obj_in, current_user.id)


@router.get("/warehouses", response_model=PaginatedResponse[WarehouseResponse])
async def list_warehouses(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    is_active: Optional[bool] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pagination = Pagination(page=page, page_size=page_size)
    items, total = WarehouseService.list_warehouses(db, pagination, is_active)
    return PaginatedResponse(
        items=items,
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=(total + pagination.page_size - 1) // pagination.page_size,
    )


@router.get("/warehouses/{warehouse_id}", response_model=WarehouseResponse)
async def get_warehouse(
    warehouse_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    warehouse = WarehouseService.get_warehouse(db, warehouse_id)
    if not warehouse:
        raise HTTPException(status_code=404, detail="库房不存在")
    return warehouse


@router.put("/warehouses/{warehouse_id}", response_model=WarehouseResponse)
async def update_warehouse(
    warehouse_id: int,
    obj_in: WarehouseUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.WAREHOUSE_KEEPER])),
):
    warehouse = WarehouseService.get_warehouse(db, warehouse_id)
    if not warehouse:
        raise HTTPException(status_code=404, detail="库房不存在")
    return WarehouseService.update_warehouse(db, warehouse, obj_in, current_user.id)


@router.post("/locations", response_model=WarehouseLocationResponse)
async def create_location(
    obj_in: WarehouseLocationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.WAREHOUSE_KEEPER])),
):
    return WarehouseService.create_location(db, obj_in, current_user.id)


@router.get("/locations", response_model=PaginatedResponse[WarehouseLocationResponse])
async def list_locations(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    warehouse_id: Optional[int] = None,
    zone: Optional[str] = None,
    is_active: Optional[bool] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pagination = Pagination(page=page, page_size=page_size)
    items, total = WarehouseService.list_locations(
        db, pagination, warehouse_id, zone, is_active
    )
    return PaginatedResponse(
        items=items,
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=(total + pagination.page_size - 1) // pagination.page_size,
    )


@router.get("/locations/{location_id}", response_model=WarehouseLocationResponse)
async def get_location(
    location_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    location = WarehouseService.get_location(db, location_id)
    if not location:
        raise HTTPException(status_code=404, detail="库位不存在")
    return location


@router.put("/locations/{location_id}", response_model=WarehouseLocationResponse)
async def update_location(
    location_id: int,
    obj_in: WarehouseLocationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.WAREHOUSE_KEEPER])),
):
    location = WarehouseService.get_location(db, location_id)
    if not location:
        raise HTTPException(status_code=404, detail="库位不存在")
    return WarehouseService.update_location(db, location, obj_in, current_user.id)


@router.post("/sensors", response_model=SensorResponse)
async def create_sensor(
    obj_in: SensorCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.WAREHOUSE_KEEPER])),
):
    return WarehouseService.create_sensor(db, obj_in, current_user.id)


@router.get("/sensors", response_model=PaginatedResponse[SensorResponse])
async def list_sensors(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    warehouse_id: Optional[int] = None,
    sensor_type: Optional[str] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pagination = Pagination(page=page, page_size=page_size)
    items, total = WarehouseService.list_sensors(
        db, pagination, warehouse_id, sensor_type, status
    )
    return PaginatedResponse(
        items=items,
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=(total + pagination.page_size - 1) // pagination.page_size,
    )


@router.get("/sensors/{sensor_id}", response_model=SensorResponse)
async def get_sensor(
    sensor_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    sensor = WarehouseService.get_sensor(db, sensor_id)
    if not sensor:
        raise HTTPException(status_code=404, detail="传感器不存在")
    return sensor


@router.post("/sensors/{sensor_id}/simulate", response_model=SensorReadingResponse)
async def simulate_sensor(
    sensor_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.WAREHOUSE_KEEPER])),
):
    return WarehouseService.simulate_sensor_reading(db, sensor_id)


@router.post("/sensors/simulate-all")
async def simulate_all_sensors(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.WAREHOUSE_KEEPER])),
):
    readings = WarehouseService.simulate_all_sensors(db)
    return {"simulated_count": len(readings)}


@router.get("/sensors/{sensor_id}/readings", response_model=PaginatedResponse[SensorReadingResponse])
async def get_sensor_readings(
    sensor_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    alerts_only: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pagination = Pagination(page=page, page_size=page_size)
    items, total = WarehouseService.get_sensor_readings(
        db, sensor_id, pagination, alerts_only=alerts_only
    )
    return PaginatedResponse(
        items=items,
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=(total + pagination.page_size - 1) // pagination.page_size,
    )


@router.get("/warehouses/{warehouse_id}/environment")
async def get_warehouse_environment(
    warehouse_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return WarehouseService.get_current_environmental_data(db, warehouse_id)

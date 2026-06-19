from typing import Optional
from datetime import date
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.services.report_service import ReportService
from app.security import get_current_user, require_roles
from app.enums import (
    CollectionStatus,
    ValueLevel,
    MaterialType,
    LoanStatus,
    ExhibitionStatus,
    TransportStatus,
    RestorationStatus,
    UserRole,
)

router = APIRouter(prefix="/reports", tags=["报表导出"])


@router.get("/dashboard")
async def get_dashboard_statistics(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return ReportService.get_dashboard_statistics(db)


@router.get("/collections/export")
async def export_collections(
    status: Optional[CollectionStatus] = None,
    value_level: Optional[ValueLevel] = None,
    material: Optional[MaterialType] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            [
                UserRole.ADMIN,
                UserRole.CURATOR,
            ]
        )
    ),
):
    return ReportService.generate_collection_report(
        db, status, value_level, material, start_date, end_date
    )


@router.get("/loans/export")
async def export_loans(
    status: Optional[LoanStatus] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            [
                UserRole.ADMIN,
                UserRole.CURATOR,
            ]
        )
    ),
):
    return ReportService.generate_loan_report(db, status, start_date, end_date)


@router.get("/exhibitions/export")
async def export_exhibitions(
    status: Optional[ExhibitionStatus] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            [
                UserRole.ADMIN,
                UserRole.CURATOR,
                UserRole.EXHIBITION_STAFF,
            ]
        )
    ),
):
    return ReportService.generate_exhibition_report(
        db, status, start_date, end_date
    )


@router.get("/transports/export")
async def export_transports(
    status: Optional[TransportStatus] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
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
    return ReportService.generate_transport_report(
        db, status, start_date, end_date
    )


@router.get("/restorations/export")
async def export_restorations(
    status: Optional[RestorationStatus] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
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
    return ReportService.generate_restoration_report(
        db, status, start_date, end_date
    )


@router.get("/warehouse/environment/export")
async def export_warehouse_environment(
    warehouse_id: Optional[int] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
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
    return ReportService.generate_warehouse_environment_report(
        db, warehouse_id, start_date, end_date
    )


@router.get("/audit/export")
async def export_audit_logs(
    table_name: Optional[str] = None,
    action: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
):
    return ReportService.generate_audit_report(
        db, table_name, action, start_date, end_date
    )

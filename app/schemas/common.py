from datetime import datetime, date
from typing import Optional, List, Any, Dict, Generic, TypeVar
from pydantic import BaseModel, Field, ConfigDict

T = TypeVar('T')

from app.enums import (
    CollectionStatus,
    ValueLevel,
    MaterialType,
    ExhibitionStatus,
    LoanStatus,
    TransportStatus,
    TransportExceptionType,
    RestorationStatus,
    UserRole,
)


class Pagination(BaseModel):
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)


class PaginatedResponse(BaseModel, Generic[T]):
    items: List[T]
    total: int
    page: int
    page_size: int
    total_pages: int


class UserBase(BaseModel):
    username: str
    email: str
    full_name: str
    role: UserRole
    department: Optional[str] = None
    phone: Optional[str] = None


class UserCreate(UserBase):
    password: str


class UserUpdate(BaseModel):
    email: Optional[str] = None
    full_name: Optional[str] = None
    role: Optional[UserRole] = None
    department: Optional[str] = None
    phone: Optional[str] = None
    is_active: Optional[bool] = None


class UserResponse(UserBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    is_active: bool
    created_at: datetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    username: Optional[str] = None


class LoginRequest(BaseModel):
    username: str
    password: str


class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    action: str
    table_name: str
    record_id: int
    old_values: Optional[Dict] = None
    new_values: Optional[Dict] = None
    ip_address: Optional[str] = None
    created_at: datetime
    user: Optional[UserResponse] = None


class DualSignatureBase(BaseModel):
    operation_type: str
    reference_id: int
    reference_table: str


class DualSignatureCreate(DualSignatureBase):
    pass


class DualSignatureSign(BaseModel):
    signature: str
    is_first: bool = True


class DualSignatureResponse(DualSignatureBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    first_signer_id: Optional[int] = None
    first_signed_at: Optional[datetime] = None
    second_signer_id: Optional[int] = None
    second_signed_at: Optional[datetime] = None
    is_approved: bool
    is_rejected: bool
    created_at: datetime


class CollectionDimensions(BaseModel):
    length_cm: Optional[float] = None
    width_cm: Optional[float] = None
    height_cm: Optional[float] = None
    diameter_cm: Optional[float] = None
    depth_cm: Optional[float] = None


class CollectionBase(BaseModel):
    accession_number: str
    name: str
    alternative_names: Optional[List[str]] = None
    description: Optional[str] = None
    era: str
    dynasty: Optional[str] = None
    material: MaterialType
    material_detail: Optional[str] = None
    dimensions: Optional[CollectionDimensions] = None
    weight_grams: Optional[float] = None
    value_level: ValueLevel
    estimated_value: Optional[float] = None
    currency: str = "CNY"
    provenance: Optional[str] = None
    acquisition_date: Optional[date] = None
    acquisition_method: Optional[str] = None
    donor: Optional[str] = None
    location_id: Optional[int] = None
    notes: Optional[str] = None


class CollectionCreate(CollectionBase):
    pass


class CollectionUpdate(BaseModel):
    name: Optional[str] = None
    alternative_names: Optional[List[str]] = None
    description: Optional[str] = None
    era: Optional[str] = None
    dynasty: Optional[str] = None
    material: Optional[MaterialType] = None
    material_detail: Optional[str] = None
    dimensions: Optional[CollectionDimensions] = None
    weight_grams: Optional[float] = None
    value_level: Optional[ValueLevel] = None
    estimated_value: Optional[float] = None
    provenance: Optional[str] = None
    location_id: Optional[int] = None
    is_quarantined: Optional[bool] = None
    quarantine_reason: Optional[str] = None
    notes: Optional[str] = None


class CollectionResponse(CollectionBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: CollectionStatus
    is_quarantined: bool
    quarantine_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class CollectionStatusTransition(BaseModel):
    to_status: CollectionStatus
    reason: str


class CollectionStatusHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    collection_id: int
    from_status: CollectionStatus
    to_status: CollectionStatus
    reason: Optional[str] = None
    operator_id: Optional[int] = None
    reference_type: Optional[str] = None
    created_at: datetime


class DigitalAssetBase(BaseModel):
    asset_type: str
    file_path: str
    file_name: Optional[str] = None
    file_size: Optional[int] = None
    mime_type: Optional[str] = None
    description: Optional[str] = None
    is_primary: bool = False
    asset_metadata: Optional[Dict] = None


class DigitalAssetCreate(DigitalAssetBase):
    collection_id: int


class DigitalAssetResponse(DigitalAssetBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    collection_id: int
    created_at: datetime


class WarehouseBase(BaseModel):
    code: str
    name: str
    description: Optional[str] = None
    address: Optional[str] = None
    area_sqm: Optional[float] = None
    temperature_min: float = 18.0
    temperature_max: float = 22.0
    humidity_min: float = 45.0
    humidity_max: float = 55.0
    security_level: int = 1


class WarehouseCreate(WarehouseBase):
    pass


class WarehouseUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    address: Optional[str] = None
    temperature_min: Optional[float] = None
    temperature_max: Optional[float] = None
    humidity_min: Optional[float] = None
    humidity_max: Optional[float] = None
    security_level: Optional[int] = None
    is_active: Optional[bool] = None


class WarehouseResponse(WarehouseBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    is_active: bool
    created_at: datetime


class WarehouseLocationBase(BaseModel):
    warehouse_id: int
    code: str
    zone: Optional[str] = None
    row: Optional[str] = None
    shelf: Optional[str] = None
    position: Optional[str] = None
    description: Optional[str] = None
    max_capacity: int = 10


class WarehouseLocationCreate(WarehouseLocationBase):
    pass


class WarehouseLocationUpdate(BaseModel):
    code: Optional[str] = None
    zone: Optional[str] = None
    row: Optional[str] = None
    shelf: Optional[str] = None
    position: Optional[str] = None
    description: Optional[str] = None
    max_capacity: Optional[int] = None
    is_active: Optional[bool] = None


class WarehouseLocationResponse(WarehouseLocationBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    current_count: int
    is_active: bool
    created_at: datetime


class SensorBase(BaseModel):
    warehouse_id: int
    code: str
    sensor_type: str
    location: Optional[str] = None


class SensorCreate(SensorBase):
    pass


class SensorResponse(SensorBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: str
    last_reading_time: Optional[datetime] = None
    last_temperature: Optional[float] = None
    last_humidity: Optional[float] = None
    created_at: datetime


class SensorReadingCreate(BaseModel):
    sensor_id: int
    temperature: Optional[float] = None
    humidity: Optional[float] = None


class SensorReadingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sensor_id: int
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    reading_time: datetime
    is_alert: bool
    alert_type: Optional[str] = None


class ExhibitionBase(BaseModel):
    code: str
    name: str
    description: Optional[str] = None
    venue: Optional[str] = None
    location: Optional[str] = None
    start_date: date
    end_date: date
    lighting_requirements: Optional[Dict] = None
    security_requirements: Optional[Dict] = None
    environmental_requirements: Optional[Dict] = None
    curator_id: Optional[int] = None
    daily_quota: int = 100
    notes: Optional[str] = None


class ExhibitionCreate(ExhibitionBase):
    pass


class ExhibitionUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    venue: Optional[str] = None
    location: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: Optional[ExhibitionStatus] = None
    lighting_requirements: Optional[Dict] = None
    security_requirements: Optional[Dict] = None
    environmental_requirements: Optional[Dict] = None
    curator_id: Optional[int] = None
    daily_quota: Optional[int] = None
    notes: Optional[str] = None


class ExhibitionResponse(ExhibitionBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: ExhibitionStatus
    created_at: datetime


class ExhibitionItemBase(BaseModel):
    exhibition_id: int
    collection_id: int
    display_location: Optional[str] = None
    display_sequence: int = 0
    lighting_scheme: Optional[Dict] = None
    security_level: int = 1


class ExhibitionItemCreate(ExhibitionItemBase):
    pass


class ExhibitionItemResponse(ExhibitionItemBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    condition_before: Optional[Dict] = None
    condition_after: Optional[Dict] = None
    created_at: datetime


class VisitorReservationBase(BaseModel):
    exhibition_id: int
    visitor_name: str
    visitor_phone: str
    visitor_id_card: Optional[str] = None
    visit_date: date
    visitor_count: int = 1
    notes: Optional[str] = None


class VisitorReservationCreate(VisitorReservationBase):
    pass


class VisitorReservationResponse(VisitorReservationBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: str
    check_in_time: Optional[datetime] = None
    created_at: datetime


class LoanContractBase(BaseModel):
    contract_number: str
    title: str
    borrower_name: str
    borrower_contact: Optional[str] = None
    lender_contact: Optional[str] = None
    purpose: Optional[str] = None
    start_date: date
    end_date: date
    insurance_company: Optional[str] = None
    insurance_policy_number: Optional[str] = None
    insurance_amount: Optional[float] = None
    insurance_expiry: Optional[date] = None
    transport_company: Optional[str] = None
    transport_method: Optional[str] = None
    special_instructions: Optional[str] = None
    handover_location: Optional[str] = None
    return_location: Optional[str] = None


class LoanContractCreate(LoanContractBase):
    collection_ids: List[int] = []


class LoanContractUpdate(BaseModel):
    title: Optional[str] = None
    borrower_name: Optional[str] = None
    borrower_contact: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: Optional[LoanStatus] = None
    insurance_company: Optional[str] = None
    insurance_policy_number: Optional[str] = None
    insurance_amount: Optional[float] = None
    special_instructions: Optional[str] = None


class LoanContractResponse(LoanContractBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: LoanStatus
    created_at: datetime


class LoanItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    contract_id: int
    collection_id: int
    condition_report_before: Optional[Dict] = None
    condition_report_after: Optional[Dict] = None
    packing_requirements: Optional[Dict] = None
    special_handling: Optional[str] = None
    created_at: datetime


class HandoverChecklistBase(BaseModel):
    contract_id: int
    item_name: str
    item_description: Optional[str] = None
    quantity: int = 1
    unit: str = "件"
    handover_type: str


class HandoverChecklistCreate(HandoverChecklistBase):
    pass


class HandoverChecklistResponse(HandoverChecklistBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    is_verified: bool
    verified_by: Optional[int] = None
    verified_at: Optional[datetime] = None
    created_at: datetime


class TransportRecordBase(BaseModel):
    tracking_number: str
    contract_id: Optional[int] = None
    transport_type: str
    origin: str
    destination: str
    planned_departure: Optional[datetime] = None
    planned_arrival: Optional[datetime] = None
    carrier: Optional[str] = None
    driver_name: Optional[str] = None
    vehicle_number: Optional[str] = None
    packaging_details: Optional[Dict] = None
    security_seal_number: Optional[str] = None


class TransportRecordCreate(TransportRecordBase):
    collection_ids: List[int] = []


class TransportRecordUpdate(BaseModel):
    status: Optional[TransportStatus] = None
    actual_departure: Optional[datetime] = None
    actual_arrival: Optional[datetime] = None
    carrier: Optional[str] = None
    driver_name: Optional[str] = None
    vehicle_number: Optional[str] = None


class TransportRecordResponse(TransportRecordBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: TransportStatus
    actual_departure: Optional[datetime] = None
    actual_arrival: Optional[datetime] = None
    created_at: datetime


class TransportItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    transport_id: int
    collection_id: int
    packaging_condition: Optional[str] = None
    condition_before: Optional[Dict] = None
    condition_after: Optional[Dict] = None
    created_at: datetime


class TransportNodeBase(BaseModel):
    transport_id: int
    node_name: str
    node_location: Optional[str] = None
    arrival_time: Optional[datetime] = None
    departure_time: Optional[datetime] = None
    status: Optional[str] = None
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    handler: Optional[str] = None
    notes: Optional[str] = None


class TransportNodeCreate(TransportNodeBase):
    pass


class TransportNodeResponse(TransportNodeBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime


class TransportExceptionBase(BaseModel):
    transport_id: int
    exception_type: TransportExceptionType
    description: str
    location: Optional[str] = None
    reported_by: Optional[str] = None
    severity: str = "medium"


class TransportExceptionCreate(TransportExceptionBase):
    pass


class TransportExceptionResolve(BaseModel):
    resolution: str
    resolved_by: str


class TransportExceptionResponse(TransportExceptionBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    reported_at: datetime
    resolution: Optional[str] = None
    resolved_at: Optional[datetime] = None
    resolved_by: Optional[str] = None
    is_resolved: bool
    created_at: datetime


class RestorationOrderBase(BaseModel):
    order_number: str
    collection_id: int
    title: str
    description: Optional[str] = None
    reason: str
    requester_id: Optional[int] = None
    restorer_id: Optional[int] = None
    priority: int = 3
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    condition_before: Optional[Dict] = None
    materials_used: Optional[Dict] = None
    restoration_methods: Optional[Dict] = None
    cost_estimate: Optional[float] = None
    is_quarantine_required: bool = False
    quarantine_days: int = 0
    notes: Optional[str] = None


class RestorationOrderCreate(RestorationOrderBase):
    pass


class RestorationOrderUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[RestorationStatus] = None
    restorer_id: Optional[int] = None
    priority: Optional[int] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    actual_start_date: Optional[date] = None
    actual_end_date: Optional[date] = None
    condition_after: Optional[Dict] = None
    materials_used: Optional[Dict] = None
    restoration_methods: Optional[Dict] = None
    actual_cost: Optional[float] = None
    is_quarantine_required: Optional[bool] = None
    quarantine_days: Optional[int] = None
    quarantine_start_date: Optional[date] = None
    quarantine_end_date: Optional[date] = None
    notes: Optional[str] = None


class RestorationOrderResponse(RestorationOrderBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: RestorationStatus
    actual_start_date: Optional[date] = None
    actual_end_date: Optional[date] = None
    condition_after: Optional[Dict] = None
    actual_cost: Optional[float] = None
    quarantine_start_date: Optional[date] = None
    quarantine_end_date: Optional[date] = None
    created_at: datetime


class RestorationLogBase(BaseModel):
    order_id: int
    log_type: str
    description: str
    operator_id: Optional[int] = None
    images: Optional[List[str]] = None


class RestorationLogCreate(RestorationLogBase):
    pass


class RestorationLogResponse(RestorationLogBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    timestamp: datetime
    created_at: datetime


class ConflictCheckRequest(BaseModel):
    collection_ids: List[int]
    start_date: date
    end_date: date
    exclude_contract_id: Optional[int] = None


class ConflictCheckResponse(BaseModel):
    has_conflict: bool
    conflicts: List[Dict]


class OutboundApprovalRequest(BaseModel):
    collection_ids: List[int]
    purpose: str
    reference_type: str
    reference_id: int


class StockOutResponse(BaseModel):
    success: bool
    message: str
    dual_signature_id: Optional[int] = None
    signed_count: int
    required_count: int

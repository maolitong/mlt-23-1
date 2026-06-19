from datetime import datetime
import hashlib
import json
from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    ForeignKey,
    Float,
    Boolean,
    Text,
    Date,
    JSON,
    Enum as SAEnum,
)
from sqlalchemy.orm import relationship
from sqlalchemy.ext.declarative import declared_attr
from sqlalchemy.event import listens_for

from app.database import Base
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


class TimestampMixin:
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )


class AuditLog(TimestampMixin, Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    action = Column(String(100), nullable=False)
    table_name = Column(String(100), nullable=False)
    record_id = Column(Integer, nullable=False)
    old_values = Column(JSON)
    new_values = Column(JSON)
    ip_address = Column(String(50))
    user_agent = Column(String(255))
    signature = Column(String(255), nullable=False)
    previous_signature = Column(String(255))
    block_hash = Column(String(255), nullable=False)

    user = relationship("User", back_populates="audit_logs")

    @staticmethod
    def generate_signature(
        user_id, action, table_name, record_id, new_values, previous_signature
    ):
        if isinstance(new_values, dict):
            new_values_str = json.dumps(new_values, sort_keys=True, default=str)
        else:
            new_values_str = str(new_values) if new_values is not None else "null"

        data = {
            "user_id": user_id,
            "action": action,
            "table_name": table_name,
            "record_id": record_id,
            "new_values_hash": hashlib.sha256(new_values_str.encode()).hexdigest(),
            "previous_signature": previous_signature,
        }
        data_str = json.dumps(data, sort_keys=True, default=str)
        return hashlib.sha256(data_str.encode()).hexdigest()

    @staticmethod
    def get_last_signature(db):
        last_log = (
            db.query(AuditLog).order_by(AuditLog.id.desc()).first()
        )
        return last_log.block_hash if last_log else "genesis"


class DualSignature(TimestampMixin, Base):
    __tablename__ = "dual_signatures"

    id = Column(Integer, primary_key=True, index=True)
    operation_type = Column(String(100), nullable=False)
    reference_id = Column(Integer, nullable=False)
    reference_table = Column(String(100), nullable=False)
    first_signer_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    first_signature = Column(String(255), nullable=False)
    first_signed_at = Column(DateTime)
    second_signer_id = Column(Integer, ForeignKey("users.id"))
    second_signature = Column(String(255))
    second_signed_at = Column(DateTime)
    is_approved = Column(Boolean, default=False)
    is_rejected = Column(Boolean, default=False)
    reject_reason = Column(String(500))
    expires_at = Column(DateTime)

    first_signer = relationship(
        "User", foreign_keys=[first_signer_id], back_populates="first_signatures"
    )
    second_signer = relationship(
        "User", foreign_keys=[second_signer_id], back_populates="second_signatures"
    )

    def sign(self, user_id, signature, is_first=True):
        now = datetime.utcnow()
        if is_first:
            self.first_signer_id = user_id
            self.first_signature = signature
            self.first_signed_at = now
        else:
            self.second_signer_id = user_id
            self.second_signature = signature
            self.second_signed_at = now
            self.is_approved = True


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    email = Column(String(100), unique=True, index=True, nullable=False)
    full_name = Column(String(100), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(SAEnum(UserRole), nullable=False)
    department = Column(String(100))
    phone = Column(String(20))
    is_active = Column(Boolean, default=True)

    audit_logs = relationship("AuditLog", back_populates="user")
    first_signatures = relationship(
        "DualSignature",
        foreign_keys=[DualSignature.first_signer_id],
        back_populates="first_signer",
    )
    second_signatures = relationship(
        "DualSignature",
        foreign_keys=[DualSignature.second_signer_id],
        back_populates="second_signer",
    )


class Collection(TimestampMixin, Base):
    __tablename__ = "collections"

    id = Column(Integer, primary_key=True, index=True)
    accession_number = Column(String(50), unique=True, index=True, nullable=False)
    name = Column(String(200), nullable=False)
    alternative_names = Column(JSON)
    description = Column(Text)
    era = Column(String(100), nullable=False)
    dynasty = Column(String(50))
    material = Column(SAEnum(MaterialType), nullable=False)
    material_detail = Column(String(200))
    dimensions = Column(JSON)
    weight_grams = Column(Float)
    value_level = Column(SAEnum(ValueLevel), nullable=False)
    estimated_value = Column(Float)
    currency = Column(String(10), default="CNY")
    provenance = Column(Text)
    acquisition_date = Column(Date)
    acquisition_method = Column(String(100))
    donor = Column(String(200))
    status = Column(SAEnum(CollectionStatus), default=CollectionStatus.IN_STOCK)
    location_id = Column(Integer, ForeignKey("warehouse_locations.id"))
    is_quarantined = Column(Boolean, default=False)
    quarantine_reason = Column(String(500))
    notes = Column(Text)
    custom_attributes = Column(JSON)

    location = relationship("WarehouseLocation", back_populates="collections")
    digital_assets = relationship(
        "DigitalAsset", back_populates="collection", cascade="all, delete-orphan"
    )
    status_history = relationship(
        "CollectionStatusHistory",
        back_populates="collection",
        cascade="all, delete-orphan",
    )
    exhibition_items = relationship(
        "ExhibitionItem", back_populates="collection"
    )
    loan_items = relationship("LoanItem", back_populates="collection")
    transport_items = relationship("TransportItem", back_populates="collection")
    restoration_orders = relationship(
        "RestorationOrder", back_populates="collection"
    )

    def can_transition_to(self, new_status: CollectionStatus) -> bool:
        valid_transitions = {
            CollectionStatus.IN_STOCK: [
                CollectionStatus.ON_EXHIBITION,
                CollectionStatus.ON_LOAN,
                CollectionStatus.IN_RESTORATION,
                CollectionStatus.DECOMMISSIONED,
            ],
            CollectionStatus.ON_EXHIBITION: [
                CollectionStatus.IN_STOCK,
                CollectionStatus.IN_RESTORATION,
            ],
            CollectionStatus.ON_LOAN: [
                CollectionStatus.IN_STOCK,
                CollectionStatus.IN_RESTORATION,
            ],
            CollectionStatus.IN_RESTORATION: [CollectionStatus.IN_STOCK],
            CollectionStatus.DECOMMISSIONED: [],
        }
        return new_status in valid_transitions.get(self.status, [])


class CollectionStatusHistory(TimestampMixin, Base):
    __tablename__ = "collection_status_history"

    id = Column(Integer, primary_key=True, index=True)
    collection_id = Column(
        Integer, ForeignKey("collections.id"), nullable=False
    )
    from_status = Column(SAEnum(CollectionStatus), nullable=False)
    to_status = Column(SAEnum(CollectionStatus), nullable=False)
    reason = Column(String(500))
    operator_id = Column(Integer, ForeignKey("users.id"))
    reference_id = Column(Integer)
    reference_type = Column(String(100))

    collection = relationship("Collection", back_populates="status_history")
    operator = relationship("User")


class DigitalAsset(TimestampMixin, Base):
    __tablename__ = "digital_assets"

    id = Column(Integer, primary_key=True, index=True)
    collection_id = Column(
        Integer, ForeignKey("collections.id"), nullable=False
    )
    asset_type = Column(String(50), nullable=False)
    file_path = Column(String(500), nullable=False)
    file_name = Column(String(200))
    file_size = Column(Integer)
    mime_type = Column(String(100))
    description = Column(String(500))
    is_primary = Column(Boolean, default=False)
    asset_metadata = Column(JSON)

    collection = relationship("Collection", back_populates="digital_assets")


class Warehouse(TimestampMixin, Base):
    __tablename__ = "warehouses"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(50), unique=True, index=True, nullable=False)
    name = Column(String(200), nullable=False)
    description = Column(Text)
    address = Column(String(500))
    area_sqm = Column(Float)
    temperature_min = Column(Float, default=18.0)
    temperature_max = Column(Float, default=22.0)
    humidity_min = Column(Float, default=45.0)
    humidity_max = Column(Float, default=55.0)
    security_level = Column(Integer, default=1)
    is_active = Column(Boolean, default=True)

    locations = relationship(
        "WarehouseLocation", back_populates="warehouse", cascade="all, delete-orphan"
    )
    sensors = relationship(
        "Sensor", back_populates="warehouse", cascade="all, delete-orphan"
    )


class WarehouseLocation(TimestampMixin, Base):
    __tablename__ = "warehouse_locations"

    id = Column(Integer, primary_key=True, index=True)
    warehouse_id = Column(Integer, ForeignKey("warehouses.id"), nullable=False)
    code = Column(String(50), unique=True, index=True, nullable=False)
    zone = Column(String(50))
    row = Column(String(20))
    shelf = Column(String(20))
    position = Column(String(20))
    description = Column(String(500))
    max_capacity = Column(Integer, default=10)
    current_count = Column(Integer, default=0)
    is_active = Column(Boolean, default=True)

    warehouse = relationship("Warehouse", back_populates="locations")
    collections = relationship("Collection", back_populates="location")


class Sensor(TimestampMixin, Base):
    __tablename__ = "sensors"

    id = Column(Integer, primary_key=True, index=True)
    warehouse_id = Column(Integer, ForeignKey("warehouses.id"), nullable=False)
    code = Column(String(50), unique=True, index=True, nullable=False)
    sensor_type = Column(String(50), nullable=False)
    location = Column(String(200))
    status = Column(String(20), default="active")
    last_reading_time = Column(DateTime)
    last_temperature = Column(Float)
    last_humidity = Column(Float)

    warehouse = relationship("Warehouse", back_populates="sensors")
    readings = relationship(
        "SensorReading", back_populates="sensor", cascade="all, delete-orphan"
    )


class SensorReading(TimestampMixin, Base):
    __tablename__ = "sensor_readings"

    id = Column(Integer, primary_key=True, index=True)
    sensor_id = Column(Integer, ForeignKey("sensors.id"), nullable=False)
    temperature = Column(Float)
    humidity = Column(Float)
    reading_time = Column(DateTime, default=datetime.utcnow)
    is_alert = Column(Boolean, default=False)
    alert_type = Column(String(50))

    sensor = relationship("Sensor", back_populates="readings")


class Exhibition(TimestampMixin, Base):
    __tablename__ = "exhibitions"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(50), unique=True, index=True, nullable=False)
    name = Column(String(200), nullable=False)
    description = Column(Text)
    venue = Column(String(200))
    location = Column(String(500))
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    status = Column(SAEnum(ExhibitionStatus), default=ExhibitionStatus.PLANNED)
    lighting_requirements = Column(JSON)
    security_requirements = Column(JSON)
    environmental_requirements = Column(JSON)
    curator_id = Column(Integer, ForeignKey("users.id"))
    daily_quota = Column(Integer, default=100)
    notes = Column(Text)

    curator = relationship("User")
    items = relationship(
        "ExhibitionItem", back_populates="exhibition", cascade="all, delete-orphan"
    )
    reservations = relationship(
        "VisitorReservation",
        back_populates="exhibition",
        cascade="all, delete-orphan",
    )


class ExhibitionItem(TimestampMixin, Base):
    __tablename__ = "exhibition_items"

    id = Column(Integer, primary_key=True, index=True)
    exhibition_id = Column(Integer, ForeignKey("exhibitions.id"), nullable=False)
    collection_id = Column(Integer, ForeignKey("collections.id"), nullable=False)
    display_location = Column(String(200))
    display_sequence = Column(Integer, default=0)
    lighting_scheme = Column(JSON)
    security_level = Column(Integer, default=1)
    condition_before = Column(JSON)
    condition_after = Column(JSON)

    exhibition = relationship("Exhibition", back_populates="items")
    collection = relationship("Collection", back_populates="exhibition_items")


class VisitorReservation(TimestampMixin, Base):
    __tablename__ = "visitor_reservations"

    id = Column(Integer, primary_key=True, index=True)
    exhibition_id = Column(Integer, ForeignKey("exhibitions.id"), nullable=False)
    visitor_name = Column(String(100), nullable=False)
    visitor_phone = Column(String(20), nullable=False)
    visitor_id_card = Column(String(30))
    visit_date = Column(Date, nullable=False)
    visitor_count = Column(Integer, default=1)
    status = Column(String(20), default="confirmed")
    check_in_time = Column(DateTime)
    notes = Column(String(500))

    exhibition = relationship("Exhibition", back_populates="reservations")


class LoanContract(TimestampMixin, Base):
    __tablename__ = "loan_contracts"

    id = Column(Integer, primary_key=True, index=True)
    contract_number = Column(String(50), unique=True, index=True, nullable=False)
    title = Column(String(200), nullable=False)
    borrower_name = Column(String(200), nullable=False)
    borrower_contact = Column(String(200))
    lender_contact = Column(String(200))
    purpose = Column(Text)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    status = Column(SAEnum(LoanStatus), default=LoanStatus.DRAFT)
    insurance_company = Column(String(200))
    insurance_policy_number = Column(String(100))
    insurance_amount = Column(Float)
    insurance_expiry = Column(Date)
    transport_company = Column(String(200))
    transport_method = Column(String(100))
    special_instructions = Column(Text)
    handover_location = Column(String(500))
    return_location = Column(String(500))
    handover_signature_1 = Column(String(255))
    handover_signature_2 = Column(String(255))
    return_signature_1 = Column(String(255))
    return_signature_2 = Column(String(255))
    dual_signature_id = Column(Integer, ForeignKey("dual_signatures.id"))

    items = relationship(
        "LoanItem", back_populates="contract", cascade="all, delete-orphan"
    )
    handover_checklist = relationship(
        "HandoverChecklist",
        back_populates="contract",
        cascade="all, delete-orphan",
    )
    transport_records = relationship("TransportRecord", back_populates="contract")
    dual_signature = relationship("DualSignature")


class LoanItem(TimestampMixin, Base):
    __tablename__ = "loan_items"

    id = Column(Integer, primary_key=True, index=True)
    contract_id = Column(Integer, ForeignKey("loan_contracts.id"), nullable=False)
    collection_id = Column(Integer, ForeignKey("collections.id"), nullable=False)
    condition_report_before = Column(JSON)
    condition_report_after = Column(JSON)
    packing_requirements = Column(JSON)
    special_handling = Column(Text)

    contract = relationship("LoanContract", back_populates="items")
    collection = relationship("Collection", back_populates="loan_items")


class HandoverChecklist(TimestampMixin, Base):
    __tablename__ = "handover_checklists"

    id = Column(Integer, primary_key=True, index=True)
    contract_id = Column(Integer, ForeignKey("loan_contracts.id"), nullable=False)
    item_name = Column(String(200), nullable=False)
    item_description = Column(String(500))
    quantity = Column(Integer, default=1)
    unit = Column(String(20), default="件")
    is_verified = Column(Boolean, default=False)
    verified_by = Column(Integer, ForeignKey("users.id"))
    verified_at = Column(DateTime)
    handover_type = Column(String(20))

    contract = relationship("LoanContract", back_populates="handover_checklist")
    verifier = relationship("User", foreign_keys=[verified_by])


class TransportRecord(TimestampMixin, Base):
    __tablename__ = "transport_records"

    id = Column(Integer, primary_key=True, index=True)
    tracking_number = Column(String(50), unique=True, index=True, nullable=False)
    contract_id = Column(Integer, ForeignKey("loan_contracts.id"))
    transport_type = Column(String(20), nullable=False)
    origin = Column(String(500), nullable=False)
    destination = Column(String(500), nullable=False)
    planned_departure = Column(DateTime)
    planned_arrival = Column(DateTime)
    actual_departure = Column(DateTime)
    actual_arrival = Column(DateTime)
    status = Column(SAEnum(TransportStatus), default=TransportStatus.PENDING)
    carrier = Column(String(200))
    driver_name = Column(String(100))
    vehicle_number = Column(String(50))
    packaging_details = Column(JSON)
    security_seal_number = Column(String(100))

    contract = relationship("LoanContract", back_populates="transport_records")
    items = relationship(
        "TransportItem", back_populates="transport", cascade="all, delete-orphan"
    )
    nodes = relationship(
        "TransportNode", back_populates="transport", cascade="all, delete-orphan"
    )
    exceptions = relationship(
        "TransportException", back_populates="transport", cascade="all, delete-orphan"
    )


class TransportItem(TimestampMixin, Base):
    __tablename__ = "transport_items"

    id = Column(Integer, primary_key=True, index=True)
    transport_id = Column(Integer, ForeignKey("transport_records.id"), nullable=False)
    collection_id = Column(Integer, ForeignKey("collections.id"), nullable=False)
    packaging_condition = Column(String(200))
    condition_before = Column(JSON)
    condition_after = Column(JSON)

    transport = relationship("TransportRecord", back_populates="items")
    collection = relationship("Collection", back_populates="transport_items")


class TransportNode(TimestampMixin, Base):
    __tablename__ = "transport_nodes"

    id = Column(Integer, primary_key=True, index=True)
    transport_id = Column(Integer, ForeignKey("transport_records.id"), nullable=False)
    node_name = Column(String(200), nullable=False)
    node_location = Column(String(500))
    arrival_time = Column(DateTime)
    departure_time = Column(DateTime)
    status = Column(String(50))
    temperature = Column(Float)
    humidity = Column(Float)
    handler = Column(String(100))
    notes = Column(String(500))

    transport = relationship("TransportRecord", back_populates="nodes")


class TransportException(TimestampMixin, Base):
    __tablename__ = "transport_exceptions"

    id = Column(Integer, primary_key=True, index=True)
    transport_id = Column(Integer, ForeignKey("transport_records.id"), nullable=False)
    exception_type = Column(SAEnum(TransportExceptionType), nullable=False)
    description = Column(Text, nullable=False)
    location = Column(String(500))
    reported_at = Column(DateTime, default=datetime.utcnow)
    reported_by = Column(String(100))
    severity = Column(String(20), default="medium")
    resolution = Column(Text)
    resolved_at = Column(DateTime)
    resolved_by = Column(String(100))
    is_resolved = Column(Boolean, default=False)

    transport = relationship("TransportRecord", back_populates="exceptions")


class RestorationOrder(TimestampMixin, Base):
    __tablename__ = "restoration_orders"

    id = Column(Integer, primary_key=True, index=True)
    order_number = Column(String(50), unique=True, index=True, nullable=False)
    collection_id = Column(Integer, ForeignKey("collections.id"), nullable=False)
    title = Column(String(200), nullable=False)
    description = Column(Text)
    reason = Column(Text, nullable=False)
    status = Column(SAEnum(RestorationStatus), default=RestorationStatus.PENDING)
    requester_id = Column(Integer, ForeignKey("users.id"))
    restorer_id = Column(Integer, ForeignKey("users.id"))
    priority = Column(Integer, default=3)
    start_date = Column(Date)
    end_date = Column(Date)
    actual_start_date = Column(Date)
    actual_end_date = Column(Date)
    condition_before = Column(JSON)
    condition_after = Column(JSON)
    materials_used = Column(JSON)
    restoration_methods = Column(JSON)
    cost_estimate = Column(Float)
    actual_cost = Column(Float)
    is_quarantine_required = Column(Boolean, default=False)
    quarantine_days = Column(Integer, default=0)
    quarantine_start_date = Column(Date)
    quarantine_end_date = Column(Date)
    notes = Column(Text)

    collection = relationship("Collection", back_populates="restoration_orders")
    requester = relationship("User", foreign_keys=[requester_id])
    restorer = relationship("User", foreign_keys=[restorer_id])
    logs = relationship(
        "RestorationLog", back_populates="order", cascade="all, delete-orphan"
    )


class RestorationLog(TimestampMixin, Base):
    __tablename__ = "restoration_logs"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("restoration_orders.id"), nullable=False)
    log_type = Column(String(50), nullable=False)
    description = Column(Text, nullable=False)
    operator_id = Column(Integer, ForeignKey("users.id"))
    timestamp = Column(DateTime, default=datetime.utcnow)
    images = Column(JSON)

    order = relationship("RestorationOrder", back_populates="logs")
    operator = relationship("User")

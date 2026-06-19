from enum import Enum


class CollectionStatus(str, Enum):
    IN_STOCK = "in_stock"
    ON_EXHIBITION = "on_exhibition"
    ON_LOAN = "on_loan"
    IN_RESTORATION = "in_restoration"
    DECOMMISSIONED = "decommissioned"


class ValueLevel(str, Enum):
    NATIONAL_TREASURE = "national_treasure"
    FIRST_CLASS = "first_class"
    SECOND_CLASS = "second_class"
    THIRD_CLASS = "third_class"
    GENERAL = "general"


class MaterialType(str, Enum):
    PORCELAIN = "porcelain"
    JADE = "jade"
    BRONZE = "bronze"
    PAINTING = "painting"
    CALLIGRAPHY = "calligraphy"
    SCULPTURE = "sculpture"
    TEXTILE = "textile"
    WOOD = "wood"
    METAL = "metal"
    GLASS = "glass"
    OTHER = "other"


class ExhibitionStatus(str, Enum):
    PLANNED = "planned"
    PREPARING = "preparing"
    ONGOING = "ongoing"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class LoanStatus(str, Enum):
    DRAFT = "draft"
    APPROVED = "approved"
    IN_TRANSIT_OUT = "in_transit_out"
    BORROWED = "borrowed"
    IN_TRANSIT_RETURN = "in_transit_return"
    RETURNED = "returned"
    CANCELLED = "cancelled"


class TransportStatus(str, Enum):
    PENDING = "pending"
    PICKED_UP = "picked_up"
    IN_TRANSIT = "in_transit"
    CUSTOMS = "customs"
    DELIVERED = "delivered"
    EXCEPTION = "exception"


class TransportExceptionType(str, Enum):
    DELAY = "delay"
    DAMAGE = "damage"
    LOST = "lost"
    CUSTOMS_ISSUE = "customs_issue"
    WEATHER = "weather"
    OTHER = "other"


class RestorationStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    REVIEW = "review"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class UserRole(str, Enum):
    ADMIN = "admin"
    CURATOR = "curator"
    WAREHOUSE_KEEPER = "warehouse_keeper"
    RESTORER = "restorer"
    EXHIBITION_STAFF = "exhibition_staff"
    SECURITY = "security"
    VIEWER = "viewer"

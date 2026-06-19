from typing import List, Optional, Tuple
from datetime import datetime, timedelta
import random
from sqlalchemy.orm import Session
from fastapi import HTTPException

from app.models import Warehouse, WarehouseLocation, Sensor, SensorReading
from app.schemas.common import (
    WarehouseCreate,
    WarehouseUpdate,
    WarehouseLocationCreate,
    WarehouseLocationUpdate,
    SensorCreate,
    SensorReadingCreate,
    Pagination,
)


class WarehouseService:
    @staticmethod
    def create_warehouse(
        db: Session, obj_in: WarehouseCreate, user_id: int
    ) -> Warehouse:
        existing = (
            db.query(Warehouse).filter(Warehouse.code == obj_in.code).first()
        )
        if existing:
            raise HTTPException(
                status_code=400, detail=f"库房编码 {obj_in.code} 已存在"
            )

        db_obj = Warehouse(**obj_in.model_dump())
        db.add(db_obj)
        db.commit()
        db.refresh(db_obj)
        return db_obj

    @staticmethod
    def get_warehouse(db: Session, id: int) -> Optional[Warehouse]:
        return db.query(Warehouse).filter(Warehouse.id == id).first()

    @staticmethod
    def list_warehouses(
        db: Session, pagination: Pagination, is_active: Optional[bool] = None
    ) -> Tuple[List[Warehouse], int]:
        query = db.query(Warehouse)
        if is_active is not None:
            query = query.filter(Warehouse.is_active == is_active)

        total = query.count()
        items = (
            query.order_by(Warehouse.id.desc())
            .offset((pagination.page - 1) * pagination.page_size)
            .limit(pagination.page_size)
            .all()
        )
        return items, total

    @staticmethod
    def update_warehouse(
        db: Session, db_obj: Warehouse, obj_in: WarehouseUpdate, user_id: int
    ) -> Warehouse:
        update_data = obj_in.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(db_obj, field, value)
        db.commit()
        db.refresh(db_obj)
        return db_obj

    @staticmethod
    def create_location(
        db: Session, obj_in: WarehouseLocationCreate, user_id: int
    ) -> WarehouseLocation:
        existing = (
            db.query(WarehouseLocation)
            .filter(WarehouseLocation.code == obj_in.code)
            .first()
        )
        if existing:
            raise HTTPException(
                status_code=400, detail=f"库位编码 {obj_in.code} 已存在"
            )

        warehouse = WarehouseService.get_warehouse(db, obj_in.warehouse_id)
        if not warehouse:
            raise HTTPException(status_code=404, detail="库房不存在")

        db_obj = WarehouseLocation(**obj_in.model_dump())
        db.add(db_obj)
        db.commit()
        db.refresh(db_obj)
        return db_obj

    @staticmethod
    def get_location(db: Session, id: int) -> Optional[WarehouseLocation]:
        return db.query(WarehouseLocation).filter(WarehouseLocation.id == id).first()

    @staticmethod
    def list_locations(
        db: Session,
        pagination: Pagination,
        warehouse_id: Optional[int] = None,
        zone: Optional[str] = None,
        is_active: Optional[bool] = None,
    ) -> Tuple[List[WarehouseLocation], int]:
        query = db.query(WarehouseLocation)
        if warehouse_id:
            query = query.filter(WarehouseLocation.warehouse_id == warehouse_id)
        if zone:
            query = query.filter(WarehouseLocation.zone == zone)
        if is_active is not None:
            query = query.filter(WarehouseLocation.is_active == is_active)

        total = query.count()
        items = (
            query.order_by(WarehouseLocation.id.desc())
            .offset((pagination.page - 1) * pagination.page_size)
            .limit(pagination.page_size)
            .all()
        )
        return items, total

    @staticmethod
    def update_location(
        db: Session, db_obj: WarehouseLocation, obj_in: WarehouseLocationUpdate, user_id: int
    ) -> WarehouseLocation:
        update_data = obj_in.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(db_obj, field, value)
        db.commit()
        db.refresh(db_obj)
        return db_obj

    @staticmethod
    def create_sensor(
        db: Session, obj_in: SensorCreate, user_id: int
    ) -> Sensor:
        existing = db.query(Sensor).filter(Sensor.code == obj_in.code).first()
        if existing:
            raise HTTPException(
                status_code=400, detail=f"传感器编码 {obj_in.code} 已存在"
            )

        warehouse = WarehouseService.get_warehouse(db, obj_in.warehouse_id)
        if not warehouse:
            raise HTTPException(status_code=404, detail="库房不存在")

        db_obj = Sensor(**obj_in.model_dump())
        db.add(db_obj)
        db.commit()
        db.refresh(db_obj)
        return db_obj

    @staticmethod
    def get_sensor(db: Session, id: int) -> Optional[Sensor]:
        return db.query(Sensor).filter(Sensor.id == id).first()

    @staticmethod
    def list_sensors(
        db: Session,
        pagination: Pagination,
        warehouse_id: Optional[int] = None,
        sensor_type: Optional[str] = None,
        status: Optional[str] = None,
    ) -> Tuple[List[Sensor], int]:
        query = db.query(Sensor)
        if warehouse_id:
            query = query.filter(Sensor.warehouse_id == warehouse_id)
        if sensor_type:
            query = query.filter(Sensor.sensor_type == sensor_type)
        if status:
            query = query.filter(Sensor.status == status)

        total = query.count()
        items = (
            query.order_by(Sensor.id.desc())
            .offset((pagination.page - 1) * pagination.page_size)
            .limit(pagination.page_size)
            .all()
        )
        return items, total

    @staticmethod
    def simulate_sensor_reading(
        db: Session, sensor_id: int
    ) -> SensorReading:
        sensor = WarehouseService.get_sensor(db, sensor_id)
        if not sensor:
            raise HTTPException(status_code=404, detail="传感器不存在")

        warehouse = sensor.warehouse
        temp_variation = random.uniform(-1.5, 1.5)
        humidity_variation = random.uniform(-5, 5)

        base_temp = (warehouse.temperature_min + warehouse.temperature_max) / 2
        base_humidity = (warehouse.humidity_min + warehouse.humidity_max) / 2

        temperature = round(base_temp + temp_variation, 1)
        humidity = round(base_humidity + humidity_variation, 1)

        is_alert = False
        alert_type = None
        if temperature < warehouse.temperature_min or temperature > warehouse.temperature_max:
            is_alert = True
            alert_type = "temperature"
        if humidity < warehouse.humidity_min or humidity > warehouse.humidity_max:
            is_alert = True
            alert_type = "humidity" if not alert_type else "both"

        reading = SensorReading(
            sensor_id=sensor_id,
            temperature=temperature,
            humidity=humidity,
            is_alert=is_alert,
            alert_type=alert_type,
        )
        db.add(reading)

        sensor.last_reading_time = datetime.utcnow()
        sensor.last_temperature = temperature
        sensor.last_humidity = humidity

        db.commit()
        db.refresh(reading)
        return reading

    @staticmethod
    def simulate_all_sensors(db: Session) -> List[SensorReading]:
        sensors = db.query(Sensor).filter(Sensor.status == "active").all()
        readings = []
        for sensor in sensors:
            reading = WarehouseService.simulate_sensor_reading(db, sensor.id)
            readings.append(reading)
        return readings

    @staticmethod
    def get_sensor_readings(
        db: Session,
        sensor_id: int,
        pagination: Pagination,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        alerts_only: bool = False,
    ) -> Tuple[List[SensorReading], int]:
        query = db.query(SensorReading).filter(SensorReading.sensor_id == sensor_id)

        if start_time:
            query = query.filter(SensorReading.reading_time >= start_time)
        if end_time:
            query = query.filter(SensorReading.reading_time <= end_time)
        if alerts_only:
            query = query.filter(SensorReading.is_alert == True)

        total = query.count()
        items = (
            query.order_by(SensorReading.id.desc())
            .offset((pagination.page - 1) * pagination.page_size)
            .limit(pagination.page_size)
            .all()
        )
        return items, total

    @staticmethod
    def get_current_environmental_data(
        db: Session, warehouse_id: int
    ) -> dict:
        warehouse = WarehouseService.get_warehouse(db, warehouse_id)
        if not warehouse:
            raise HTTPException(status_code=404, detail="库房不存在")

        sensors = (
            db.query(Sensor)
            .filter(Sensor.warehouse_id == warehouse_id, Sensor.status == "active")
            .all()
        )

        readings = []
        alerts = []
        for sensor in sensors:
            if sensor.last_reading_time:
                readings.append(
                    {
                        "sensor_code": sensor.code,
                        "sensor_type": sensor.sensor_type,
                        "location": sensor.location,
                        "temperature": sensor.last_temperature,
                        "humidity": sensor.last_humidity,
                        "last_reading": sensor.last_reading_time,
                    }
                )
                if sensor.last_temperature and (
                    sensor.last_temperature < warehouse.temperature_min
                    or sensor.last_temperature > warehouse.temperature_max
                ):
                    alerts.append(
                        {
                            "type": "temperature",
                            "sensor": sensor.code,
                            "value": sensor.last_temperature,
                            "message": f"温度超出范围: {sensor.last_temperature}°C (范围: {warehouse.temperature_min}-{warehouse.temperature_max}°C)",
                        }
                    )
                if sensor.last_humidity and (
                    sensor.last_humidity < warehouse.humidity_min
                    or sensor.last_humidity > warehouse.humidity_max
                ):
                    alerts.append(
                        {
                            "type": "humidity",
                            "sensor": sensor.code,
                            "value": sensor.last_humidity,
                            "message": f"湿度超出范围: {sensor.last_humidity}% (范围: {warehouse.humidity_min}-{warehouse.humidity_max}%)",
                        }
                    )

        return {
            "warehouse": warehouse.name,
            "warehouse_code": warehouse.code,
            "temperature_range": {
                "min": warehouse.temperature_min,
                "max": warehouse.temperature_max,
            },
            "humidity_range": {
                "min": warehouse.humidity_min,
                "max": warehouse.humidity_max,
            },
            "sensor_count": len(sensors),
            "readings": readings,
            "alerts": alerts,
            "alert_count": len(alerts),
        }

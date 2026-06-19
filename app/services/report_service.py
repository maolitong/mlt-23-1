from typing import List, Dict, Any
from datetime import datetime, date
from io import BytesIO
import pandas as pd
from sqlalchemy.orm import Session
from fastapi import HTTPException
from fastapi.responses import StreamingResponse

from app.models import (
    Collection,
    LoanContract,
    Exhibition,
    TransportRecord,
    RestorationOrder,
    AuditLog,
    Warehouse,
    WarehouseLocation,
    Sensor,
    SensorReading,
)
from app.enums import (
    CollectionStatus,
    ValueLevel,
    MaterialType,
    LoanStatus,
    ExhibitionStatus,
    TransportStatus,
    RestorationStatus,
)
from app.audit import verify_audit_chain


class ReportService:
    @staticmethod
    def _to_excel(df: pd.DataFrame, sheet_name: str = "Sheet1") -> BytesIO:
        output = BytesIO()
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name=sheet_name)
        output.seek(0)
        return output

    @staticmethod
    def generate_collection_report(
        db: Session,
        status: CollectionStatus = None,
        value_level: ValueLevel = None,
        material: MaterialType = None,
        start_date: date = None,
        end_date: date = None,
    ) -> StreamingResponse:
        query = db.query(Collection)

        if status:
            query = query.filter(Collection.status == status)
        if value_level:
            query = query.filter(Collection.value_level == value_level)
        if material:
            query = query.filter(Collection.material == material)
        if start_date:
            query = query.filter(Collection.created_at >= start_date)
        if end_date:
            query = query.filter(Collection.created_at <= end_date)

        collections = query.all()

        data = []
        for col in collections:
            dimensions = col.dimensions or {}
            data.append(
                {
                    "登记号": col.accession_number,
                    "名称": col.name,
                    "年代": col.era,
                    "朝代": col.dynasty or "",
                    "材质": col.material.value,
                    "材质说明": col.material_detail or "",
                    "尺寸(长x宽x高 cm)": f"{dimensions.get('length_cm', '')} x {dimensions.get('width_cm', '')} x {dimensions.get('height_cm', '')}",
                    "重量(克)": col.weight_grams or "",
                    "价值等级": col.value_level.value,
                    "估值(元)": col.estimated_value or "",
                    "状态": col.status.value,
                    "库位": col.location.code if col.location else "",
                    "是否隔离": "是" if col.is_quarantined else "否",
                    "来源": col.provenance or "",
                    "入藏日期": str(col.acquisition_date) if col.acquisition_date else "",
                    "创建时间": str(col.created_at),
                }
            )

        df = pd.DataFrame(data)
        output = ReportService._to_excel(df, "藏品档案")

        filename = f"藏品档案报表_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        return StreamingResponse(
            output,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )

    @staticmethod
    def generate_loan_report(
        db: Session,
        status: LoanStatus = None,
        start_date: date = None,
        end_date: date = None,
    ) -> StreamingResponse:
        query = db.query(LoanContract)

        if status:
            query = query.filter(LoanContract.status == status)
        if start_date:
            query = query.filter(LoanContract.start_date >= start_date)
        if end_date:
            query = query.filter(LoanContract.end_date <= end_date)

        contracts = query.all()

        data = []
        for contract in contracts:
            data.append(
                {
                    "合同编号": contract.contract_number,
                    "标题": contract.title,
                    "借展方": contract.borrower_name,
                    "借展方联系人": contract.borrower_contact or "",
                    "开始日期": str(contract.start_date),
                    "结束日期": str(contract.end_date),
                    "状态": contract.status.value,
                    "保险机构": contract.insurance_company or "",
                    "保单号": contract.insurance_policy_number or "",
                    "保额(元)": contract.insurance_amount or "",
                    "运输公司": contract.transport_company or "",
                    "运输方式": contract.transport_method or "",
                    "藏品数量": len(contract.items),
                    "创建时间": str(contract.created_at),
                }
            )

        df = pd.DataFrame(data)
        output = ReportService._to_excel(df, "借展合同")

        filename = f"借展合同报表_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        return StreamingResponse(
            output,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )

    @staticmethod
    def generate_exhibition_report(
        db: Session,
        status: ExhibitionStatus = None,
        start_date: date = None,
        end_date: date = None,
    ) -> StreamingResponse:
        query = db.query(Exhibition)

        if status:
            query = query.filter(Exhibition.status == status)
        if start_date:
            query = query.filter(Exhibition.start_date >= start_date)
        if end_date:
            query = query.filter(Exhibition.end_date <= end_date)

        exhibitions = query.all()

        data = []
        for exp in exhibitions:
            lighting = exp.lighting_requirements or {}
            security = exp.security_requirements or {}
            data.append(
                {
                    "展览编码": exp.code,
                    "名称": exp.name,
                    "描述": exp.description or "",
                    "地点": exp.venue or "",
                    "位置": exp.location or "",
                    "开始日期": str(exp.start_date),
                    "结束日期": str(exp.end_date),
                    "状态": exp.status.value,
                    "策展人": exp.curator.full_name if exp.curator else "",
                    "每日参观配额": exp.daily_quota,
                    "参展藏品数": len(exp.items),
                    "灯光要求": str(lighting),
                    "安防要求": str(security),
                    "创建时间": str(exp.created_at),
                }
            )

        df = pd.DataFrame(data)
        output = ReportService._to_excel(df, "展览计划")

        filename = f"展览计划报表_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        return StreamingResponse(
            output,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )

    @staticmethod
    def generate_transport_report(
        db: Session,
        status: TransportStatus = None,
        start_date: date = None,
        end_date: date = None,
    ) -> StreamingResponse:
        query = db.query(TransportRecord)

        if status:
            query = query.filter(TransportRecord.status == status)
        if start_date:
            query = query.filter(TransportRecord.created_at >= start_date)
        if end_date:
            query = query.filter(TransportRecord.created_at <= end_date)

        transports = query.all()

        data = []
        for trans in transports:
            exceptions = trans.exceptions
            data.append(
                {
                    "运单号": trans.tracking_number,
                    "运输类型": trans.transport_type,
                    "起始地": trans.origin,
                    "目的地": trans.destination,
                    "计划出发": str(trans.planned_departure) if trans.planned_departure else "",
                    "计划到达": str(trans.planned_arrival) if trans.planned_arrival else "",
                    "实际出发": str(trans.actual_departure) if trans.actual_departure else "",
                    "实际到达": str(trans.actual_arrival) if trans.actual_arrival else "",
                    "状态": trans.status.value,
                    "承运商": trans.carrier or "",
                    "司机": trans.driver_name or "",
                    "车牌号": trans.vehicle_number or "",
                    "运输节点数": len(trans.nodes),
                    "异常数": len(exceptions),
                    "未解决异常数": sum(1 for e in exceptions if not e.is_resolved),
                    "关联合同": trans.contract.contract_number if trans.contract else "",
                    "创建时间": str(trans.created_at),
                }
            )

        df = pd.DataFrame(data)
        output = ReportService._to_excel(df, "运输追踪")

        filename = f"运输追踪报表_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        return StreamingResponse(
            output,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )

    @staticmethod
    def generate_restoration_report(
        db: Session,
        status: RestorationStatus = None,
        start_date: date = None,
        end_date: date = None,
    ) -> StreamingResponse:
        query = db.query(RestorationOrder)

        if status:
            query = query.filter(RestorationOrder.status == status)
        if start_date:
            query = query.filter(RestorationOrder.created_at >= start_date)
        if end_date:
            query = query.filter(RestorationOrder.created_at <= end_date)

        orders = query.all()

        data = []
        for order in orders:
            data.append(
                {
                    "工单编号": order.order_number,
                    "标题": order.title,
                    "藏品名称": order.collection.name,
                    "藏品登记号": order.collection.accession_number,
                    "修复原因": order.reason,
                    "状态": order.status.value,
                    "优先级": order.priority,
                    "申请人": order.requester.full_name if order.requester else "",
                    "修复师": order.restorer.full_name if order.restorer else "",
                    "计划开始": str(order.start_date) if order.start_date else "",
                    "计划完成": str(order.end_date) if order.end_date else "",
                    "实际开始": str(order.actual_start_date) if order.actual_start_date else "",
                    "实际完成": str(order.actual_end_date) if order.actual_end_date else "",
                    "预估费用(元)": order.cost_estimate or "",
                    "实际费用(元)": order.actual_cost or "",
                    "是否需要隔离": "是" if order.is_quarantine_required else "否",
                    "隔离天数": order.quarantine_days or 0,
                    "修复日志数": len(order.logs),
                    "创建时间": str(order.created_at),
                }
            )

        df = pd.DataFrame(data)
        output = ReportService._to_excel(df, "修复管理")

        filename = f"修复管理报表_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        return StreamingResponse(
            output,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )

    @staticmethod
    def generate_warehouse_environment_report(
        db: Session, warehouse_id: int = None, start_date: date = None, end_date: date = None
    ) -> StreamingResponse:
        from app.models import Sensor
        query = db.query(SensorReading).join(Sensor).join(Warehouse)

        if warehouse_id:
            query = query.filter(Warehouse.id == warehouse_id)
        if start_date:
            query = query.filter(SensorReading.reading_time >= start_date)
        if end_date:
            query = query.filter(SensorReading.reading_time <= end_date)

        readings = query.order_by(SensorReading.reading_time.desc()).all()

        data = []
        for reading in readings:
            data.append(
                {
                    "库房": reading.sensor.warehouse.name,
                    "库房编码": reading.sensor.warehouse.code,
                    "传感器编码": reading.sensor.code,
                    "传感器类型": reading.sensor.sensor_type,
                    "传感器位置": reading.sensor.location or "",
                    "温度(°C)": reading.temperature or "",
                    "湿度(%)": reading.humidity or "",
                    "读数时间": str(reading.reading_time),
                    "是否告警": "是" if reading.is_alert else "否",
                    "告警类型": reading.alert_type or "",
                    "温度范围": f"{reading.sensor.warehouse.temperature_min}-{reading.sensor.warehouse.temperature_max}°C",
                    "湿度范围": f"{reading.sensor.warehouse.humidity_min}-{reading.sensor.warehouse.humidity_max}%",
                }
            )

        df = pd.DataFrame(data)
        output = ReportService._to_excel(df, "库房环境")

        filename = f"库房环境报表_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        return StreamingResponse(
            output,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )

    @staticmethod
    def generate_audit_report(
        db: Session,
        table_name: str = None,
        action: str = None,
        start_date: date = None,
        end_date: date = None,
    ) -> StreamingResponse:
        query = db.query(AuditLog)

        if table_name:
            query = query.filter(AuditLog.table_name == table_name)
        if action:
            query = query.filter(AuditLog.action == action)
        if start_date:
            query = query.filter(AuditLog.created_at >= start_date)
        if end_date:
            query = query.filter(AuditLog.created_at <= end_date)

        logs = query.order_by(AuditLog.id.desc()).all()

        data = []
        for log in logs:
            data.append(
                {
                    "日志ID": log.id,
                    "操作人": log.user.full_name if log.user else "",
                    "操作": log.action,
                    "表名": log.table_name,
                    "记录ID": log.record_id,
                    "旧值": str(log.old_values) if log.old_values else "",
                    "新值": str(log.new_values) if log.new_values else "",
                    "IP地址": log.ip_address or "",
                    "哈希签名": log.signature[:50] + "..." if len(log.signature) > 50 else log.signature,
                    "区块哈希": log.block_hash[:50] + "..." if len(log.block_hash) > 50 else log.block_hash,
                    "操作时间": str(log.created_at),
                }
            )

        df = pd.DataFrame(data)
        output = ReportService._to_excel(df, "审计日志")

        filename = f"审计日志报表_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        return StreamingResponse(
            output,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )

    @staticmethod
    def get_dashboard_statistics(db: Session) -> Dict[str, Any]:
        total_collections = db.query(Collection).count()
        total_in_stock = (
            db.query(Collection).filter(Collection.status == CollectionStatus.IN_STOCK).count()
        )
        total_on_exhibition = (
            db.query(Collection)
            .filter(Collection.status == CollectionStatus.ON_EXHIBITION)
            .count()
        )
        total_on_loan = (
            db.query(Collection).filter(Collection.status == CollectionStatus.ON_LOAN).count()
        )
        total_in_restoration = (
            db.query(Collection)
            .filter(Collection.status == CollectionStatus.IN_RESTORATION)
            .count()
        )
        total_quarantined = (
            db.query(Collection).filter(Collection.is_quarantined == True).count()
        )

        active_exhibitions = (
            db.query(Exhibition)
            .filter(Exhibition.status == ExhibitionStatus.ONGOING)
            .count()
        )
        active_loans = (
            db.query(LoanContract)
            .filter(LoanContract.status == LoanStatus.BORROWED)
            .count()
        )
        active_restorations = (
            db.query(RestorationOrder)
            .filter(RestorationOrder.status == RestorationStatus.IN_PROGRESS)
            .count()
        )
        active_transports = (
            db.query(TransportRecord)
            .filter(
                TransportRecord.status.in_(
                    [TransportStatus.IN_TRANSIT, TransportStatus.EXCEPTION]
                )
            )
            .count()
        )

        transport_exceptions = (
            db.query(TransportRecord)
            .filter(TransportRecord.status == TransportStatus.EXCEPTION)
            .count()
        )

        audit_verification = verify_audit_chain(db)

        warehouses = db.query(Warehouse).all()
        warehouse_stats = []
        for wh in warehouses:
            active_sensors = sum(1 for s in wh.sensors if s.status == "active")
            alerts = (
                db.query(SensorReading)
                .join(Sensor)
                .filter(
                    Sensor.warehouse_id == wh.id,
                    SensorReading.is_alert == True,
                )
                .count()
            )
            warehouse_stats.append(
                {
                    "id": wh.id,
                    "name": wh.name,
                    "code": wh.code,
                    "location_count": len(wh.locations),
                    "sensor_count": len(wh.sensors),
                    "active_sensor_count": active_sensors,
                    "alert_count": alerts,
                }
            )

        value_distribution = []
        for level in ValueLevel:
            count = (
                db.query(Collection).filter(Collection.value_level == level).count()
            )
            value_distribution.append({"level": level.value, "count": count})

        material_distribution = []
        for mat in MaterialType:
            count = (
                db.query(Collection).filter(Collection.material == mat).count()
            )
            material_distribution.append({"material": mat.value, "count": count})

        return {
            "collections": {
                "total": total_collections,
                "in_stock": total_in_stock,
                "on_exhibition": total_on_exhibition,
                "on_loan": total_on_loan,
                "in_restoration": total_in_restoration,
                "quarantined": total_quarantined,
            },
            "activities": {
                "active_exhibitions": active_exhibitions,
                "active_loans": active_loans,
                "active_restorations": active_restorations,
                "active_transports": active_transports,
                "transport_exceptions": transport_exceptions,
            },
            "audit": {
                "chain_valid": audit_verification["valid"],
                "total_records": audit_verification["total_records"],
                "errors": audit_verification["errors"],
            },
            "warehouses": warehouse_stats,
            "value_distribution": value_distribution,
            "material_distribution": material_distribution,
        }

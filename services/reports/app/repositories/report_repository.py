"""Репозиторий для работы c отчетами"""

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.report import Report, ReportStatus, ReportType
from shared.utils.exceptions import NotFoundError


class ReportRepository:
    """Репозиторий для CRUD операций c отчетами"""

    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        company_id: UUID,
        report_type: ReportType,
        name: str,
        period_from: datetime,
        period_to: datetime,
        status: ReportStatus = ReportStatus.PENDING,
    ) -> Report:
        """Создать новый отчет"""
        report = Report(
            company_id=company_id,
            report_type=report_type,
            name=name,
            period_from=period_from,
            period_to=period_to,
            status=status,
        )
        self.db.add(report)
        self.db.commit()
        self.db.refresh(report)
        return report

    def get_by_id(self, report_id: UUID) -> Optional[Report]:
        """Получить отчет по ID"""
        return self.db.query(Report).filter(Report.id == report_id).first()

    def get_list(
        self,
        company_id: UUID,
        skip: int = 0,
        limit: int = 100,
        report_type: Optional[ReportType] = None,
        status: Optional[ReportStatus] = None,
    ) -> tuple[list[Report], int]:
        """Получить список отчетов c фильтрацией"""
        query = self.db.query(Report).filter(Report.company_id == company_id)

        if report_type:
            query = query.filter(Report.report_type == report_type)
        if status:
            query = query.filter(Report.status == status)

        total = query.count()
        reports = (
            query.order_by(Report.created_at.desc()).offset(skip).limit(limit).all()
        )

        return reports, total

    def update_status(
        self,
        report_id: UUID,
        status: ReportStatus,
        error_message: Optional[str] = None,
    ) -> Report:
        """Обновить статус отчета"""
        report = self.get_by_id(report_id)
        if not report:
            raise NotFoundError("Report", str(report_id))

        report.status = status
        if error_message:
            report.error_message = error_message

        self.db.commit()
        self.db.refresh(report)
        return report

    def save_result(
        self,
        report_id: UUID,
        result_data: dict[str, Any],
    ) -> Report:
        """Сохранить результат отчета"""
        report = self.get_by_id(report_id)
        if not report:
            raise NotFoundError("Report", str(report_id))

        report.result_data = result_data
        report.status = ReportStatus.COMPLETED

        self.db.commit()
        self.db.refresh(report)
        return report

    def delete(self, report_id: UUID) -> bool:
        """Удалить отчет"""
        report = self.get_by_id(report_id)
        if not report:
            raise NotFoundError("Report", str(report_id))

        self.db.delete(report)
        self.db.commit()
        return True

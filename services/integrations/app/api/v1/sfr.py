"""API для СФР (заглушка)"""

from app.adapters.sfr import sfr_adapter
from fastapi import APIRouter

router = APIRouter(prefix="/sfr", tags=["СФР"])


@router.post("/submit-report")
async def submit_report(report_type: str):
    """Отправить отчёт (заглушка)"""
    return await sfr_adapter.submit_report(report_type, {})


@router.get("/status/{submission_id}")
async def check_status(submission_id: str):
    """Проверить статус (заглушка)"""
    return await sfr_adapter.check_status(submission_id)

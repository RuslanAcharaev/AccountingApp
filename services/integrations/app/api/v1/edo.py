"""API для ЭДО (заглушка)"""

from app.adapters.edo import edo_adapter
from fastapi import APIRouter

router = APIRouter(prefix="/edo", tags=["ЭДО"])


@router.post("/send-document")
async def send_document(document_id: str, recipient_inn: str):
    """Отправить документ (заглушка)"""
    return await edo_adapter.send_document(document_id, recipient_inn)


@router.get("/status/{edo_id}")
async def check_status(edo_id: str):
    """Проверить статус (заглушка)"""
    return await edo_adapter.check_status(edo_id)

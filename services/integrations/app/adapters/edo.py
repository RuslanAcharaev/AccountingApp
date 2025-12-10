"""Mock-адаптер для ЭДО (заглушка)"""

from shared.utils.logger import get_logger

logger = get_logger(__name__)


class EDOAdapter:
    """
    Заглушка для ЭДО (Диадок, СБИС и т.д.)

    TODO: Реализовать в будущем:
    - Отправка документов контрагентам
    - Получение документов
    - Электронная подпись
    """

    async def send_document(self, document_id: str, recipient_inn: str) -> dict:
        """Отправить документ (заглушка)"""
        logger.info(f"[STUB] Sending document {document_id} to {recipient_inn}")
        return {
            "status": "not_implemented",
            "message": "ЭДО интеграция не реализована",
        }

    async def check_status(self, edo_id: str) -> dict:
        """Проверить статус (заглушка)"""
        return {
            "status": "not_implemented",
            "message": "ЭДО интеграция не реализована",
        }


edo_adapter = EDOAdapter()

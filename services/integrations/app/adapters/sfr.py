"""Mock-адаптер для СФР (заглушка)"""

from shared.utils.logger import get_logger

logger = get_logger(__name__)


class SFRAdapter:
    """
    Заглушка для СФР (бывший ПФР).

    TODO: Реализовать в будущем:
    - Отправка C3B-ТД (приём/увольнение)
    - Отправка C3B-M (ежемесячный)
    - Отчётность по взносам
    """

    async def submit_report(self, report_type: str, data: dict) -> dict:
        """Отправить отчёт (заглушка)"""
        logger.info(f"[STUB] Submitting {report_type} report to SFR")
        return {
            "status": "not_implemented",
            "message": "СФР интеграция не реализована",
        }

    async def check_status(self, submission_id: str) -> dict:
        """Проверить статус (заглушка)"""
        return {
            "status": "not_implemented",
            "message": "СФР интеграция не реализована",
        }


sfr_adapter = SFRAdapter()

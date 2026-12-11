import logging

from apscheduler.schedulers.background import BackgroundScheduler

from app.core.database import SessionLocal
from app.services.deal_engine.deal_engine import expire_stale_deals

logger = logging.getLogger(__name__)
_scheduler: BackgroundScheduler | None = None


def _run_deal_expiration_job():
    try:
        with SessionLocal() as db:
            expired_count = expire_stale_deals(db)
            if expired_count:
                logger.info("Expired stale observations for %d product(s).", expired_count)
    except Exception as exc:
        logger.warning("Scheduled deal expiration job failed: %s", exc)


def start_scheduler():
    global _scheduler
    if _scheduler is not None:
        return
    _scheduler = BackgroundScheduler()
    _scheduler.add_job(_run_deal_expiration_job, "interval", minutes=15, id="expire_stale_deals")
    _scheduler.start()


def stop_scheduler():
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None

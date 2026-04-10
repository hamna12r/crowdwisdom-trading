"""pipeline/scheduler.py — APScheduler background refresh."""
from __future__ import annotations
import atexit
from typing import Optional
from apscheduler.schedulers.background import BackgroundScheduler
from pipeline.ingestion import IngestionPipeline
from utils.config import get_settings
from utils.logger import get_logger
log = get_logger(__name__)
_scheduler: Optional[BackgroundScheduler] = None
_pipeline: Optional[IngestionPipeline] = None

def _job():
    global _pipeline
    if not _pipeline: _pipeline=IngestionPipeline()
    try: _pipeline.run(run_feedback_loop=True)
    except Exception as e: log.exception("Scheduler job failed: %s",e)

def start_scheduler():
    global _scheduler
    hours=get_settings().refresh_interval_hours
    _scheduler=BackgroundScheduler(timezone="Asia/Kolkata")
    _scheduler.add_job(_job,"interval",hours=hours,id="refresh",replace_existing=True)
    _scheduler.start()
    log.info("Scheduler started — every %dh",hours)
    atexit.register(lambda:_scheduler.shutdown(wait=False))
    return _scheduler

def stop_scheduler():
    global _scheduler
    if _scheduler and _scheduler.running: _scheduler.shutdown(wait=False)

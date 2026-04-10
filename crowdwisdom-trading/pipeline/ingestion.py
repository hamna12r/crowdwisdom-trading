"""pipeline/ingestion.py — full data refresh pipeline."""
from __future__ import annotations
import time
from datetime import datetime
from typing import Optional
from agents.deals_agent import DealsAgent
from agents.feedback_agent import FeedbackAgent
from agents.youtube_agent import YouTubeAgent
from data.vector_store import VectorStore
from utils.config import get_settings
from utils.logger import get_logger, log_agent_step
log = get_logger(__name__)

class IngestionPipeline:
    NAME = "IngestionPipeline"
    def __init__(self):
        self._cfg=get_settings(); self._store=VectorStore()
        self._deals=DealsAgent(); self._yt=YouTubeAgent(store=self._store)
        self._fb=FeedbackAgent(); self.last_run: Optional[datetime]=None

    def run(self, run_feedback_loop=False, skip_youtube=False, skip_deals=False) -> dict:
        t0=time.time(); status={"started_at":datetime.utcnow().isoformat(),"errors":[]}
        if not skip_deals:
            try:
                r=self._deals.run(); status["deals"]={"count":len(r.deals),"error":r.error}
            except Exception as e: status["errors"].append(f"deals:{e}")
        if not skip_youtube:
            try:
                r=self._yt.run(); status["youtube"]={"videos":len(r.videos),"segments":r.total_segments}
            except Exception as e: status["errors"].append(f"youtube:{e}")
        if run_feedback_loop:
            try:
                g=self._fb.run(); status["feedback"]={"updated":g is not None}
            except Exception as e: status["errors"].append(f"feedback:{e}")
        status["elapsed_sec"]=round(time.time()-t0,1)
        status["finished_at"]=datetime.utcnow().isoformat()
        self.last_run=datetime.utcnow()
        return status

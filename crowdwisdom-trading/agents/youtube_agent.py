"""agents/youtube_agent.py — scrape, chunk, sentiment, ingest."""
from __future__ import annotations
from typing import List, Optional
from data.models import TranscriptSegment, YouTubeScrapeResult
from data.vector_store import VectorStore
from tools.apify_tools import scrape_youtube_videos
from tools.sentiment_tools import analyse_segments
from utils.config import INDIAN_TRADING_CHANNELS, get_settings
from utils.logger import get_logger, log_agent_step
log = get_logger(__name__)

class YouTubeAgent:
    NAME = "YouTubeAgent"
    def __init__(self, store=None):
        self._cfg = get_settings()
        self._store = store or VectorStore()

    def run(self, channels=None, max_videos=None, hours=24, skip_sentiment=False) -> YouTubeScrapeResult:
        cfg=self._cfg
        log_agent_step(log, self.NAME, "START", f"max={max_videos or cfg.max_yt_videos}")
        result=scrape_youtube_videos(channels=channels or INDIAN_TRADING_CHANNELS, max_videos=max_videos, published_after_hours=hours)
        log_agent_step(log, self.NAME, "SCRAPED", f"{len(result.videos)} videos")
        all_segs: List[TranscriptSegment]=[]
        for v in result.videos: all_segs.extend(v.transcript_segments)
        if not skip_sentiment and all_segs:
            log_agent_step(log, self.NAME, "SENTIMENT", f"{len(all_segs)} segs")
            all_segs=analyse_segments(all_segs)
            sm={s.chunk_id:s for s in all_segs}
            for v in result.videos:
                v.transcript_segments=[sm.get(s.chunk_id,s) for s in v.transcript_segments]
        upserted=self._store.upsert_segments(all_segs)
        log_agent_step(log, self.NAME, "DONE", f"upserted={upserted}")
        return result

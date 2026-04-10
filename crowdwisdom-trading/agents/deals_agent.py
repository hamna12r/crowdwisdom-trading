"""agents/deals_agent.py — fetches NSE deals, optionally via Hermes."""
from __future__ import annotations
from data.models import DealsResult
from tools.nse_tools import deals_to_summary_text, fetch_bulk_block_deals
from utils.config import get_settings
from utils.logger import get_logger, log_agent_step
log = get_logger(__name__)

class DealsAgent:
    NAME = "DealsAgent"
    def __init__(self): self._cfg = get_settings()

    def run(self, hours: int = 24) -> DealsResult:
        log_agent_step(log, self.NAME, "START", f"lookback={hours}h")
        try:
            result = fetch_bulk_block_deals(hours=hours)
            log_agent_step(log, self.NAME, "DONE", f"{len(result.deals)} deals")
            return result
        except Exception as e:
            log.exception("DealsAgent failed: %s", e)
            return DealsResult(error=str(e))

    def get_summary_text(self, hours: int = 24) -> str:
        return deals_to_summary_text(self.run(hours=hours))

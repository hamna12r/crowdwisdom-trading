"""tools/nse_tools.py — NSE bulk/block deal fetcher."""
from __future__ import annotations
import json
from datetime import date, datetime, timedelta
from typing import List, Optional
import httpx
from data.models import Deal, DealType, DealsResult
from utils.config import get_settings
from utils.logger import get_logger
log = get_logger(__name__)

_NSE_BULK = "https://www.nseindia.com/api/bulk-deal-archives?from={f}&to={t}&category=bulk_deals"
_NSE_BLOCK = "https://www.nseindia.com/api/block-deal-archives?from={f}&to={t}&category=block_deals"
_HDR = {"User-Agent":"Mozilla/5.0","Accept":"application/json","Referer":"https://www.nseindia.com/"}

def _fmt(d: date) -> str: return d.strftime("%d-%m-%Y")

def _session():
    c = httpx.Client(headers=_HDR, follow_redirects=True, timeout=20)
    try: c.get("https://www.nseindia.com")
    except: pass
    return c

def _parse(payload: dict, dt: DealType) -> List[Deal]:
    deals = []
    for row in (payload.get("data") or []):
        try:
            deals.append(Deal(
                deal_type=dt,
                symbol=str(row.get("symbol","")).strip().upper(),
                company_name=str(row.get("name","")).strip(),
                client_name=str(row.get("clientName","")).strip(),
                buy_sell=str(row.get("buySell","BUY")).upper(),
                quantity=int(str(row.get("quantity",0)).replace(",","") or 0),
                price=float(str(row.get("price",0)).replace(",","") or 0),
                trade_date=str(row.get("date", date.today().isoformat())),
            ))
        except: pass
    return deals

def _jugaad(fd, td):
    log.warning("jugaad-data skipped — using NSE API directly")
    return None

def fetch_bulk_block_deals(hours: int = 24) -> DealsResult:
    td = date.today(); fd = td - timedelta(days=max(1,hours//24))
    log.info("Fetching NSE deals %s→%s", _fmt(fd), _fmt(td))
    deals = _jugaad(fd, td)
    if deals is None:
        deals = []
        client = _session()
        for dt, tmpl in ((DealType.BULK, _NSE_BULK), (DealType.BLOCK, _NSE_BLOCK)):
            try:
                r = client.get(tmpl.format(f=_fmt(fd), t=_fmt(td)))
                r.raise_for_status()
                deals.extend(_parse(r.json(), dt))
            except Exception as e:
                log.error("NSE %s failed: %s", dt.value, e)
        client.close()
    return DealsResult(as_of=datetime.utcnow(), deals=deals)

def deals_to_summary_text(result: DealsResult) -> str:
    if result.error: return f"Error fetching deals: {result.error}"
    if not result.deals: return "No bulk or block deals found for the period."
    lines = [f"NSE Deals as of {result.as_of.strftime('%Y-%m-%d %H:%M UTC')} | Total: {len(result.deals)}", ""]
    for d in result.deals[:50]:
        lines.append(f"[{d.deal_type.value.upper()}] {d.symbol} | {d.buy_sell} | Qty:{d.quantity:,} | ₹{d.price:.2f} | {d.client_name}")
    return "\n".join(lines)

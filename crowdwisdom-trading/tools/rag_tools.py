"""tools/rag_tools.py — RAG retrieval and prompt building."""
from __future__ import annotations
import json
from typing import Any, Dict, List, Optional, Tuple
from data.models import Citation
from data.vector_store import VectorStore
from utils.config import get_settings
from utils.logger import get_logger
log = get_logger(__name__)
_STORE: Optional[VectorStore] = None

def get_store() -> VectorStore:
    global _STORE
    if _STORE is None: _STORE = VectorStore()
    return _STORE

def retrieve_context(query, ticker=None, sentiment_filter=None, top_k=None):
    store=get_store(); hits=store.query(query,top_k=top_k,ticker_filter=ticker,sentiment_filter=sentiment_filter)
    if not hits: return "No relevant transcripts found.", []
    lines=["RELEVANT TRANSCRIPT EXCERPTS (cite these):"]
    citations=[]
    for i,h in enumerate(hits,1):
        m,s=divmod(h["start_sec"],60); tsl=f"{m}:{s:02d}"
        url=f"{h['video_url']}&t={h['start_sec']}"
        lines.append(f"\n[{i}] Channel:{h['channel_name']}\n    Video:{h['video_title']}\n    Timestamp:{tsl} ({url})\n    Sentiment:{h['sentiment']} ({h['sentiment_score']:+.2f})\n    Text:\"{h['text'][:350]}\"")
        citations.append(Citation(channel_name=h["channel_name"],video_title=h["video_title"],video_url=url,timestamp_sec=h["start_sec"],timestamp_label=tsl,chunk_text=h["text"][:200]))
    return "\n".join(lines), citations

def build_chat_system_prompt(context_text, deals_text, custom_instructions=""):
    return f"""You are CrowdWisdom, an AI trading analyst for Indian equity markets (NSE/BSE).

RULES:
1. Answer ONLY from the provided context. If unsure say "I don't have enough data."
2. ALWAYS cite sources using [N] references.
3. Trading recommendations must include a risk disclaimer.
4. Do NOT hallucinate tickers or opinions.
5. Format currency as ₹.
{custom_instructions}

─── NSE BULK & BLOCK DEALS (last 24h) ───
{deals_text}

─── RETRIEVED YOUTUBE CONTEXT ───
{context_text}

─────────────────────────────────
End recommendations with:
⚠️ DISCLAIMER: This is crowd-sourced sentiment, not financial advice. Consult a SEBI-registered advisor."""

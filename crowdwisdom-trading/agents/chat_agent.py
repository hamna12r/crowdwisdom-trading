"""agents/chat_agent.py — RAG chatbot with optional Hermes mode."""
from __future__ import annotations
import uuid
from typing import Dict, List, Optional
import httpx
from data.models import ChatMessage, ChatRequest, ChatResponse, Citation
from data.vector_store import VectorStore
from tools.nse_tools import deals_to_summary_text, fetch_bulk_block_deals
from tools.rag_tools import build_chat_system_prompt, get_store, retrieve_context
from utils.config import get_settings
from utils.logger import get_logger, log_agent_step
log = get_logger(__name__)

class ChatAgent:
    NAME = "ChatAgent"
    def __init__(self, store=None, custom_instructions=""):
        self._cfg=get_settings(); self._store=store or get_store()
        self._ci=custom_instructions; self._deals_cache=None

    def _deals(self):
        if not self._deals_cache:
            try: self._deals_cache=deals_to_summary_text(fetch_bulk_block_deals())
            except: self._deals_cache="NSE deal data unavailable."
        return self._deals_cache

    def _ticker(self, q):
        from tools.apify_tools import extract_tickers
        t=extract_tickers(q); return t[0] if t else None

    def _llm(self, messages):
        import os, openai
        client = openai.OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))
        r = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages,
            temperature=0.3,
            max_tokens=1024,
        )
        return r.choices[0].message.content

    def chat(self, request: ChatRequest) -> ChatResponse:
        log_agent_step(log, self.NAME, "CHAT", request.session_id)
        ctx, cits=retrieve_context(request.message, ticker=self._ticker(request.message))
        sys_prompt=build_chat_system_prompt(ctx, self._deals(), self._ci)
        msgs=[{"role":"system","content":sys_prompt}]
        for m in request.history[-6:]: msgs.append({"role":m.role,"content":m.content})
        msgs.append({"role":"user","content":request.message})
        try: answer=self._llm(msgs)
        except Exception as e:
            log.error("LLM failed: %s",e); answer="I'm having trouble connecting. Please try again."
        used=[c for i,c in enumerate(cits,1) if f"[{i}]" in answer] or cits[:3]
        from tools.apify_tools import extract_tickers
        return ChatResponse(session_id=request.session_id, answer=answer, citations=used,
            tickers_mentioned=extract_tickers(answer))

    def quick_chat(self, message: str) -> str:
        return self.chat(ChatRequest(session_id=str(uuid.uuid4()), message=message)).answer

    def update_custom_instructions(self, instructions: str):
        self._ci=instructions

    def invalidate_deals_cache(self):
        self._deals_cache=None

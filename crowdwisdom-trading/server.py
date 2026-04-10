"""server.py — FastAPI REST API."""
from __future__ import annotations
import uuid
from contextlib import asynccontextmanager
from typing import Any, Dict, Optional
from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from agents.chat_agent import ChatAgent
from agents.feedback_agent import FeedbackAgent
from data.feedback_store import save_feedback
from data.models import ChatRequest, ChatResponse, Feedback, FeedbackRating
from data.vector_store import VectorStore
from pipeline.ingestion import IngestionPipeline
from pipeline.scheduler import start_scheduler, stop_scheduler
from tools.nse_tools import deals_to_summary_text, fetch_bulk_block_deals
from tools.sentiment_tools import aggregate_ticker_sentiment
from utils.config import get_settings
from utils.logger import get_logger
log = get_logger(__name__)
_store=_chat=_fb=_pipeline=None

@asynccontextmanager
async def lifespan(app):
    global _store,_chat,_fb,_pipeline
    _store=VectorStore(); _fb=FeedbackAgent()
    _chat=ChatAgent(store=_store,custom_instructions=_fb.load_guidelines())
    _pipeline=IngestionPipeline(); start_scheduler()
    yield
    stop_scheduler()

app=FastAPI(title="CrowdWisdom Trading API",version="1.0.0",lifespan=lifespan)
app.add_middleware(CORSMiddleware,allow_origins=["*"],allow_methods=["*"],allow_headers=["*"])

class FeedbackReq(BaseModel):
    session_id:str; rating:str; comment:Optional[str]=None; question:str; answer:str

@app.get("/health")
def health(): return {"status":"ok"}

@app.post("/chat",response_model=ChatResponse)
def chat(req:ChatRequest):
    if not _chat: raise HTTPException(503,"Not ready")
    if not req.session_id: req.session_id=str(uuid.uuid4())
    return _chat.chat(req)

@app.post("/feedback")
def feedback(req:FeedbackReq, bg:BackgroundTasks):
    try: rating=FeedbackRating(req.rating)
    except: raise HTTPException(400,f"Invalid rating: {req.rating}")
    rid=save_feedback(Feedback(session_id=req.session_id,rating=rating,comment=req.comment,question=req.question,answer=req.answer))
    if rating==FeedbackRating.THUMBS_DOWN: bg.add_task(_loop)
    return {"status":"saved","id":rid}

def _loop():
    global _chat,_fb
    if not _fb: return
    g=_fb.run(min_bad_examples=3)
    if g and _chat: _chat.update_custom_instructions(g)

@app.get("/sentiment/{ticker}")
def sentiment(ticker:str):
    if not _store: raise HTTPException(503,"Not ready")
    return _store.ticker_sentiment_stats(ticker.upper())

@app.get("/deals")
def deals():
    r=fetch_bulk_block_deals()
    return {"as_of":r.as_of.isoformat(),"total":len(r.deals),"deals":[d.model_dump() for d in r.deals[:100]]}

@app.get("/stats")
def stats():
    cfg=get_settings()
    return {"vector_store":_store.collection_stats() if _store else {},"feedback":_fb.stats() if _fb else {},"config":{"model":cfg.llm_model,"chunk_sec":cfg.chunk_seconds}}

@app.post("/pipeline/run")
def run_pipeline(bg:BackgroundTasks):
    if not _pipeline: raise HTTPException(503,"Not ready")
    bg.add_task(_pipeline.run,run_feedback_loop=True)
    return {"status":"started"}

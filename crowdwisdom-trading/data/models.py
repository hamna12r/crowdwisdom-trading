"""data/models.py — shared Pydantic models."""
from __future__ import annotations
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

class Sentiment(str, Enum):
    BULLISH = "bullish"; BEARISH = "bearish"
    NEUTRAL = "neutral"; MIXED = "mixed"

class DealType(str, Enum):
    BULK = "bulk"; BLOCK = "block"

class Deal(BaseModel):
    deal_type: DealType
    symbol: str; company_name: str; client_name: str
    buy_sell: str; quantity: int; price: float
    exchange: str = "NSE"; trade_date: str
    remarks: Optional[str] = None

class DealsResult(BaseModel):
    as_of: datetime = Field(default_factory=datetime.utcnow)
    deals: List[Deal] = []
    error: Optional[str] = None

class TranscriptSegment(BaseModel):
    chunk_id: str; video_id: str; channel_name: str; channel_id: str
    video_title: str; video_url: str; published_at: datetime
    start_sec: int; end_sec: int; text: str
    tickers_mentioned: List[str] = []
    sentiment: Optional[Sentiment] = None
    sentiment_score: Optional[float] = None
    sentiment_reason: Optional[str] = None

class YouTubeVideo(BaseModel):
    video_id: str; title: str; channel_name: str; channel_id: str
    url: str; published_at: datetime
    duration_sec: Optional[int] = None; view_count: Optional[int] = None
    transcript_raw: Optional[str] = None
    transcript_segments: List[TranscriptSegment] = []
    overall_sentiment: Optional[Sentiment] = None
    tickers_discussed: List[str] = []

class YouTubeScrapeResult(BaseModel):
    as_of: datetime = Field(default_factory=datetime.utcnow)
    videos: List[YouTubeVideo] = []; errors: List[str] = []; total_segments: int = 0

class TickerSentimentSummary(BaseModel):
    ticker: str; company_name: Optional[str] = None
    overall_sentiment: Sentiment
    bullish_count: int = 0; bearish_count: int = 0
    neutral_count: int = 0; avg_score: float = 0.0
    top_reasons: List[str] = []
    cited_videos: List[Dict[str, Any]] = []
    last_updated: datetime = Field(default_factory=datetime.utcnow)

class ChatMessage(BaseModel):
    role: str; content: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class ChatRequest(BaseModel):
    session_id: str; message: str; history: List[ChatMessage] = []

class Citation(BaseModel):
    channel_name: str; video_title: str; video_url: str
    timestamp_sec: int; timestamp_label: str; chunk_text: str

class ChatResponse(BaseModel):
    session_id: str; answer: str; citations: List[Citation] = []
    tickers_mentioned: List[str] = []
    recommendation: Optional[str] = None
    confidence: Optional[float] = None

class FeedbackRating(str, Enum):
    THUMBS_UP = "thumbs_up"; THUMBS_DOWN = "thumbs_down"; NEUTRAL = "neutral"

class Feedback(BaseModel):
    session_id: str; message_id: Optional[str] = None
    rating: FeedbackRating; comment: Optional[str] = None
    question: str; answer: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)

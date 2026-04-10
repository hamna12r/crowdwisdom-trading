"""tools/sentiment_tools.py — LLM sentiment analysis via OpenRouter."""
from __future__ import annotations
import json, time
from typing import Any, Dict, List, Optional
import httpx
from data.models import Sentiment, TickerSentimentSummary, TranscriptSegment
from utils.config import get_settings
from utils.logger import get_logger
log = get_logger(__name__)

_SYS = """You are a financial sentiment classifier for Indian equity markets.
Respond ONLY with a valid JSON array (no markdown). Each element:
{"sentiment":"bullish"|"bearish"|"neutral"|"mixed","score":<float -1 to 1>,"reason":"<25 words max>","tickers_sentiment":{}}"""

def _call(messages, model=None):
    cfg=get_settings()
    hdrs={"Authorization":f"Bearer {cfg.openrouter_api_key}","HTTP-Referer":"https://crowdwisdom.app","Content-Type":"application/json"}
    for _ in range(3):
        try:
            with httpx.Client(timeout=60) as c:
                r=c.post(f"{cfg.openrouter_base_url}/chat/completions",headers=hdrs,
                    json={"model":model or cfg.llm_model,"messages":messages,"temperature":0.1,"max_tokens":2048})
                r.raise_for_status(); return r.json()["choices"][0]["message"]["content"]
        except Exception as e:
            log.warning("OpenRouter: %s",e); time.sleep(2)
    return None

def analyse_segments(segments: List[TranscriptSegment]) -> List[TranscriptSegment]:
    for i in range(0, len(segments), 10):
        batch=segments[i:i+10]
        excerpts="\n\n".join(
            f"[{j+1}] Channel:{s.channel_name} Tickers:{s.tickers_mentioned}\n{s.text[:500]}"
            for j,s in enumerate(batch)
        )
        raw=_call([{"role":"system","content":_SYS},{"role":"user","content":f"Classify {len(batch)} excerpts:\n{excerpts}"}])
        if not raw: continue
        try:
            res=json.loads(raw.strip().lstrip("```json").lstrip("```").rstrip("```").strip())
            for seg,r in zip(batch,res):
                seg.sentiment=Sentiment(r.get("sentiment","neutral"))
                seg.sentiment_score=float(r.get("score",0))
                seg.sentiment_reason=str(r.get("reason",""))
        except Exception as e:
            log.warning("Sentiment parse error: %s",e)
        time.sleep(0.5)
    return segments

def aggregate_ticker_sentiment(segments: List[TranscriptSegment], ticker: str) -> TickerSentimentSummary:
    up=ticker.upper()
    rel=[s for s in segments if up in [t.upper() for t in s.tickers_mentioned]]
    counts={"bullish":0,"bearish":0,"neutral":0,"mixed":0}
    scores,reasons,cited=[],[],[]
    for seg in rel:
        s=seg.sentiment.value if seg.sentiment else "neutral"
        counts[s]=counts.get(s,0)+1
        if seg.sentiment_score: scores.append(seg.sentiment_score)
        if seg.sentiment_reason: reasons.append(seg.sentiment_reason)
        m,sc=divmod(seg.start_sec,60)
        cited.append({"channel":seg.channel_name,"video_title":seg.video_title,"url":seg.video_url,"timestamp_sec":seg.start_sec,"timestamp_label":f"{m}:{sc:02d}"})
    overall=Sentiment(max(counts,key=lambda k:counts[k])) if rel else Sentiment.NEUTRAL
    return TickerSentimentSummary(
        ticker=up, overall_sentiment=overall,
        bullish_count=counts["bullish"], bearish_count=counts["bearish"],
        neutral_count=counts["neutral"],
        avg_score=round(sum(scores)/len(scores),3) if scores else 0.0,
        top_reasons=reasons[:5], cited_videos=cited[:10],
    )

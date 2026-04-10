"""tools/apify_tools.py — Apify YouTube scraper + transcript chunking."""
from __future__ import annotations
import re, time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
import httpx
from data.models import TranscriptSegment, YouTubeVideo, YouTubeScrapeResult
from utils.config import INDIAN_TRADING_CHANNELS, get_settings
from utils.logger import get_logger
log = get_logger(__name__)

_APIFY_BASE = "https://api.apify.com/v2"
_ACTOR_ID = "bernardo/youtube-scraper"

_ALIASES: Dict[str,str] = {
    "RELIANCE":"RELIANCE","HDFC BANK":"HDFCBANK","HDFCBANK":"HDFCBANK",
    "INFOSYS":"INFY","INFY":"INFY","TCS":"TCS","TATA CONSULTANCY":"TCS",
    "WIPRO":"WIPRO","HCL":"HCLTECH","HCLTECH":"HCLTECH",
    "ICICI BANK":"ICICIBANK","ICICIBANK":"ICICIBANK",
    "KOTAK":"KOTAKBANK","KOTAKBANK":"KOTAKBANK",
    "BAJAJ FINANCE":"BAJFINANCE","BAJFINANCE":"BAJFINANCE",
    "SBI":"SBIN","SBIN":"SBIN","STATE BANK":"SBIN",
    "MARUTI":"MARUTI","TATAMOTORS":"TATAMOTORS","TATA MOTORS":"TATAMOTORS",
    "ADANI":"ADANIENT","ADANIENT":"ADANIENT",
    "NIFTY":"NIFTY50","BANKNIFTY":"BANKNIFTY","SENSEX":"SENSEX",
    "NIFTY 50":"NIFTY50","BANK NIFTY":"BANKNIFTY",
    "ZOMATO":"ZOMATO","PAYTM":"PAYTM","ITC":"ITC",
    "AIRTEL":"BHARTIARTL","BHARTI AIRTEL":"BHARTIARTL",
    "AXIS BANK":"AXISBANK","AXISBANK":"AXISBANK",
    "HINDUSTAN UNILEVER":"HINDUNILVR","HUL":"HINDUNILVR",
    "ONGC":"ONGC","LT":"LT","LARSEN":"LT",
}
_RE = re.compile(
    r"\b(" + "|".join(re.escape(k) for k in sorted(_ALIASES,key=len,reverse=True)) + r")\b",
    re.IGNORECASE,
)

def extract_tickers(text: str) -> List[str]:
    found = set()
    for m in _RE.finditer(text):
        n = _ALIASES.get(m.group(0).upper())
        if n: found.add(n)
    return sorted(found)

def _parse_captions(captions: Any) -> List[Tuple[int,int,str]]:
    segs = []
    if isinstance(captions, list):
        for item in captions:
            if not isinstance(item,dict): continue
            try:
                s=int(float(item.get("start",0))); d=int(float(item.get("dur",5)))
                t=str(item.get("text","")).strip()
                if t: segs.append((s,s+d,t))
            except: pass
    elif isinstance(captions,str):
        for block in re.split(r"\n{2,}",captions.strip()):
            lines=block.strip().splitlines()
            tl=next((l for l in lines if "-->" in l),None)
            if not tl: continue
            text=" ".join(l for l in lines if "-->" not in l and not l.isdigit()).strip()
            if not text: continue
            m=re.match(r"(\d+):(\d+):(\d+)[\.,]\d+\s*-->\s*(\d+):(\d+):(\d+)",tl)
            if m:
                h1,m1,s1,h2,m2,s2=(int(x) for x in m.groups())
                segs.append((h1*3600+m1*60+s1, h2*3600+m2*60+s2, text))
    return segs

def chunk_transcript(video: YouTubeVideo, raw: Any, chunk_sec: int) -> List[TranscriptSegment]:
    events = _parse_captions(raw)
    if not events:
        return [TranscriptSegment(
            chunk_id=f"{video.video_id}_0", video_id=video.video_id,
            channel_name=video.channel_name, channel_id=video.channel_id,
            video_title=video.title, video_url=video.url,
            published_at=video.published_at, start_sec=0, end_sec=0,
            text=video.title, tickers_mentioned=extract_tickers(video.title),
        )]
    chunks, cur_start, cur_texts = [], events[0][0], []
    for start, end, text in events:
        if start >= cur_start + chunk_sec:
            t = " ".join(cur_texts).strip()
            if t:
                chunks.append(TranscriptSegment(
                    chunk_id=f"{video.video_id}_{cur_start}", video_id=video.video_id,
                    channel_name=video.channel_name, channel_id=video.channel_id,
                    video_title=video.title, video_url=video.url,
                    published_at=video.published_at, start_sec=cur_start, end_sec=start,
                    text=t, tickers_mentioned=extract_tickers(t),
                ))
            cur_start=start; cur_texts=[text]
        else:
            cur_texts.append(text)
    if cur_texts:
        t=" ".join(cur_texts).strip()
        if t:
            chunks.append(TranscriptSegment(
                chunk_id=f"{video.video_id}_{cur_start}", video_id=video.video_id,
                channel_name=video.channel_name, channel_id=video.channel_id,
                video_title=video.title, video_url=video.url,
                published_at=video.published_at, start_sec=cur_start, end_sec=cur_start+chunk_sec,
                text=t, tickers_mentioned=extract_tickers(t),
            ))
    return chunks

def scrape_youtube_videos(channels=None, max_videos=None, published_after_hours=24) -> YouTubeScrapeResult:
    cfg = get_settings()
    ch = channels or INDIAN_TRADING_CHANNELS
    n = max_videos or cfg.max_yt_videos
    after = (datetime.now(timezone.utc)-timedelta(hours=published_after_hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
    result = YouTubeScrapeResult(); hdrs = {"Authorization":f"Bearer {cfg.apify_api_token}","Content-Type":"application/json"}
    batches=[ch[i:i+10] for i in range(0,len(ch),10)]
    collected=[]
    for bi,batch in enumerate(batches):
        if len(collected)>=n: break
        inp={"searchQueries":[f"{c} NSE trading" for c in batch],"maxResults":min(10,n-len(collected)),"maxResultsShorts":0,"downloadSubtitles":True,"subtitlesLanguage":"en","dateFrom":after}
        try:
            with httpx.Client(timeout=30) as c:
                r=c.post(f"{_APIFY_BASE}/acts/{_ACTOR_ID}/runs",headers=hdrs,json=inp); r.raise_for_status()
                run_id=r.json().get("data",{}).get("id")
            for _ in range(60):
                time.sleep(5)
                with httpx.Client(timeout=15) as c:
                    s=c.get(f"{_APIFY_BASE}/acts/{_ACTOR_ID}/runs/{run_id}",headers=hdrs); s.raise_for_status()
                st=s.json().get("data",{}).get("status","")
                if st=="SUCCEEDED":
                    did=s.json().get("data",{}).get("defaultDatasetId")
                    with httpx.Client(timeout=60) as c:
                        items=c.get(f"{_APIFY_BASE}/datasets/{did}/items?format=json&limit={min(10,n)}&clean=true",headers=hdrs).json()
                    collected.extend(items); break
                if st in ("FAILED","ABORTED","TIMED-OUT"):
                    result.errors.append(f"Batch {bi+1}: {st}"); break
        except Exception as e:
            result.errors.append(str(e))
    for item in collected[:n]:
        try:
            vid_id=item.get("id") or item.get("videoId","")
            pub=item.get("date") or item.get("publishedAt","")
            try: pub_dt=datetime.fromisoformat(pub.replace("Z","+00:00"))
            except: pub_dt=datetime.now(timezone.utc)
            vid=YouTubeVideo(
                video_id=vid_id, title=item.get("title",""),
                channel_name=item.get("channelName","Unknown"),
                channel_id=item.get("channelId",""),
                url=item.get("url",f"https://youtube.com/watch?v={vid_id}"),
                published_at=pub_dt,
            )
            caps=item.get("subtitles") or item.get("captions") or item.get("transcript") or []
            vid.transcript_segments=chunk_transcript(vid,caps,cfg.chunk_seconds)
            all_t=set(extract_tickers(vid.title))
            for seg in vid.transcript_segments: all_t.update(seg.tickers_mentioned)
            vid.tickers_discussed=sorted(all_t)
            result.videos.append(vid)
            result.total_segments+=len(vid.transcript_segments)
        except Exception as e:
            result.errors.append(str(e))
    return result

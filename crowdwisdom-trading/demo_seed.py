"""demo_seed.py — seed fake data for testing without real API keys."""
from __future__ import annotations
import argparse, os, sys
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("OPENROUTER_API_KEY","demo_key")
os.environ.setdefault("APIFY_API_TOKEN","demo_token")

from data.models import Sentiment, TranscriptSegment
from data.vector_store import VectorStore

CHUNKS = [
    dict(id="rel1",ch="Trading Chanakya",title="RELIANCE Breakout",url="https://yt.com/watch?v=rel1",s=185,
         text="Reliance has broken out of 2900 on strong volumes. Target 3100. I am bullish.",t=["RELIANCE"],sent="bullish",sc=0.85,r="Volume breakout"),
    dict(id="rel2",ch="Booming Bulls",title="Top 5 Stocks Apr 2026",url="https://yt.com/watch?v=rel2",s=423,
         text="Reliance refining margins improved. Jio added 8 million subscribers this quarter.",t=["RELIANCE"],sent="bullish",sc=0.75,r="Improving margins"),
    dict(id="hdf1",ch="SOIC Finance",title="HDFC Bank Q4 Dive",url="https://yt.com/watch?v=hdf1",s=540,
         text="HDFC Bank NIM recovering, up 10 bps. This was the key post-merger concern.",t=["HDFCBANK"],sent="bullish",sc=0.80,r="NIM recovery"),
    dict(id="hdf2",ch="Vivek Bajaj",title="Banking Outlook",url="https://yt.com/watch?v=hdf2",s=1230,
         text="HDFC Bank at 2.1x book — historic discount. Long term accumulation zone.",t=["HDFCBANK"],sent="bullish",sc=0.90,r="Cheap valuation"),
    dict(id="tcs1",ch="MarketGurukul",title="TCS Cup Handle",url="https://yt.com/watch?v=tcs1",s=380,
         text="TCS forming cup and handle on weekly chart. Breakout above 4050 targets 4250.",t=["TCS"],sent="bullish",sc=0.85,r="Cup and handle pattern"),
    dict(id="tcs2",ch="Trade with Trend",title="IT Post Q4",url="https://yt.com/watch?v=tcs2",s=720,
         text="TCS beat Q4 by 3 percent and guided 8 percent revenue growth. Very positive.",t=["TCS"],sent="bullish",sc=0.78,r="Q4 beat"),
    dict(id="nif1",ch="Nitin Bhatia",title="Nifty Weekly",url="https://yt.com/watch?v=nif1",s=0,
         text="Nifty broke above 23500 on weekly close. FIIs positive. VIX below 14.",t=["NIFTY50"],sent="bullish",sc=0.82,r="Breakout with positive FII"),
    dict(id="nif2",ch="Subhasish Pani",title="Nifty Divergence",url="https://yt.com/watch?v=nif2",s=450,
         text="Bearish RSI divergence on Nifty hourly. Book partial profits if long.",t=["NIFTY50"],sent="bearish",sc=-0.45,r="RSI divergence"),
    dict(id="ada1",ch="Elearnmarkets",title="Adani Risk",url="https://yt.com/watch?v=ada1",s=210,
         text="Adani Enterprises saw large FII block selling today. Cautious at 2300 support.",t=["ADANIENT"],sent="bearish",sc=-0.60,r="FII block selling"),
    dict(id="sbi1",ch="Investyadnya",title="SBI Analysis",url="https://yt.com/watch?v=sbi1",s=800,
         text="SBI ROE at 18 percent. Still cheap at 1.2x book. Strong buy long term.",t=["SBIN"],sent="bullish",sc=0.88,r="Strong ROE cheap valuation"),
    dict(id="inf1",ch="CA Rachana",title="IT Sector",url="https://yt.com/watch?v=inf1",s=600,
         text="Infosys cheaper than TCS on every metric. Better buy for IT exposure.",t=["INFY"],sent="bullish",sc=0.70,r="Cheaper vs TCS"),
    dict(id="ici1",ch="Pranjal Kamra",title="Best Banks",url="https://yt.com/watch?v=ici1",s=260,
         text="ICICI Bank my top pick. 14 percent loan growth and consistent management.",t=["ICICIBANK"],sent="bullish",sc=0.87,r="Strong loan growth"),
]

def seed(clear=False):
    store=VectorStore()
    if clear: store.clear(); print("Cleared store.")
    base=datetime.now(timezone.utc)-timedelta(hours=6)
    segs=[]
    for i,c in enumerate(CHUNKS):
        segs.append(TranscriptSegment(
            chunk_id=f"{c['id']}_{c['s']}",video_id=c["id"],channel_name=c["ch"],
            channel_id=f"UC_{c['id']}",video_title=c["title"],video_url=c["url"],
            published_at=base-timedelta(minutes=i*15),
            start_sec=c["s"],end_sec=c["s"]+45,text=c["text"],
            tickers_mentioned=c["t"],sentiment=Sentiment(c["sent"]),
            sentiment_score=c["sc"],sentiment_reason=c["r"],
        ))
    n=store.upsert_segments(segs)
    tickers=sorted(set(t for c in CHUNKS for t in c["t"]))
    channels=sorted(set(c["ch"] for c in CHUNKS))
    print(f"\n✅  Seeded {n} chunks")
    print(f"   Channels : {', '.join(channels)}")
    print(f"   Tickers  : {', '.join(tickers)}")
    return n

def demo_chat():
    from agents.chat_agent import ChatAgent
    from data.models import ChatRequest
    agent=ChatAgent()
    print("\n" + "="*55 + "\n  CrowdWisdom Demo  (needs OPENROUTER_API_KEY for answers)\n" + "="*55)
    for q in ["What is the sentiment on RELIANCE?","Why are people bullish on HDFC Bank?","Should I buy TCS?","Nifty outlook?"]:
        print(f"\n💬 {q}")
        try:
            r=agent.chat(ChatRequest(session_id="demo",message=q))
            print(f"🤖 {r.answer[:500]}")
            for i,c in enumerate(r.citations[:2],1):
                print(f"   [{i}] {c.channel_name} — {c.timestamp_label}")
        except Exception as e: print(f"   ⚠️  {e}")

if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("--seed-only",action="store_true"); p.add_argument("--clear",action="store_true")
    a=p.parse_args()
    seed(a.clear)
    if not a.seed_only: demo_chat()

"""main.py — entry point."""
from __future__ import annotations
import argparse, sys

def parse_args():
    p=argparse.ArgumentParser(description="CrowdWisdom Trading")
    p.add_argument("--pipeline",action="store_true")
    p.add_argument("--no-server",action="store_true",dest="no_server")
    p.add_argument("--chat",action="store_true")
    p.add_argument("--feedback",action="store_true")
    p.add_argument("--skip-youtube",action="store_true",dest="skip_youtube")
    p.add_argument("--skip-deals",action="store_true",dest="skip_deals")
    return p.parse_args()

def run_pipeline(skip_youtube=False,skip_deals=False):
    from pipeline.ingestion import IngestionPipeline
    import json
    r=IngestionPipeline().run(skip_youtube=skip_youtube,skip_deals=skip_deals,run_feedback_loop=True)
    print(json.dumps(r,indent=2,default=str))

def run_cli_chat():
    from agents.chat_agent import ChatAgent
    from agents.feedback_agent import FeedbackAgent
    from data.feedback_store import save_feedback
    from data.models import ChatMessage,ChatRequest,Feedback,FeedbackRating
    import uuid
    agent=ChatAgent(custom_instructions=FeedbackAgent().load_guidelines())
    sid=str(uuid.uuid4()); history=[]
    print("\n" + "="*55 + "\n  CrowdWisdom Trading Chat  (type exit to quit)\n" + "="*55)
    while True:
        try: q=input("\nYou: ").strip()
        except (EOFError,KeyboardInterrupt): break
        if not q: continue
        if q.lower() in ("exit","quit","q"): break
        resp=agent.chat(ChatRequest(session_id=sid,message=q,history=history))
        print(f"\nCrowdWisdom: {resp.answer}")
        for i,c in enumerate(resp.citations[:3],1):
            print(f"  [{i}] {c.channel_name} — {c.video_title} @ {c.timestamp_label}")
            print(f"       {c.video_url}")
        r=input("\nRate (u=👍 d=👎 enter=skip): ").strip().lower()
        if r in ("u","d"):
            rt=FeedbackRating.THUMBS_UP if r=="u" else FeedbackRating.THUMBS_DOWN
            cm=input("Comment (enter to skip): ").strip() if r=="d" else None
            save_feedback(Feedback(session_id=sid,rating=rt,comment=cm or None,question=q,answer=resp.answer))
            print("✓ Saved")
        history+=[ChatMessage(role="user",content=q),ChatMessage(role="assistant",content=resp.answer)]

if __name__=="__main__":
    args=parse_args()
    if args.pipeline:
        run_pipeline(args.skip_youtube,args.skip_deals)
        if args.no_server: sys.exit(0)
    if args.feedback:
        from agents.feedback_agent import FeedbackAgent
        r=FeedbackAgent().run(min_bad_examples=1)
        print(r or "No update yet."); sys.exit(0) if args.no_server else None
    if args.chat:
        run_cli_chat(); sys.exit(0)
    import uvicorn
    from utils.config import get_settings
    cfg=get_settings()
    uvicorn.run("server:app",host=cfg.host,port=cfg.port,log_level=cfg.log_level.lower())

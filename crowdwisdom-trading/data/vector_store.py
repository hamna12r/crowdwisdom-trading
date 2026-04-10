"""data/vector_store.py — ChromaDB vector store."""
from __future__ import annotations
import json, os
from datetime import datetime
from typing import Any, Dict, List, Optional
import chromadb
from chromadb.config import Settings as ChromaSettings
from data.models import TranscriptSegment
from utils.config import get_settings
from utils.logger import get_logger
log = get_logger(__name__)
_EMBED_MODEL = "all-MiniLM-L6-v2"

def _make_chroma_client():
    cfg = get_settings()
    os.makedirs(cfg.chroma_persist_dir, exist_ok=True)
    return chromadb.PersistentClient(
        path=cfg.chroma_persist_dir,
        settings=ChromaSettings(anonymized_telemetry=False),
    )

def _get_collection(client):
    cfg = get_settings()
    try:
        from chromadb.utils import embedding_functions
        ef = embedding_functions.SentenceTransformerEmbeddingFunction(model_name=_EMBED_MODEL)
    except Exception:
        ef = None
    return client.get_or_create_collection(
        name=cfg.chroma_collection_name, embedding_function=ef,
        metadata={"hnsw:space": "cosine"},
    )

class VectorStore:
    def __init__(self):
        self._client = _make_chroma_client()
        self._col = _get_collection(self._client)
        log.info("VectorStore ready — %d docs", self._col.count())

    def upsert_segments(self, segments: List[TranscriptSegment]) -> int:
        if not segments: return 0
        ids, documents, metadatas = [], [], []
        for seg in segments:
            ids.append(seg.chunk_id)
            documents.append(seg.text)
            metadatas.append({
                "video_id": seg.video_id, "channel_name": seg.channel_name,
                "channel_id": seg.channel_id, "video_title": seg.video_title,
                "video_url": seg.video_url,
                "published_at": seg.published_at.isoformat(),
                "start_sec": seg.start_sec, "end_sec": seg.end_sec,
                "tickers_mentioned": json.dumps(seg.tickers_mentioned),
                "sentiment": seg.sentiment.value if seg.sentiment else "neutral",
                "sentiment_score": seg.sentiment_score or 0.0,
                "sentiment_reason": seg.sentiment_reason or "",
            })
        self._col.upsert(ids=ids, documents=documents, metadatas=metadatas)
        log.info("Upserted %d segments", len(ids))
        return len(ids)

    def query(self, query_text: str, top_k=None, ticker_filter=None, sentiment_filter=None):
        cfg = get_settings()
        n = min(top_k or cfg.rag_top_k, max(1, self._col.count()))
        where = {"sentiment": {"$eq": sentiment_filter}} if sentiment_filter else None
        results = self._col.query(
            query_texts=[query_text], n_results=n, where=where,
            include=["documents","metadatas","distances"],
        )
        hits = []
        if not results["ids"] or not results["ids"][0]: return hits
        for cid, doc, meta, dist in zip(
            results["ids"][0], results["documents"][0],
            results["metadatas"][0], results["distances"][0],
        ):
            tickers = json.loads(meta.get("tickers_mentioned","[]"))
            if ticker_filter and ticker_filter.upper() not in [t.upper() for t in tickers]:
                continue
            hits.append({
                "chunk_id": cid, "text": doc, "distance": dist,
                "channel_name": meta.get("channel_name",""),
                "video_title": meta.get("video_title",""),
                "video_url": meta.get("video_url",""),
                "start_sec": int(meta.get("start_sec",0)),
                "end_sec": int(meta.get("end_sec",0)),
                "tickers_mentioned": tickers,
                "sentiment": meta.get("sentiment","neutral"),
                "sentiment_score": float(meta.get("sentiment_score",0)),
                "sentiment_reason": meta.get("sentiment_reason",""),
                "published_at": meta.get("published_at",""),
            })
        return hits

    def ticker_sentiment_stats(self, ticker: str):
        results = self._col.get(include=["metadatas"])
        counts = {"bullish":0,"bearish":0,"neutral":0,"mixed":0}
        scores = []
        for meta in results.get("metadatas",[]):
            tickers = json.loads(meta.get("tickers_mentioned","[]"))
            if ticker.upper() in [t.upper() for t in tickers]:
                s = meta.get("sentiment","neutral")
                counts[s] = counts.get(s,0)+1
                sc = float(meta.get("sentiment_score",0))
                if sc: scores.append(sc)
        return {"ticker": ticker.upper(), "counts": counts,
                "avg_score": round(sum(scores)/len(scores),3) if scores else 0.0,
                "total_mentions": sum(counts.values())}

    def collection_stats(self):
        return {"total_chunks": self._col.count(), "collection_name": self._col.name}

    def clear(self):
        cfg = get_settings()
        self._client.delete_collection(cfg.chroma_collection_name)
        self._col = _get_collection(self._client)
        log.warning("Vector store cleared.")

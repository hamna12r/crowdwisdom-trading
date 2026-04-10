"""tests/test_pipeline.py — unit tests (no real API calls)."""
from __future__ import annotations
import uuid
from datetime import datetime, timezone
from typing import List
from unittest.mock import MagicMock, patch
import pytest
from data.models import (
    Deal, DealType, DealsResult, Feedback, FeedbackRating,
    Sentiment, TranscriptSegment, YouTubeVideo,
)
from tools.apify_tools import chunk_transcript, extract_tickers
from tools.nse_tools import deals_to_summary_text


class TestTickerExtraction:
    def test_known_tickers(self):
        tickers = extract_tickers("Bullish on RELIANCE and HDFC Bank, watching INFY closely.")
        assert "RELIANCE" in tickers
        assert "HDFCBANK" in tickers
        assert "INFY" in tickers

    def test_index_detection(self):
        tickers = extract_tickers("Nifty looks weak; BankNifty may hit support.")
        assert "NIFTY50" in tickers
        assert "BANKNIFTY" in tickers

    def test_no_false_positives(self):
        assert extract_tickers("The weather is nice today.") == []

    def test_case_insensitive(self):
        tickers = extract_tickers("tcs and wipro are IT giants")
        assert "TCS" in tickers
        assert "WIPRO" in tickers


def _make_video(vid="TEST123"):
    return YouTubeVideo(
        video_id=vid, title="RELIANCE analysis — buy or sell?",
        channel_name="Trading Chanakya", channel_id="UC_test",
        url=f"https://www.youtube.com/watch?v={vid}",
        published_at=datetime.now(timezone.utc),
    )


class TestChunking:
    def test_list_captions_chunked(self):
        caps = [
            {"text": "Reliance bullish today", "start": "0",  "dur": "3"},
            {"text": "Breaking 2900 resistance", "start": "3",  "dur": "3"},
            {"text": "Target is 3200 rupees",   "start": "50", "dur": "3"},
        ]
        segs = chunk_transcript(_make_video(), caps, chunk_sec=45)
        assert len(segs) >= 1
        assert segs[0].start_sec == 0

    def test_empty_captions_fallback(self):
        segs = chunk_transcript(_make_video(), [], chunk_sec=45)
        assert len(segs) == 1
        assert "RELIANCE" in segs[0].tickers_mentioned

    def test_chunk_id_format(self):
        caps = [{"text": "SBI looks strong", "start": "10", "dur": "5"}]
        segs = chunk_transcript(_make_video("VID001"), caps, chunk_sec=45)
        assert segs[0].chunk_id.startswith("VID001_")

    def test_tickers_in_chunk(self):
        caps = [{"text": "HDFC Bank and Kotak at support", "start": "0", "dur": "5"}]
        segs = chunk_transcript(_make_video(), caps, chunk_sec=45)
        assert "HDFCBANK" in segs[0].tickers_mentioned
        assert "KOTAKBANK" in segs[0].tickers_mentioned

    def test_vtt_captions(self):
        vtt = (
            "1\n00:00:00.000 --> 00:00:05.000\nBullish on INFY\n\n"
            "2\n00:01:00.000 --> 00:01:05.000\nTCS also good\n\n"
        )
        segs = chunk_transcript(_make_video(), vtt, chunk_sec=45)
        assert len(segs) >= 1


class TestDealsFormatting:
    def _result(self, n=2):
        deals = [Deal(
            deal_type=DealType.BULK, symbol="RELIANCE",
            company_name="Reliance Industries", client_name="Morgan Stanley",
            buy_sell="BUY", quantity=500_000, price=2950.50, trade_date="07-04-2026",
        ) for _ in range(n)]
        return DealsResult(deals=deals)

    def test_contains_symbol(self):
        assert "RELIANCE" in deals_to_summary_text(self._result())

    def test_empty(self):
        text = deals_to_summary_text(DealsResult(deals=[]))
        assert "no" in text.lower() or "No" in text

    def test_error(self):
        text = deals_to_summary_text(DealsResult(error="Timeout"))
        assert "error" in text.lower() or "Error" in text


class TestSentimentAggregation:
    def _segs(self):
        base = dict(
            video_id="V1", channel_id="C1", video_title="Analysis",
            video_url="https://yt.com/v=1",
            published_at=datetime.now(timezone.utc), end_sec=45, text="test",
        )
        return [
            TranscriptSegment(chunk_id="V1_0",  channel_name="Ch1", start_sec=0,
                tickers_mentioned=["RELIANCE"], sentiment=Sentiment.BULLISH,
                sentiment_score=0.8, sentiment_reason="Strong fundamentals", **base),
            TranscriptSegment(chunk_id="V1_45", channel_name="Ch2", start_sec=45,
                tickers_mentioned=["RELIANCE"], sentiment=Sentiment.BULLISH,
                sentiment_score=0.6, sentiment_reason="Good breakout", **base),
            TranscriptSegment(chunk_id="V1_90", channel_name="Ch3", start_sec=90,
                tickers_mentioned=["RELIANCE"], sentiment=Sentiment.BEARISH,
                sentiment_score=-0.4, sentiment_reason="Overbought", **base),
        ]

    def test_dominant_sentiment(self):
        from tools.sentiment_tools import aggregate_ticker_sentiment
        s = aggregate_ticker_sentiment(self._segs(), "RELIANCE")
        assert s.overall_sentiment == Sentiment.BULLISH
        assert s.bullish_count == 2 and s.bearish_count == 1

    def test_avg_score(self):
        from tools.sentiment_tools import aggregate_ticker_sentiment
        s = aggregate_ticker_sentiment(self._segs(), "RELIANCE")
        assert abs(s.avg_score - round((0.8 + 0.6 - 0.4) / 3, 3)) < 0.01

    def test_unknown_ticker(self):
        from tools.sentiment_tools import aggregate_ticker_sentiment
        s = aggregate_ticker_sentiment(self._segs(), "WIPRO")
        assert s.overall_sentiment == Sentiment.NEUTRAL


class TestFeedbackStore:
    def test_save_and_retrieve(self, tmp_path):
        import os
        os.environ["FEEDBACK_DB_PATH"] = str(tmp_path / "fb.db")
        import utils.config as cfg_mod
        cfg_mod.get_settings.cache_clear()
        from data.feedback_store import get_low_rated, save_feedback
        fb = Feedback(
            session_id="s1", rating=FeedbackRating.THUMBS_DOWN,
            comment="Wrong", question="RELIANCE sentiment?", answer="Bullish.",
        )
        rid = save_feedback(fb)
        assert rid > 0
        bad = get_low_rated(10)
        assert any(b.session_id == "s1" for b in bad)

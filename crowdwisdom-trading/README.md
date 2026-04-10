# CrowdWisdom Trading 🇮🇳

> Sentiment analysis of **100 Indian trading YouTubers** combined with NSE bulk/block deal data.
> Powered by Hermes agents, OpenRouter (free LLMs), Apify, and ChromaDB RAG.

---

## Quick Start

```bash
# 1. Generate the project (only need bootstrap.py)
python bootstrap.py

# 2. Install dependencies
cd crowdwisdom-trading
pip install -r requirements.txt

# 3. Configure
cp .env.example .env        # add OPENROUTER_API_KEY + APIFY_API_TOKEN

# 4. Seed demo data (no API keys needed to test)
python demo_seed.py

# 5. Run tests
pytest tests/ -v

# 6. Start server
python main.py
# Docs at http://localhost:8000/docs
```

---

## Architecture

```
DealsAgent          YouTubeAgent           FeedbackAgent
(NSE API /          (Apify YT Scraper      (Closed Learning
 jugaad-data)        + Sentiment)           Loop via Hermes)
     │                    │                      │
     ▼                    ▼                      ▼
DealsResult      TranscriptSegments        SQLite Feedback
                  (45s chunks + LLM         + Hermes Skills
                   sentiment scores)
                        │
                        ▼
                  ChromaDB RAG
                  Vector Store
                        │
              ┌─────────┘
              ▼
          ChatAgent  ◄── Hermes AIAgent
          (RAG+LLM)      (tool-calling +
              │           trajectory saving)
              ▼
          FastAPI REST API
```

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/chat` | Main chatbot — ask about any NSE stock |
| `POST` | `/feedback` | Rate a response (👍 / 👎) |
| `GET` | `/sentiment/{ticker}` | Aggregated sentiment for a ticker |
| `GET` | `/deals` | Latest NSE bulk & block deals |
| `GET` | `/stats` | System stats (chunks, feedback counts) |
| `POST` | `/pipeline/run` | Trigger a data refresh |
| `GET` | `/health` | Health check |

### Example requests

```bash
# Chat
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id":"s1","message":"What is the sentiment on RELIANCE?"}'

# Sentiment summary
curl http://localhost:8000/sentiment/HDFCBANK

# Submit feedback
curl -X POST http://localhost:8000/feedback \
  -H "Content-Type: application/json" \
  -d '{"session_id":"s1","rating":"thumbs_up","question":"RELIANCE?","answer":"Bullish."}'
```

---

## Project Structure

```
crowdwisdom-trading/
├── agents/
│   ├── chat_agent.py        # RAG chatbot (Hermes + OpenRouter)
│   ├── deals_agent.py       # NSE bulk/block deals fetcher
│   ├── youtube_agent.py     # Scrape → chunk → sentiment → ingest
│   └── feedback_agent.py   # Closed learning loop
├── data/
│   ├── models.py            # Pydantic models
│   ├── vector_store.py      # ChromaDB wrapper
│   └── feedback_store.py   # SQLite feedback
├── tools/
│   ├── nse_tools.py         # jugaad-data / NSE API
│   ├── apify_tools.py       # Apify YT scraper + chunking
│   ├── sentiment_tools.py   # OpenRouter batch sentiment
│   └── rag_tools.py         # Retrieval + prompt builder
├── pipeline/
│   ├── ingestion.py         # Full refresh orchestrator
│   └── scheduler.py         # APScheduler (every 6h)
├── utils/
│   ├── config.py            # Settings + 100 channel list
│   └── logger.py            # Structured logging
├── tests/
│   └── test_pipeline.py     # 16 unit tests (all mocked)
├── sample_io/
│   └── examples.json        # Sample request/response pairs
├── server.py                # FastAPI app
├── main.py                  # CLI entry point
├── demo_seed.py             # Seed fake data for testing
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```

---

## Key Design Decisions

### Chunking Strategy
Transcripts split into **45-second windows** using YouTube caption timestamps.
Each chunk stores `start_sec`/`end_sec` so citations link directly to the
exact moment: `youtube.com/watch?v=abc&t=185` → "3:05".

### Why RAG over pagination
ChromaDB HNSW cosine search is O(log n) and handles semantic queries like
*"why is HDFC bullish?"* — a keyword scan would miss this entirely.

### Closed Learning Loop
```
User 👎  →  SQLite  →  FeedbackAgent analyses patterns
         →  OpenRouter generates improved instructions
         →  Written to Hermes skill file (~/.hermes/skills/)
         →  Loaded by ChatAgent on next session
```
Hermes `save_trajectories=True` also logs every conversation as ShareGPT
JSONL for future RL fine-tuning.

### Anti-Hallucination
System prompt hard-codes:
> *"Answer ONLY from the provided context. If the context doesn't contain
> enough information, say 'I don't have enough data from recent videos.'"*

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `OPENROUTER_API_KEY` | required | [openrouter.ai](https://openrouter.ai) free key |
| `APIFY_API_TOKEN` | required | [apify.com](https://apify.com) free token |
| `LLM_MODEL` | `mistralai/mistral-7b-instruct:free` | Any OpenRouter model |
| `CHUNK_SECONDS` | `45` | Transcript window size |
| `RAG_TOP_K` | `8` | Chunks retrieved per query |
| `MAX_YT_VIDEOS` | `100` | Videos to scrape per pipeline run |
| `REFRESH_INTERVAL_HOURS` | `6` | Background scheduler interval |
| `PORT` | `8000` | API server port |

---

## Docker

```bash
cp .env.example .env   # fill in keys
docker compose up      # starts API + seeds data
```

---

## Running Tests

```bash
pytest tests/ -v
# 16 passed  (all mocked — no real API calls needed)
```

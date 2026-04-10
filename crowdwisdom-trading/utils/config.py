"""utils/config.py — settings + channel list."""
from __future__ import annotations
from functools import lru_cache
from pathlib import Path
from typing import List
from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8",
        extra="ignore", populate_by_name=True,
    )
    openrouter_api_key: str = Field("", alias="OPENROUTER_API_KEY")
    llm_model: str = Field("mistralai/mistral-7b-instruct:free", alias="LLM_MODEL")
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    apify_api_token: str = Field("", alias="APIFY_API_TOKEN")
    chroma_persist_dir: str = Field("./chroma_db", alias="CHROMA_PERSIST_DIR")
    chroma_collection_name: str = "crowdwisdom_yt"
    chunk_seconds: int = Field(45, alias="CHUNK_SECONDS")
    rag_top_k: int = Field(8, alias="RAG_TOP_K")
    refresh_interval_hours: int = Field(6, alias="REFRESH_INTERVAL_HOURS")
    max_yt_videos: int = Field(100, alias="MAX_YT_VIDEOS")
    nse_lookback_hours: int = Field(24, alias="NSE_LOOKBACK_HOURS")
    feedback_db_path: str = Field("./feedback.db", alias="FEEDBACK_DB_PATH")
    trajectory_file: str = Field("./trajectory_samples.jsonl", alias="TRAJECTORY_FILE")
    host: str = Field("0.0.0.0", alias="HOST")
    port: int = Field(8000, alias="PORT")
    log_level: str = Field("INFO", alias="LOG_LEVEL")

@lru_cache()
def get_settings() -> Settings:
    return Settings()

INDIAN_TRADING_CHANNELS: List[str] = [
    "Zerodha Varsity","CA Rachana Phadke Ranade","Pranjal Kamra","Ankur Warikoo",
    "Nitin Bhatia","FinnovationZ","Elearnmarkets","Trading Chanakya","Booming Bulls",
    "Pushkar Raj Thakur","Trade with trend","P R Sundar","Subhasish Pani",
    "Vivek Bajaj StockEdge","Sunil Minglani","Nifty Trading Academy","Trading Fuel",
    "Saurabh Bhatia","Neeraj Joshi Ambition CA","Options Trading by CA Himanshu Dhanuka",
    "Technical Analysis by Shashibhushan","Shabbir Bhimani","Kunal Saraogi Rally Point",
    "Manish Taneja","MarketGurukul","Jagmohan Garg Charts","Heikin Ashi Trader India",
    "Nifty Profit","The Chart School India","Aryaamoney","Options Guru",
    "Nagpur Options Trader","Option Wizard","Banknifty Option tips","Power of Stocks",
    "YuvrajSingh Options","Alpha Ideas India","Option Chain Analysis","Theta Gainers",
    "Delta Trading","Amey Kulkarni Chai Wala Stocks","Soic Finance",
    "Radhakishan Damani insights","Jain Matrix Investments","Vijay Kedia talks",
    "Basant Maheshwari interviews","Stock Market Hindi","The Honest Finance",
    "Shankar Nath","Investyadnya","Smallcap Master","Hidden Gems Advisor",
    "Multibagger India","Deepak Shenoy Capital Mind","Equity99","StockAxis",
    "Profitmart","IND Money","Market ka baap","Roots and Routes",
    "Arun Singhal Intraday","Scalp Lab","5paisa Official","Groww","Angel One",
    "Motilal Oswal","Kotak Securities","Sharekhan","HDFC Securities","ICICIdirect",
    "CNBC TV18","ET Now Markets","Bloomberg Quint Markets","The Economic Times",
    "Moneycontrol","Zee Business","NDTV Profit","India Today Business",
    "Business Standard","LiveMint","Nikhil Kamath YT","Varun Malhotra Fin",
    "CA Sarthak Ahuja","Wealth Clinic","FinShiksha","Paisa Vaisa","Moneymindz",
    "FinFlix","CA Manish Pareek","InvestorPoint","SEBI registered RA",
    "Vivek Gangwani Research","Technical Guruji Finance","Prateek Singh LearnApp",
    "MarketSmith India","Trendlyne","Tickertape India","Screener.in Channel",
    "Market Realist India","StocksNTrades",
]

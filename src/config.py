"""
Configuration management for Reddit Trends Analyzer.
"""

import os
from pathlib import Path
from pydantic import BaseModel, Field, field_validator
from dotenv import load_dotenv


# Load environment variables from .env file
env_path = Path(__file__).parent.parent / ".env"
load_dotenv(dotenv_path=env_path)


class Config(BaseModel):
    """Application configuration."""
    
    # OpenAI settings
    OPENAI_API_KEY: str
    OPENAI_MODEL: str = "gpt-4o-mini"
    
    # Time window
    TIME_WINDOW_DAYS: int = 30
    
    # Reddit API limits
    MAX_SUBREDDITS: int = 5
    MAX_POSTS_PER_SUB: int = 100
    TOP_COMMENTS_PER_POST: int = 5
    
    # Reddit endpoints
    REDDIT_BASE: str = "https://www.reddit.com"
    USER_AGENT: str = "GenesisTrendsAnalyzer/1.0 (by u/genesis_growth)"
    
    # Rate limiting
    REQUEST_DELAY_SEC: float = 2.5  # Baseline delay (resets after success)
    MAX_RETRY_DELAY_SEC: float = 60.0  # Max delay after exponential backoff
    
    # HTTP settings
    HTTP_TIMEOUT_SEC: float = 20.0
    MAX_RETRIES: int = 3
    
    # Comment fetching limits (to avoid rate limiting)
    MAX_POSTS_FOR_COMMENTS: int = 200  # Only fetch comments for top 200 posts
    
    @field_validator("OPENAI_API_KEY")
    @classmethod
    def validate_api_key(cls, v: str) -> str:
        """Ensure OpenAI API key is set."""
        if not v or v == "your_openai_api_key_here":
            raise ValueError(
                "OPENAI_API_KEY must be set in environment variables or .env file"
            )
        return v
    
    @classmethod
    def from_env(cls, **overrides) -> "Config":
        """Create config from environment variables with optional overrides."""
        config_data = {
            "OPENAI_API_KEY": os.getenv("OPENAI_API_KEY", ""),
        }
        config_data.update(overrides)
        return cls(**config_data)

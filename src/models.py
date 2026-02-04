"""
Pydantic data models for Reddit Trends Analyzer.
"""

from pydantic import BaseModel, Field


class SubredditCandidate(BaseModel):
    """Candidate subreddit for analysis."""
    
    name: str
    title: str | None = None
    description: str | None = None
    subscribers: int | None = None
    sample_post_titles: list[str] = Field(default_factory=list)
    activity_posts_in_window: int = 0
    activity_avg_score: float = 0.0
    activity_avg_comments: float = 0.0
    relevance_score: float = 0.0
    activity_score: float = 0.0
    total_score: float = 0.0
    rationale: str = ""


class Post(BaseModel):
    """Reddit post model."""
    
    id: str
    subreddit: str
    title: str
    selftext: str = ""
    score: int = 0
    num_comments: int = 0
    created_utc: float
    permalink: str


class Comment(BaseModel):
    """Reddit comment model."""
    
    id: str
    post_id: str
    body: str
    score: int = 0
    created_utc: float


class Theme(BaseModel):
    """Audience problem/theme identified from posts."""
    
    id: int = Field(..., ge=1, le=10)
    name: str
    description: str
    keywords: list[str]


class Trend(BaseModel):
    """Ranked trend based on theme analysis."""
    
    theme_id: int
    theme_name: str
    post_count: int
    total_upvotes: int
    total_comments: int
    trend_score: int
    example_links: list[str]

"""
Reddit API client using public JSON endpoints.
Implements adaptive rate limiting and retry logic.
"""

import time
import logging
from typing import Any
import requests

from .config import Config


logger = logging.getLogger("reddit_trends")


class RedditClient:
    """Client for Reddit public JSON API with rate limiting."""
    
    def __init__(self, config: Config):
        """
        Initialize Reddit client.
        
        Args:
            config: Application configuration
        """
        self.config = config
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": config.USER_AGENT})
        self.current_delay = config.REQUEST_DELAY_SEC
        
    def _get_json(self, url: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        """
        Make HTTP GET request with rate limiting and retry logic.
        
        Uses adaptive rate limiting:
        - Starts at REQUEST_DELAY_SEC (2.5s)
        - On 429/503 errors: multiplies delay by 2
        - Max delay: MAX_RETRY_DELAY_SEC (60s)
        - Retries up to MAX_RETRIES times
        
        Args:
            url: URL to request
            params: Optional query parameters
            
        Returns:
            Parsed JSON response
            
        Raises:
            requests.HTTPError: On HTTP errors after retries
        """
        params = params or {}
        
        for retry in range(self.config.MAX_RETRIES):
            # Rate limiting delay
            time.sleep(self.current_delay)
            
            try:
                logger.debug(f"→ GET {url} (delay: {self.current_delay:.2f}s, retry: {retry + 1}/{self.config.MAX_RETRIES})")
                response = self.session.get(
                    url,
                    params=params,
                    timeout=self.config.HTTP_TIMEOUT_SEC
                )
                
                # Handle rate limiting
                if response.status_code in (429, 503):
                    # Adaptive backoff: multiply delay by 2
                    self.current_delay = min(
                        self.current_delay * 2,
                        self.config.MAX_RETRY_DELAY_SEC
                    )
                    logger.warning(
                        f"Rate limited (HTTP {response.status_code}), "
                        f"retry {retry + 1}/{self.config.MAX_RETRIES}, "
                        f"new delay: {self.current_delay:.2f}s"
                    )
                    
                    if retry < self.config.MAX_RETRIES - 1:
                        # Exponential backoff for retry
                        time.sleep(2 ** retry)
                        continue
                
                response.raise_for_status()
                
                # Success - reset delay back to baseline
                if self.current_delay > self.config.REQUEST_DELAY_SEC:
                    logger.info(f"✓ Success! Resetting delay from {self.current_delay:.2f}s to {self.config.REQUEST_DELAY_SEC:.2f}s")
                self.current_delay = self.config.REQUEST_DELAY_SEC
                
                return response.json()
                
            except requests.Timeout:
                logger.warning(f"Request timeout, retry {retry + 1}/{self.config.MAX_RETRIES}")
                if retry < self.config.MAX_RETRIES - 1:
                    time.sleep(2 ** retry)
                    continue
                raise
                
            except requests.RequestException as e:
                logger.error(f"Request error: {e}")
                if retry < self.config.MAX_RETRIES - 1:
                    time.sleep(2 ** retry)
                    continue
                raise
        
        raise requests.HTTPError(f"Failed after {self.config.MAX_RETRIES} retries")
    
    def search_subreddits(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        """
        Search for subreddits by query.
        
        Args:
            query: Search term
            limit: Maximum results to return
            
        Returns:
            List of subreddit data dictionaries
        """
        url = f"{self.config.REDDIT_BASE}/subreddits/search.json"
        params = {
            "q": query,
            "limit": limit,
            "sort": "relevance"
        }
        
        try:
            data = self._get_json(url, params)
            children = data.get("data", {}).get("children", [])
            return [child.get("data", {}) for child in children]
        except Exception as e:
            logger.error(f"Error searching subreddits for '{query}': {e}")
            return []
    
    def get_top_posts(
        self, 
        subreddit: str, 
        time_filter: str = "month",
        limit: int = 100
    ) -> list[dict[str, Any]]:
        """
        Get top posts from a subreddit.
        
        Args:
            subreddit: Subreddit name
            time_filter: Time period (hour, day, week, month, year, all)
            limit: Maximum posts to return
            
        Returns:
            List of post data dictionaries
        """
        url = f"{self.config.REDDIT_BASE}/r/{subreddit}/top.json"
        params = {
            "t": time_filter,
            "limit": limit
        }
        
        try:
            data = self._get_json(url, params)
            children = data.get("data", {}).get("children", [])
            return [child.get("data", {}) for child in children]
        except Exception as e:
            logger.error(f"Error fetching top posts from r/{subreddit}: {e}")
            return []
    
    def get_new_posts(self, subreddit: str, limit: int = 50) -> list[dict[str, Any]]:
        """
        Get new posts from a subreddit.
        
        Args:
            subreddit: Subreddit name
            limit: Maximum posts to return
            
        Returns:
            List of post data dictionaries
        """
        url = f"{self.config.REDDIT_BASE}/r/{subreddit}/new.json"
        params = {"limit": limit}
        
        try:
            data = self._get_json(url, params)
            children = data.get("data", {}).get("children", [])
            return [child.get("data", {}) for child in children]
        except Exception as e:
            logger.error(f"Error fetching new posts from r/{subreddit}: {e}")
            return []
    
    def get_comments(
        self, 
        subreddit: str, 
        post_id: str,
        limit: int = 100
    ) -> list[dict[str, Any]]:
        """
        Get comments for a post.
        
        Args:
            subreddit: Subreddit name
            post_id: Post ID
            limit: Maximum comments to return
            
        Returns:
            List of comment data dictionaries (flattened)
        """
        url = f"{self.config.REDDIT_BASE}/r/{subreddit}/comments/{post_id}.json"
        params = {"limit": limit}
        
        try:
            data = self._get_json(url, params)
            
            # Reddit returns [post_listing, comments_listing]
            if not isinstance(data, list) or len(data) < 2:
                return []
            
            comments_listing = data[1]
            children = comments_listing.get("data", {}).get("children", [])
            
            # Flatten and filter only comments (not "more" objects)
            comments = []
            for child in children:
                child_data = child.get("data", {})
                kind = child.get("kind", "")
                
                if kind == "t1":  # t1 = comment
                    comments.append(child_data)
            
            return comments
            
        except Exception as e:
            logger.error(f"Error fetching comments for post {post_id}: {e}")
            return []

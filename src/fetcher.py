"""
Content fetching: posts and comments from selected subreddits.
"""

import time
import logging

from .config import Config
from .reddit_client import RedditClient
from .models import Post, Comment


logger = logging.getLogger("reddit_trends")


def fetch_posts(
    subreddits: list[str],
    days: int,
    config: Config
) -> list[Post]:
    """
    Fetch top posts from selected subreddits within time window.
    
    Args:
        subreddits: List of subreddit names
        days: Time window in days
        config: Application configuration
        
    Returns:
        List of posts (up to MAX_POSTS_PER_SUB per subreddit)
    """
    logger.info(f"Fetching posts from {len(subreddits)} subreddits (max {config.MAX_POSTS_PER_SUB} per sub)")
    
    reddit_client = RedditClient(config)
    cutoff_time = time.time() - (days * 24 * 60 * 60)
    all_posts: list[Post] = []
    
    for subreddit in subreddits:
        logger.info(f"Fetching posts from r/{subreddit}")
        
        try:
            # Get top posts for the month
            raw_posts = reddit_client.get_top_posts(
                subreddit,
                time_filter="month",
                limit=config.MAX_POSTS_PER_SUB
            )
            
            # Filter by time window and convert to Post model
            posts_in_window = []
            for raw_post in raw_posts:
                created_utc = raw_post.get("created_utc", 0)
                
                if created_utc < cutoff_time:
                    continue
                
                # Build full permalink
                permalink = raw_post.get("permalink", "")
                if permalink and not permalink.startswith("http"):
                    permalink = f"{config.REDDIT_BASE}{permalink}"
                
                post = Post(
                    id=raw_post.get("id", ""),
                    subreddit=subreddit,
                    title=raw_post.get("title", ""),
                    selftext=raw_post.get("selftext", ""),
                    score=raw_post.get("score", 0),
                    num_comments=raw_post.get("num_comments", 0),
                    created_utc=created_utc,
                    permalink=permalink
                )
                posts_in_window.append(post)
            
            # Trim to max posts per sub
            posts_in_window = posts_in_window[:config.MAX_POSTS_PER_SUB]
            all_posts.extend(posts_in_window)
            
            logger.info(
                f"Fetched {len(posts_in_window)} posts from r/{subreddit} "
                f"(within {days} days)"
            )
            
        except Exception as e:
            logger.error(f"Error fetching posts from r/{subreddit}: {e}", exc_info=True)
            # Continue with other subreddits
            continue
    
    logger.info(f"Total posts fetched: {len(all_posts)}")
    return all_posts


def fetch_comments(
    posts: list[Post],
    config: Config
) -> dict[str, list[Comment]]:
    """
    Fetch top comments for each post by engagement.
    
    Args:
        posts: List of posts
        config: Application configuration
        
    Returns:
        Dictionary mapping post_id to list of top comments
    """
    # Limit to top posts by score to avoid rate limiting
    posts_to_process = posts
    if len(posts) > config.MAX_POSTS_FOR_COMMENTS:
        logger.info(f"Limiting comment fetching to top {config.MAX_POSTS_FOR_COMMENTS} posts (by score)")
        posts_to_process = sorted(posts, key=lambda p: p.score, reverse=True)[:config.MAX_POSTS_FOR_COMMENTS]
    
    logger.info(f"Fetching top {config.TOP_COMMENTS_PER_POST} comments for {len(posts_to_process)} posts")
    
    reddit_client = RedditClient(config)
    post_comments: dict[str, list[Comment]] = {}
    
    # Initialize empty comments for posts we're skipping
    for post in posts:
        if post not in posts_to_process:
            post_comments[post.id] = []
    
    # Track rate limit failures
    rate_limit_failures = 0
    max_consecutive_failures = 5
    
    for i, post in enumerate(posts_to_process, 1):
        logger.info(
            f"[{i}/{len(posts_to_process)}] Fetching comments for post {post.id} "
            f"(r/{post.subreddit}, score: {post.score}, comments: {post.num_comments})"
        )
        
        try:
            raw_comments = reddit_client.get_comments(
                post.subreddit,
                post.id,
                limit=100
            )
            
            # Filter spam/garbage
            valid_comments = []
            for raw_comment in raw_comments:
                body = raw_comment.get("body", "")
                
                # Skip deleted/removed
                if body in ["[deleted]", "[removed]"]:
                    continue
                
                # Skip too short
                if len(body) < 20:
                    continue
                
                # Skip if contains URLs (spam indicator)
                if "http://" in body or "https://" in body:
                    continue
                
                comment = Comment(
                    id=raw_comment.get("id", ""),
                    post_id=post.id,
                    body=body,
                    score=raw_comment.get("score", 0),
                    created_utc=raw_comment.get("created_utc", 0)
                )
                valid_comments.append(comment)
            
            # Sort by score (engagement) and take top N
            valid_comments.sort(key=lambda c: c.score, reverse=True)
            top_comments = valid_comments[:config.TOP_COMMENTS_PER_POST]
            
            logger.info(
                f"✓ Post {post.id}: fetched {len(top_comments)} comments "
                f"(from {len(raw_comments)} raw, {len(valid_comments)} valid)"
            )
            
            # Reset failure counter on success
            rate_limit_failures = 0
            
        except Exception as e:
            error_msg = str(e)
            
            # Check if it's a rate limit error
            if "429" in error_msg or "Too Many Requests" in error_msg:
                rate_limit_failures += 1
                logger.error(
                    f"✗ Rate limit error for post {post.id} "
                    f"({rate_limit_failures}/{max_consecutive_failures} consecutive failures) "
                    f"- Current delay: {reddit_client.current_delay:.1f}s"
                )
                
                # If too many consecutive rate limit failures, stop fetching comments
                if rate_limit_failures >= max_consecutive_failures:
                    logger.error(
                        f"⚠️  TOO MANY RATE LIMIT ERRORS ({rate_limit_failures})! "
                        f"Stopping comment fetching. Processed {i}/{len(posts_to_process)} posts. "
                        f"Remaining {len(posts_to_process) - i} posts will have no comments."
                    )
                    # Assign empty comments to remaining posts
                    for remaining_post in posts_to_process[i:]:
                        post_comments[remaining_post.id] = []
                    break
            else:
                logger.error(f"✗ Error fetching comments for post {post.id}: {e}")
                rate_limit_failures = 0
            
            post_comments[post.id] = []
            # Continue with other posts
            continue
    
    total_comments = sum(len(comments) for comments in post_comments.values())
    logger.info(f"Total comments fetched: {total_comments}")
    
    return post_comments

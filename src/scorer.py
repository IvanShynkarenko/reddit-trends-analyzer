"""
Trend scoring logic based on TrendScore formula.
"""

import logging
from collections import defaultdict

from .models import Post, Theme, Trend


logger = logging.getLogger("reddit_trends")


def score_trends(
    posts: list[Post],
    post_to_theme: dict[str, int],
    themes: list[Theme]
) -> list[Trend]:
    """
    Calculate trend scores using formula: TrendScore = posts × upvotes × comments
    
    Args:
        posts: All posts
        post_to_theme: Mapping from post_id to theme_id
        themes: List of themes
        
    Returns:
        List of trends sorted by score (descending)
    """
    logger.info("Calculating trend scores")
    
    # Group posts by theme
    theme_data: dict[int, dict] = defaultdict(lambda: {
        "posts": [],
        "total_upvotes": 0,
        "total_comments": 0
    })
    
    for post in posts:
        theme_id = post_to_theme.get(post.id)
        
        if theme_id is None:
            logger.warning(f"Post {post.id} not classified, skipping")
            continue
        
        if not (1 <= theme_id <= 10):
            logger.warning(f"Invalid theme_id {theme_id} for post {post.id}, skipping")
            continue
        
        theme_data[theme_id]["posts"].append(post)
        theme_data[theme_id]["total_upvotes"] += post.score
        theme_data[theme_id]["total_comments"] += post.num_comments
    
    # Build trends
    trends: list[Trend] = []
    
    for theme in themes:
        data = theme_data[theme.id]
        post_count = len(data["posts"])
        total_upvotes = data["total_upvotes"]
        total_comments = data["total_comments"]
        
        # TrendScore = posts × upvotes × comments
        trend_score = post_count * total_upvotes * total_comments
        
        # Extract example links (2-3 top posts)
        example_posts = sorted(
            data["posts"],
            key=lambda p: p.score,
            reverse=True
        )[:3]
        example_links = [p.permalink for p in example_posts if p.permalink][:3]
        
        trend = Trend(
            theme_id=theme.id,
            theme_name=theme.name,
            post_count=post_count,
            total_upvotes=total_upvotes,
            total_comments=total_comments,
            trend_score=trend_score,
            example_links=example_links
        )
        trends.append(trend)
        
        logger.info(
            f"Theme {theme.id} ({theme.name}): "
            f"{post_count} posts, {total_upvotes} upvotes, "
            f"{total_comments} comments → score: {trend_score:,}"
        )
    
    # Sort by trend score (descending)
    trends.sort(key=lambda t: t.trend_score, reverse=True)
    
    logger.info(f"Generated {len(trends)} trends")
    return trends

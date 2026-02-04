"""
Theme generation and post classification using OpenAI.
"""

import json
import logging
from openai import OpenAI

from .config import Config
from .models import Post, Comment, Theme
from .utils import truncate_text


logger = logging.getLogger("reddit_trends")


def prepare_sample_for_themes(posts: list[Post]) -> list[Post]:
    """
    Select representative sample of posts for theme generation.
    
    Args:
        posts: All fetched posts
        
    Returns:
        Sample of ~50 posts (top 10 per subreddit)
    """
    logger.info("Preparing representative sample for theme generation")
    
    # Group by subreddit
    by_subreddit: dict[str, list[Post]] = {}
    for post in posts:
        if post.subreddit not in by_subreddit:
            by_subreddit[post.subreddit] = []
        by_subreddit[post.subreddit].append(post)
    
    # Take top 10 from each subreddit
    sample: list[Post] = []
    for subreddit, sub_posts in by_subreddit.items():
        # Sort by score
        sub_posts.sort(key=lambda p: p.score, reverse=True)
        sample.extend(sub_posts[:10])
    
    logger.info(f"Selected {len(sample)} posts for theme generation")
    return sample


def generate_themes(
    posts: list[Post], 
    post_comments: dict[str, list[Comment]], 
    niche: str, 
    config: Config
) -> list[Theme]:
    """
    Generate exactly 10 themes using OpenAI based on post sample and comments.
    
    Args:
        posts: Sample of posts
        post_comments: Dictionary mapping post_id to list of top comments
        niche: Original niche
        config: Application configuration
        
    Returns:
        List of 10 themes
    """
    logger.info("Generating 10 themes using OpenAI (analyzing posts + comments)")
    
    # Prepare sample data
    sample = prepare_sample_for_themes(posts)
    
    # Format posts with comments for prompt
    posts_text = []
    for i, post in enumerate(sample[:50], 1):  # Limit to 50 for token efficiency
        text = f"{i}. {post.title}"
        if post.selftext:
            text += f" — {truncate_text(post.selftext, 200)}"
        
        # Add top comments for context
        comments = post_comments.get(post.id, [])
        if comments:
            # Take top 3 comments by score
            top_comments = sorted(comments, key=lambda c: c.score, reverse=True)[:3]
            comments_text = " | ".join([
                truncate_text(c.body, 120) 
                for c in top_comments
            ])
            if comments_text:
                text += f"\n   Comments: {comments_text}"
        
        posts_text.append(text)
    
    posts_formatted = "\n".join(posts_text)
    
    prompt = f"""Analyze these Reddit posts and their top comments from the "{niche}" niche and identify EXACTLY 10 audience problems/themes.

Posts with comments:
{posts_formatted}

Generate EXACTLY 10 themes that represent the main topics, problems, or interests discussed by users in both posts and comments.

Output ONLY valid JSON in this exact format:
{{
  "themes": [
    {{
      "id": 1,
      "name": "Theme Name",
      "description": "Brief description of what this theme represents",
      "keywords": ["keyword1", "keyword2", "keyword3"]
    }},
    ...
  ]
}}

Requirements:
- EXACTLY 10 themes (id: 1-10)
- Each theme must have: id, name, description, keywords (3-5 keywords)
- Themes should be distinct and cover different aspects
- Names should be concise (2-5 words)"""

    client = OpenAI(api_key=config.OPENAI_API_KEY)
    
    try:
        response = client.chat.completions.create(
            model=config.OPENAI_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            response_format={"type": "json_object"}
        )
        
        result = json.loads(response.choices[0].message.content)
        themes_data = result.get("themes", [])
        
        # Validate and parse
        themes = []
        for theme_data in themes_data:
            try:
                theme = Theme(**theme_data)
                themes.append(theme)
            except Exception as e:
                logger.warning(f"Invalid theme data: {e}")
        
        # Ensure exactly 10 themes
        if len(themes) != 10:
            logger.warning(f"Expected 10 themes, got {len(themes)}")
            # Pad or trim
            while len(themes) < 10:
                themes.append(Theme(
                    id=len(themes) + 1,
                    name=f"Theme {len(themes) + 1}",
                    description="Additional theme",
                    keywords=[]
                ))
            themes = themes[:10]
        
        logger.info(f"Generated {len(themes)} themes")
        for theme in themes:
            logger.info(f"  Theme {theme.id}: {theme.name}")
        
        return themes
        
    except Exception as e:
        logger.error(f"Error generating themes: {e}", exc_info=True)
        # Return empty themes as fallback
        return [
            Theme(
                id=i,
                name=f"Theme {i}",
                description=f"Theme {i}",
                keywords=[]
            )
            for i in range(1, 11)
        ]


def classify_posts(
    posts: list[Post],
    post_comments: dict[str, list[Comment]],
    themes: list[Theme],
    config: Config,
    batch_size: int = 50
) -> dict[str, int]:
    """
    Classify all posts into themes using OpenAI, considering both posts and comments.
    
    Args:
        posts: All posts to classify
        post_comments: Dictionary mapping post_id to list of top comments
        themes: Generated themes
        config: Application configuration
        batch_size: Number of posts per batch
        
    Returns:
        Dictionary mapping post_id to theme_id
    """
    logger.info(f"Classifying {len(posts)} posts into themes (batch size: {batch_size})")
    
    client = OpenAI(api_key=config.OPENAI_API_KEY)
    post_to_theme: dict[str, int] = {}
    
    # Prepare themes description
    themes_text = "\n".join([
        f"{theme.id}. {theme.name}: {theme.description}"
        for theme in themes
    ])
    
    # Process in batches
    for batch_start in range(0, len(posts), batch_size):
        batch_end = min(batch_start + batch_size, len(posts))
        batch = posts[batch_start:batch_end]
        
        logger.info(f"Classifying batch {batch_start // batch_size + 1} ({len(batch)} posts)")
        
        # Format posts with comments for batch
        posts_text = []
        for post in batch:
            text = f'"{post.id}": {post.title}'
            if post.selftext:
                text += f" — {truncate_text(post.selftext, 150)}"
            
            # Add top comments for better classification
            comments = post_comments.get(post.id, [])
            if comments:
                top_comments = sorted(comments, key=lambda c: c.score, reverse=True)[:2]
                comments_text = " | ".join([
                    truncate_text(c.body, 80) 
                    for c in top_comments
                ])
                if comments_text:
                    text += f" [Comments: {comments_text}]"
            
            posts_text.append(text)
        
        posts_formatted = "\n".join(posts_text)
        
        prompt = f"""Classify each post into one of these themes:

Themes:
{themes_text}

Posts:
{posts_formatted}

For each post, assign the most relevant theme ID (1-10).

Output ONLY valid JSON in this exact format:
{{
  "classifications": {{
    "post_id_1": 3,
    "post_id_2": 7,
    ...
  }}
}}"""

        try:
            response = client.chat.completions.create(
                model=config.OPENAI_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0,
                response_format={"type": "json_object"}
            )
            
            result = json.loads(response.choices[0].message.content)
            classifications = result.get("classifications", {})
            
            # Validate theme IDs
            for post_id, theme_id in classifications.items():
                if isinstance(theme_id, int) and 1 <= theme_id <= 10:
                    post_to_theme[post_id] = theme_id
                else:
                    logger.warning(f"Invalid theme_id {theme_id} for post {post_id}, defaulting to 1")
                    post_to_theme[post_id] = 1
            
        except Exception as e:
            logger.error(f"Error classifying batch: {e}", exc_info=True)
            # Assign default theme to failed batch
            for post in batch:
                if post.id not in post_to_theme:
                    post_to_theme[post.id] = 1
    
    logger.info(f"Classified {len(post_to_theme)} posts")
    
    # Log theme distribution
    theme_counts = {}
    for theme_id in post_to_theme.values():
        theme_counts[theme_id] = theme_counts.get(theme_id, 0) + 1
    
    logger.info("Theme distribution:")
    for theme_id in sorted(theme_counts.keys()):
        count = theme_counts[theme_id]
        theme_name = next((t.name for t in themes if t.id == theme_id), "Unknown")
        logger.info(f"  Theme {theme_id} ({theme_name}): {count} posts")
    
    return post_to_theme

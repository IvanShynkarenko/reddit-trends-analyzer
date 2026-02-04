"""
Subreddit discovery logic with OpenAI-powered search term generation
and deterministic relevance/activity scoring.
"""

import json
import time
import logging
from openai import OpenAI

from .config import Config
from .reddit_client import RedditClient
from .models import SubredditCandidate
from .utils import normalize_text


logger = logging.getLogger("reddit_trends")


# Universal filter list - subreddits to exclude
UNIVERSAL_EXCLUDES = {
    "askreddit", "iama", "todayilearned", "til", "explainlikeimfive", "eli5",
    "subredditdrama", "hobbydrama", "justunsubbed", "unpopularopinion",
    "amitheasshole", "aita", "relationship_advice", "relationships",
    "nostupidquestions", "tooafraidtoask", "outoftheloop",
    "all", "popular", "reddit", "subreddit", "announcements"
}


def generate_search_terms(niche: str, config: Config) -> list[str]:
    """
    Generate search terms for discovering relevant subreddits using OpenAI.
    
    Args:
        niche: The niche/topic to analyze
        config: Application configuration
        
    Returns:
        List of search terms
    """
    logger.info(f"Generating search terms for niche: '{niche}'")
    
    client = OpenAI(api_key=config.OPENAI_API_KEY)
    
    prompt = f"""Generate 8-12 diverse search terms to find relevant subreddits about: {niche}

Include:
- Direct keywords
- Related communities
- Adjacent topics
- Common abbreviations or slang
- Platform/app names if applicable

Output ONLY valid JSON in this exact format:
{{"search_terms": ["term1", "term2", "term3", ...]}}"""

    try:
        response = client.chat.completions.create(
            model=config.OPENAI_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.4,
            response_format={"type": "json_object"}
        )
        
        result = json.loads(response.choices[0].message.content)
        search_terms = result.get("search_terms", [])
        
        logger.info(f"Generated {len(search_terms)} search terms: {search_terms}")
        return search_terms
        
    except Exception as e:
        logger.error(f"Error generating search terms: {e}")
        # Fallback to simple terms
        return [niche, niche.lower(), niche.replace(" ", "")]


def collect_candidates(
    search_terms: list[str],
    niche: str,
    reddit_client: RedditClient,
    config: Config
) -> list[SubredditCandidate]:
    """
    Collect candidate subreddits using search terms.
    
    Args:
        search_terms: Search terms from OpenAI
        niche: Original niche for filtering
        reddit_client: Reddit API client
        config: Application configuration
        
    Returns:
        List of candidate subreddits (deduplicated)
    """
    logger.info(f"Collecting candidate subreddits from {len(search_terms)} search terms")
    
    candidates_dict: dict[str, SubredditCandidate] = {}
    
    for term in search_terms:
        logger.info(f"Searching for: '{term}'")
        results = reddit_client.search_subreddits(term, limit=8)
        
        for result in results:
            name = result.get("display_name", "").lower()
            
            if not name:
                continue
            
            # Universal filters
            if name in UNIVERSAL_EXCLUDES:
                continue
            
            # Exclude generic reddit/subreddit names unless niche is about reddit
            if ("reddit" in name or "subreddit" in name) and "reddit" not in niche.lower():
                continue
            
            # Minimum subscriber threshold
            subscribers = result.get("subscribers")
            if subscribers is not None and subscribers < 5000:
                continue
            
            # Add to candidates
            if name not in candidates_dict:
                candidates_dict[name] = SubredditCandidate(
                    name=result.get("display_name", name),
                    title=result.get("title"),
                    description=result.get("public_description"),
                    subscribers=subscribers
                )
    
    candidates = list(candidates_dict.values())
    logger.info(f"Collected {len(candidates)} unique candidates after filtering")
    
    return candidates


def compute_activity_scores(
    candidates: list[SubredditCandidate],
    days: int,
    reddit_client: RedditClient
) -> None:
    """
    Compute activity metrics for each candidate by sampling recent posts.
    Modifies candidates in place.
    
    Args:
        candidates: List of subreddit candidates
        days: Time window in days
        reddit_client: Reddit API client
    """
    logger.info(f"Computing activity scores for {len(candidates)} candidates")
    
    cutoff_time = time.time() - (days * 24 * 60 * 60)
    
    for candidate in candidates:
        logger.info(f"Sampling activity for r/{candidate.name}")
        
        try:
            posts = reddit_client.get_new_posts(candidate.name, limit=50)
            
            # Filter by time window
            recent_posts = [
                p for p in posts
                if p.get("created_utc", 0) >= cutoff_time
            ]
            
            if not recent_posts:
                candidate.activity_posts_in_window = 0
                candidate.activity_avg_score = 0.0
                candidate.activity_avg_comments = 0.0
                continue
            
            # Compute metrics
            candidate.activity_posts_in_window = len(recent_posts)
            candidate.activity_avg_score = sum(p.get("score", 0) for p in recent_posts) / len(recent_posts)
            candidate.activity_avg_comments = sum(p.get("num_comments", 0) for p in recent_posts) / len(recent_posts)
            
            # Store sample titles (top 5 by score)
            sorted_posts = sorted(recent_posts, key=lambda p: p.get("score", 0), reverse=True)
            candidate.sample_post_titles = [
                p.get("title", "") for p in sorted_posts[:5]
            ]
            
            logger.info(
                f"r/{candidate.name}: {candidate.activity_posts_in_window} posts, "
                f"avg score: {candidate.activity_avg_score:.1f}, "
                f"avg comments: {candidate.activity_avg_comments:.1f}"
            )
            
        except Exception as e:
            logger.warning(f"Error sampling r/{candidate.name}: {e}")
            candidate.activity_posts_in_window = 0


def compute_relevance_score(
    candidate: SubredditCandidate,
    niche: str,
    search_terms: list[str]
) -> float:
    """
    Compute deterministic relevance score based on keyword matching.
    
    Args:
        candidate: Subreddit candidate
        niche: Original niche
        search_terms: Generated search terms
        
    Returns:
        Relevance score (0-1)
    """
    # Normalize texts
    niche_normalized = normalize_text(niche)
    niche_tokens = list(niche_normalized.split())  # Keep as list for order
    
    # Combine all searchable text
    searchable = " ".join(filter(None, [
        candidate.name,
        candidate.title or "",
        candidate.description or ""
    ]))
    searchable_normalized = normalize_text(searchable)
    searchable_tokens = set(searchable_normalized.split())
    searchable_text = searchable_normalized  # Full text for substring matching
    
    # Count exact token matches
    niche_exact_matches = len(set(niche_tokens) & searchable_tokens)
    
    # Count partial token matches (token appears as substring in searchable text)
    niche_partial_matches = 0
    for token in niche_tokens:
        if len(token) >= 3:  # Only check tokens with 3+ chars
            if token in searchable_text:
                niche_partial_matches += 1
    
    # Use the better of exact or partial matches (don't double count)
    niche_matches = max(niche_exact_matches, niche_partial_matches)
    
    # Check search term matches (both exact and partial)
    search_exact_matches = 0
    search_partial_matches = 0
    
    for term in search_terms:
        term_normalized = normalize_text(term)
        # Exact match (term as whole in searchable text)
        if term_normalized in searchable_text:
            search_exact_matches += 1
        # Partial match (key tokens from term in searchable text)
        else:
            term_tokens = term_normalized.split()
            matched_tokens = sum(1 for t in term_tokens if len(t) >= 3 and t in searchable_text)
            if matched_tokens >= len(term_tokens) * 0.5:  # At least 50% of tokens match
                search_partial_matches += 1
    
    search_matches = search_exact_matches + search_partial_matches * 0.5
    
    # Improved scoring formula
    # Base score: matches relative to expected matches (not total tokens)
    max_possible_matches = len(niche_tokens) + len(search_terms)
    if max_possible_matches == 0:
        return 0.0
    
    # Weight: niche matches are more important (2x), search terms are 1x
    weighted_matches = niche_matches * 2.0 + search_matches
    
    # Normalize: divide by max possible weighted matches, with smaller smoothing
    max_weighted = len(niche_tokens) * 2.0 + len(search_terms)
    base_score = weighted_matches / (max_weighted + 2)  # Smaller smoothing (2 instead of 5)
    
    # Bonus for exact phrase matches in title/description
    bonus = 0.0
    niche_lower = niche.lower()
    if candidate.title and niche_lower in candidate.title.lower():
        bonus += 0.3  # Increased from 0.2
    if candidate.description and niche_lower in candidate.description.lower():
        bonus += 0.2  # Increased from 0.1
    
    # Bonus for key token matches in name (most important)
    key_tokens = [t for t in niche_tokens if len(t) >= 4]  # Important tokens (4+ chars)
    if key_tokens:
        name_normalized = normalize_text(candidate.name)
        key_matches_in_name = sum(1 for t in key_tokens if t in name_normalized)
        if key_matches_in_name > 0:
            bonus += 0.2 * (key_matches_in_name / len(key_tokens))  # Up to 0.2 bonus
    
    # Bonus for high search term match rate
    if len(search_terms) > 0:
        match_rate = search_matches / len(search_terms)
        if match_rate >= 0.5:  # 50%+ of search terms match
            bonus += 0.1 * match_rate
    
    final_score = min(base_score + bonus, 1.0)
    return final_score


def select_top_subreddits(
    niche: str,
    days: int,
    config: Config
) -> list[SubredditCandidate]:
    """
    Discover and select top 5 relevant and active subreddits.
    
    Args:
        niche: The niche/topic to analyze
        days: Time window in days
        config: Application configuration
        
    Returns:
        List of top 5 selected subreddits with rationale
    """
    logger.info(f"Starting subreddit discovery for niche: '{niche}'")
    
    reddit_client = RedditClient(config)
    
    # Step 1: Generate search terms
    search_terms = generate_search_terms(niche, config)
    
    # Step 2: Collect candidates
    candidates = collect_candidates(search_terms, niche, reddit_client, config)
    
    if not candidates:
        logger.error("No candidates found!")
        return []
    
    # Step 3: Compute activity scores
    compute_activity_scores(candidates, days, reddit_client)
    
    # Step 4: Compute relevance and total scores
    for candidate in candidates:
        candidate.relevance_score = compute_relevance_score(candidate, niche, search_terms)
        
        # Activity score
        activity_from_posts = min(candidate.activity_posts_in_window / 30, 1.0)
        activity_from_engagement = min(
            (candidate.activity_avg_score + candidate.activity_avg_comments) / 500,
            0.3
        )
        candidate.activity_score = min(activity_from_posts + activity_from_engagement, 1.0)
        
        # Total score: 75% relevance, 25% activity
        candidate.total_score = 0.75 * candidate.relevance_score + 0.25 * candidate.activity_score
    
    # Step 5: Select top 5
    candidates.sort(key=lambda c: c.total_score, reverse=True)
    selected = candidates[:config.MAX_SUBREDDITS]
    
    # Step 6: Generate rationale
    for candidate in selected:
        sample_titles = ", ".join(candidate.sample_post_titles[:3])
        candidate.rationale = (
            f"{candidate.name}: relevance={candidate.relevance_score:.2f}, "
            f"activity={candidate.activity_score:.2f}, "
            f"posts_in_window={candidate.activity_posts_in_window}, "
            f"avg_score={candidate.activity_avg_score:.1f}, "
            f"avg_comments={candidate.activity_avg_comments:.1f}. "
            f"Sample titles: {sample_titles}"
        )
        logger.info(f"Selected: {candidate.rationale}")
    
    return selected

"""
Reddit Trends Analyzer - Main CLI Entry Point
"""

import argparse
import json
import logging
from pathlib import Path
from datetime import datetime

from .config import Config
from .utils import setup_logging
from .discovery import select_top_subreddits
from .fetcher import fetch_posts, fetch_comments
from .themes import generate_themes, classify_posts
from .scorer import score_trends
from .report import generate_pdf


def main():
    """Main CLI entry point."""
    # Parse arguments
    parser = argparse.ArgumentParser(
        description="Analyze Reddit trends for a specific niche"
    )
    parser.add_argument(
        "--niche",
        type=str,
        required=True,
        help="The niche/topic to analyze (e.g., 'Short Dramas')"
    )
    parser.add_argument(
        "--days",
        type=int,
        default=30,
        help="Time window in days (default: 30)"
    )
    
    args = parser.parse_args()
    
    # Setup output directory
    out_dir = Path(__file__).parent.parent / "out"
    out_dir.mkdir(exist_ok=True)
    
    # Setup logging
    log_file = out_dir / "run.log"
    logger = setup_logging(log_file)
    
    logger.info("=" * 80)
    logger.info("Reddit Trends Analyzer")
    logger.info("=" * 80)
    logger.info(f"Niche: {args.niche}")
    logger.info(f"Time window: {args.days} days")
    logger.info(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 80)
    
    try:
        # Load configuration
        logger.info("Loading configuration...")
        config = Config.from_env(TIME_WINDOW_DAYS=args.days)
        logger.info("Configuration loaded successfully")
        
        # Step 1: Discover subreddits
        logger.info("\n" + "=" * 80)
        logger.info("STEP 1: Subreddit Discovery")
        logger.info("=" * 80)
        selected_subreddits = select_top_subreddits(args.niche, args.days, config)
        
        if not selected_subreddits:
            logger.error("No subreddits found! Exiting.")
            return
        
        logger.info(f"\nSelected {len(selected_subreddits)} subreddits:")
        for sub in selected_subreddits:
            logger.info(f"  - {sub.rationale}")
        
        # Step 2: Fetch posts
        logger.info("\n" + "=" * 80)
        logger.info("STEP 2: Fetching Posts")
        logger.info("=" * 80)
        subreddit_names = [sub.name for sub in selected_subreddits]
        posts = fetch_posts(subreddit_names, args.days, config)
        
        if not posts:
            logger.error("No posts found! Exiting.")
            return
        
        logger.info(f"\nFetched {len(posts)} total posts")
        
        # Step 3: Fetch comments
        logger.info("\n" + "=" * 80)
        logger.info("STEP 3: Fetching Comments")
        logger.info("=" * 80)
        post_comments = fetch_comments(posts, config)
        logger.info(f"\nFetched comments for {len(post_comments)} posts")
        
        # Step 4: Generate themes
        logger.info("\n" + "=" * 80)
        logger.info("STEP 4: Theme Generation")
        logger.info("=" * 80)
        themes = generate_themes(posts, post_comments, args.niche, config)
        logger.info(f"\nGenerated {len(themes)} themes")
        
        # Step 5: Classify posts
        logger.info("\n" + "=" * 80)
        logger.info("STEP 5: Post Classification")
        logger.info("=" * 80)
        post_to_theme = classify_posts(posts, post_comments, themes, config)
        logger.info(f"\nClassified {len(post_to_theme)} posts")
        
        # Step 6: Score trends
        logger.info("\n" + "=" * 80)
        logger.info("STEP 6: Trend Scoring")
        logger.info("=" * 80)
        trends = score_trends(posts, post_to_theme, themes)
        logger.info(f"\nScored {len(trends)} trends")
        
        # Step 7: Generate outputs
        logger.info("\n" + "=" * 80)
        logger.info("STEP 7: Generating Outputs")
        logger.info("=" * 80)
        
        # Save data.json
        data_file = out_dir / "data.json"
        data = {
            "niche": args.niche,
            "days": args.days,
            "generated_at": datetime.now().isoformat(),
            "selected_subreddits": [sub.model_dump() for sub in selected_subreddits],
            "posts": [post.model_dump() for post in posts],
            "comments": {
                post_id: [comment.model_dump() for comment in comments]
                for post_id, comments in post_comments.items()
            },
            "themes": [theme.model_dump() for theme in themes],
            "post_classifications": post_to_theme,
            "trends": [trend.model_dump() for trend in trends]
        }
        
        with open(data_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        logger.info(f"Saved data to: {data_file}")
        
        # Calculate actual post counts per subreddit
        from collections import Counter
        post_counts_by_subreddit = dict(Counter(post.subreddit for post in posts))
        
        # Generate PDF report
        pdf_file = out_dir / "report.pdf"
        generate_pdf(
            pdf_file, 
            args.niche, 
            args.days, 
            selected_subreddits, 
            trends,
            post_counts_by_subreddit,
            len(posts)
        )
        logger.info(f"Generated PDF report: {pdf_file}")
        
        # Final summary
        logger.info("\n" + "=" * 80)
        logger.info("ANALYSIS COMPLETE")
        logger.info("=" * 80)
        logger.info(f"Selected subreddits: {len(selected_subreddits)}")
        logger.info(f"Total posts: {len(posts)}")
        logger.info(f"Total comments: {sum(len(comments) for comments in post_comments.values())}")
        logger.info(f"Top 3 trends:")
        for i, trend in enumerate(trends[:3], 1):
            logger.info(
                f"  {i}. {trend.theme_name}: "
                f"{trend.post_count} posts, "
                f"score={trend.trend_score:,}"
            )
        logger.info(f"\nOutputs:")
        logger.info(f"  - {data_file}")
        logger.info(f"  - {pdf_file}")
        logger.info(f"  - {log_file}")
        logger.info("=" * 80)
        
    except KeyboardInterrupt:
        logger.info("\n\nAnalysis interrupted by user")
        
    except Exception as e:
        logger.error(f"\n\nFATAL ERROR: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    main()

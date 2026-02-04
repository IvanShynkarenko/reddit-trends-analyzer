# Reddit Trends Analyzer

Automated Reddit trend analysis tool that discovers relevant subreddits, collects posts and comments, identifies audience themes using AI, and generates comprehensive PDF reports.

## Spec

### Input
- `--niche "<text>"` - The niche/topic to analyze (e.g., "Short Dramas", "AI Tools", "Fitness")
- `--days <int>` - Time window in days (default: 30)

### Output
1. **Console Log** - Real-time progress with selected subreddits and rationale
2. **Dataset** (`out/data.json`) - Complete structured data:
   - Up to 100 posts per subreddit
   - Top-5 comments per post (by engagement)
   - 10 identified themes
   - Post classifications
   - Trend scores
3. **Themes** - Exactly 10 audience problems/themes identified from content
4. **Ranked Trends** - Themes ranked by **TrendScore**:
   ```
   TrendScore = (# posts) × (total upvotes) × (total comments)
   ```
5. **PDF Report** (`out/report.pdf`):
   - Selected subreddits with metrics
   - Top trends table
   - Detailed trend sections with insights
   - 2-3 example post links per trend

### Features
- **Smart Subreddit Discovery**: Uses OpenAI to generate search terms, finds ~60 candidates, scores them deterministically by relevance and activity, selects top 5
- **Robust Data Collection**: Fetches posts and comments with spam filtering, error handling, and continuation on failures
- **AI-Powered Analysis**: OpenAI GPT-4o-mini generates themes and classifies all posts in batches
- **Adaptive Rate Limiting**: Starts at 2.5s delay, exponentially backs off (×2) up to 60s max on rate limits
- **Comprehensive Logging**: All operations logged to console and `out/run.log`

## Installation

### Prerequisites
- Python 3.11 or higher
- OpenAI API key

### Setup

1. **Clone or download the repository**:
   ```bash
   cd /Users/johny/Desktop/Genesis_Test
   ```

2. **Create virtual environment** (recommended):
   ```bash
   python3 -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment**:
   ```bash
   cp .env.example .env
   ```
   
   Edit `.env` and add your OpenAI API key:
   ```
   OPENAI_API_KEY=sk-...your-key-here...
   ```

## Usage

### Command Line Interface

Run analysis for a specific niche:

```bash
python -m src.main --niche "Short Dramas" --days 30
```

**Examples**:

```bash
# Analyze Short Dramas niche (last 30 days)
python -m src.main --niche "Short Dramas" --days 30

# Analyze AI Tools niche (last 7 days)
python -m src.main --niche "AI Tools" --days 7

# Analyze Fitness niche (last 60 days)
python -m src.main --niche "Fitness" --days 60
```

### Streamlit Web Interface

Launch the interactive web UI:

```bash
streamlit run app.py
```

Then open your browser to `http://localhost:8501` and:
1. Enter your niche
2. Select time window (7-90 days)
3. Click "Run Analysis"
4. View results and download PDF report

## Output Files

All outputs are saved to the `out/` directory:

- **`data.json`** - Complete structured dataset with posts, comments, themes, and classifications
- **`report.pdf`** - Professional PDF report with tables, trends, and insights
- **`run.log`** - Detailed execution log with all operations and metrics

## Architecture

### Tech Stack
- **Python 3.11+** - Modern Python with type hints
- **requests** - HTTP client for Reddit public JSON API
- **pydantic** - Data validation and settings management
- **openai** - GPT-4o-mini for theme generation and classification
- **reportlab** - PDF generation
- **python-dotenv** - Environment variable management
- **streamlit** - Web UI framework

### Project Structure
```
reddit-trends-analyzer/
├── src/
│   ├── main.py           # CLI entry point & pipeline orchestration
│   ├── config.py         # Configuration with env loading
│   ├── reddit_client.py  # Reddit API client with adaptive rate limiting
│   ├── models.py         # Pydantic data models
│   ├── discovery.py      # Subreddit discovery & selection
│   ├── fetcher.py        # Post & comment fetching
│   ├── themes.py         # AI theme generation & classification
│   ├── scorer.py         # Trend scoring (TrendScore formula)
│   ├── report.py         # PDF report generation
│   └── utils.py          # Text sanitization & logging
├── out/                  # Output directory (auto-created)
│   ├── data.json
│   ├── report.pdf
│   └── run.log
├── app.py               # Streamlit web interface
├── requirements.txt     # Python dependencies
├── .env.example         # Environment template
└── README.md           # This file
```

### Pipeline Steps

1. **Configuration Loading** - Load settings from `.env` and CLI args
2. **Subreddit Discovery** - Generate search terms (OpenAI), collect ~60 candidates, score by relevance and activity, select top 5
3. **Post Fetching** - Collect up to 100 posts per subreddit within time window
4. **Comment Fetching** - Get top-5 comments per post (filtered for spam/garbage)
5. **Theme Generation** - Sample top posts, generate exactly 10 themes via OpenAI
6. **Post Classification** - Classify all posts into themes (batched OpenAI calls)
7. **Trend Scoring** - Calculate TrendScore = posts × upvotes × comments
8. **Report Generation** - Create PDF with tables, insights, and example links

## TrendScore Formula

The ranking formula prioritizes themes with high volume, community approval, and active discussion:

```
TrendScore = (number of posts) × (total upvotes) × (total comments)
```

**Why this formula?**
- **Posts** - Measures theme prevalence and consistency
- **Upvotes** - Indicates community interest and approval
- **Comments** - Shows engagement depth and discussion quality

Themes with balanced strength across all three metrics rank highest.

## Rate Limiting

Adaptive rate limiting protects against API throttling:
- **Initial delay**: 2.5 seconds between requests
- **On 429/503 errors**: Multiply delay by 2 (exponential backoff)
- **Maximum delay**: 60 seconds
- **Automatic recovery**: Delay gradually decreases on successful requests

## Error Handling

The analyzer continues execution even when individual operations fail:
- **Subreddit errors**: Skip failed subreddit, continue with others
- **Post fetch errors**: Log error, continue with remaining subreddits
- **Comment fetch errors**: Log error, assign empty comments, continue
- **Theme generation errors**: Use fallback themes if OpenAI fails
- **Classification errors**: Assign default theme to failed batches

All errors are logged to `out/run.log` with full stack traces.

## Limitations

- **Public API Only** - Uses Reddit's public JSON endpoints (no authentication required)
- **No Caching** - Each run fetches fresh data (no offline mode)
- **Rate Limits** - Subject to Reddit's public API rate limits (adaptive backoff implemented)
- **Time Filters** - Reddit's `/top.json` uses fixed filters (hour/day/week/month/year/all), so `--days` filters results post-fetch
- **Comment Depth** - Only top-level comments are fetched (no nested replies)

## Troubleshooting

### "OPENAI_API_KEY must be set"
- Ensure `.env` file exists with valid `OPENAI_API_KEY=sk-...`
- Check that `.env` is in the project root directory

### "No candidates found"
- Try a broader niche term (e.g., "dramas" instead of "short vertical dramas")
- Check internet connection
- Review `out/run.log` for detailed error messages

### Rate limit errors (429)
- The analyzer handles this automatically with exponential backoff
- If persistent, increase `REQUEST_DELAY_SEC` in config

### Low-quality results
- Increase `--days` to collect more data (e.g., 60-90 days)
- Try more specific niche terms
- Check that selected subreddits are relevant (see log output)
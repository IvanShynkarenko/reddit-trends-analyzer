"""
Streamlit web interface for Reddit Trends Analyzer.
"""

import streamlit as st
import json
import subprocess
import sys
from pathlib import Path
from datetime import datetime
import time


# Page config
st.set_page_config(
    page_title="Reddit Trends Analyzer",
    page_icon="📊",
    layout="wide"
)

# Title and description
st.title("📊 Reddit Trends Analyzer")
st.markdown("""
Discover trending topics in any niche by analyzing Reddit discussions.
This tool identifies relevant subreddits, collects posts and comments, and uses AI to discover audience themes.
""")

# Sidebar configuration
st.sidebar.header("⚙️ Configuration")

niche = st.sidebar.text_input(
    "Niche/Topic",
    value="Short Dramas",
    help="Enter the niche or topic you want to analyze"
)

days = st.sidebar.slider(
    "Time Window (days)",
    min_value=7,
    max_value=90,
    value=30,
    help="How many days back to analyze"
)

# Check if .env exists
env_file = Path(".env")
if not env_file.exists():
    st.sidebar.warning("⚠️ .env file not found. Create one with your OPENAI_API_KEY")
    st.sidebar.code("cp .env.example .env", language="bash")

# Main content
col1, col2 = st.columns([2, 1])

with col1:
    st.header("Analysis Settings")
    st.write(f"**Niche:** {niche}")
    st.write(f"**Time Window:** {days} days")
    st.write(f"**Output Directory:** `out/`")

with col2:
    st.header("Quick Info")
    st.info("""
    **What happens:**
    1. Discover 5 subreddits
    2. Fetch ~100 posts/sub
    3. Collect top comments
    4. Generate 10 themes (AI)
    5. Rank by TrendScore
    6. Create PDF report
    """)

# Run button
st.markdown("---")
run_button = st.button("🚀 Run Analysis", type="primary", use_container_width=True)

if run_button:
    if not niche.strip():
        st.error("❌ Please enter a niche/topic")
    else:
        # Create progress container
        progress_container = st.container()
        
        with progress_container:
            st.header("🔄 Analysis in Progress...")
            
            # Progress bar
            progress_bar = st.progress(0)
            status_text = st.empty()
            
            # Live logs panel
            st.subheader("📋 Live Execution Logs")
            log_container = st.container()
            with log_container:
                log_area = st.empty()
            
            # Prepare command
            cmd = [
                sys.executable,
                "-m",
                "src.main",
                "--niche",
                niche,
                "--days",
                str(days)
            ]
            
            try:
                # Run analysis
                status_text.text("⏳ Starting analysis...")
                progress_bar.progress(5)
                
                # Execute with real-time output
                start_time = time.time()
                
                # Run process and capture output in real-time
                process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1,
                    universal_newlines=True
                )
                
                # Collect output
                output_lines = []
                for line in process.stdout:
                    output_lines.append(line.rstrip())
                    
                    # Update progress based on keywords
                    full_output = '\n'.join(output_lines)
                    if "STEP 1" in line or "Subreddit Discovery" in line:
                        progress_bar.progress(10)
                        status_text.text("🔍 Discovering subreddits...")
                    elif "STEP 2" in line or "Fetching Posts" in line:
                        progress_bar.progress(30)
                        status_text.text("📥 Fetching posts...")
                    elif "STEP 3" in line or "Fetching Comments" in line:
                        progress_bar.progress(50)
                        status_text.text("💬 Fetching comments...")
                    elif "STEP 4" in line or "Theme Generation" in line:
                        progress_bar.progress(70)
                        status_text.text("🤖 Generating themes...")
                    elif "STEP 5" in line or "Classification" in line:
                        progress_bar.progress(80)
                        status_text.text("🏷️ Classifying posts...")
                    elif "STEP 6" in line or "Trend Scoring" in line:
                        progress_bar.progress(90)
                        status_text.text("📊 Scoring trends...")
                    elif "STEP 7" in line or "Generating Outputs" in line:
                        progress_bar.progress(95)
                        status_text.text("📄 Generating outputs...")
                    
                    # Update log display (show last 30 lines)
                    display_lines = output_lines[-30:] if len(output_lines) > 30 else output_lines
                    log_area.code('\n'.join(display_lines), language="text", line_numbers=False)
                
                # Wait for process to complete
                process.wait()
                
                elapsed = time.time() - start_time
                
                # Check exit code
                if process.returncode == 0:
                    # Success
                    progress_bar.progress(100)
                    status_text.text(f"✅ Analysis complete! ({elapsed:.1f}s)")
                    
                    # Show full logs in expandable section
                    with st.expander("📋 View Full Execution Logs", expanded=False):
                        st.code('\n'.join(output_lines), language="text")
                else:
                    raise subprocess.CalledProcessError(process.returncode, cmd, '\n'.join(output_lines))
                
                # Load and display results
                st.success("✅ Analysis completed successfully!")
                
                # Try to load data
                data_file = Path("out/data.json")
                pdf_file = Path("out/report.pdf")
                log_file = Path("out/run.log")
                
                if data_file.exists():
                    with open(data_file, "r") as f:
                        data = json.load(f)
                    
                    st.markdown("---")
                    st.header("📈 Results Summary")
                    
                    # Metrics
                    col1, col2, col3, col4 = st.columns(4)
                    with col1:
                        st.metric("Subreddits", len(data.get("selected_subreddits", [])))
                    with col2:
                        st.metric("Posts", len(data.get("posts", [])))
                    with col3:
                        total_comments = sum(
                            len(comments) 
                            for comments in data.get("comments", {}).values()
                        )
                        st.metric("Comments", total_comments)
                    with col4:
                        st.metric("Themes", len(data.get("themes", [])))
                    
                    # Selected subreddits
                    st.subheader("🎯 Selected Subreddits")
                    subreddits = data.get("selected_subreddits", [])
                    if subreddits:
                        sub_data = []
                        for sub in subreddits:
                            sub_data.append({
                                "Subreddit": f"r/{sub['name']}",
                                "Relevance": f"{sub['relevance_score']:.2f}",
                                "Activity": f"{sub['activity_score']:.2f}",
                                "Posts": sub['activity_posts_in_window'],
                                "Subscribers": f"{sub.get('subscribers', 0):,}" if sub.get('subscribers') else "N/A"
                            })
                        st.table(sub_data)
                    
                    # Top trends
                    st.subheader("🔥 Top Trends")
                    trends = data.get("trends", [])
                    if trends:
                        for i, trend in enumerate(trends[:5], 1):
                            with st.container():
                                st.markdown(f"**{i}. {trend['theme_name']}**")
                                col1, col2, col3, col4 = st.columns(4)
                                with col1:
                                    st.metric("Posts", trend['post_count'])
                                with col2:
                                    st.metric("Upvotes", f"{trend['total_upvotes']:,}")
                                with col3:
                                    st.metric("Comments", f"{trend['total_comments']:,}")
                                with col4:
                                    st.metric("TrendScore", f"{trend['trend_score']:,}")
                                
                                # Example links
                                if trend.get('example_links'):
                                    st.markdown("**Example Posts:**")
                                    for link in trend['example_links'][:3]:
                                        st.markdown(f"- {link}")
                                
                                st.markdown("---")
                
                # Download buttons
                st.markdown("---")
                st.header("📥 Download Results")
                
                col1, col2, col3 = st.columns(3)
                
                with col1:
                    if pdf_file.exists():
                        with open(pdf_file, "rb") as f:
                            st.download_button(
                                label="📄 Download PDF Report",
                                data=f,
                                file_name=f"reddit_trends_{niche.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d')}.pdf",
                                mime="application/pdf",
                                use_container_width=True
                            )
                
                with col2:
                    if data_file.exists():
                        with open(data_file, "r") as f:
                            st.download_button(
                                label="📊 Download Data (JSON)",
                                data=f,
                                file_name=f"reddit_data_{niche.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d')}.json",
                                mime="application/json",
                                use_container_width=True
                            )
                
                with col3:
                    if log_file.exists():
                        with open(log_file, "r") as f:
                            st.download_button(
                                label="📋 Download Logs",
                                data=f,
                                file_name=f"reddit_logs_{niche.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d')}.log",
                                mime="text/plain",
                                use_container_width=True
                            )
                
            except subprocess.CalledProcessError as e:
                progress_bar.progress(0)
                status_text.text("❌ Analysis failed")
                st.error(f"❌ Analysis failed with error code {e.returncode}")
                
                # Show error output
                st.error("**Error Output:**")
                error_output = e.output if hasattr(e, 'output') else str(e)
                st.code(error_output, language="text")
                
                if "OPENAI_API_KEY" in str(error_output):
                    st.warning("💡 Make sure your OPENAI_API_KEY is set in the .env file")
                
            except Exception as e:
                progress_bar.progress(0)
                status_text.text("❌ Unexpected error")
                st.error(f"❌ Unexpected error: {str(e)}")

# Footer
st.markdown("---")
st.markdown("""
<div style='text-align: center; color: #666; padding: 20px;'>
    <p><strong>Reddit Trends Analyzer</strong> | Built for Genesis Growth Team</p>
    <p>Powered by OpenAI GPT-4o-mini | TrendScore = Posts × Upvotes × Comments</p>
</div>
""", unsafe_allow_html=True)

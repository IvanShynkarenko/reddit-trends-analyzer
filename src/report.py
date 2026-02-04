"""
PDF report generation using ReportLab.
"""

import logging
from datetime import datetime
from pathlib import Path
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
)
from reportlab.lib import colors

from .models import SubredditCandidate, Trend
from .utils import sanitize_text


logger = logging.getLogger("reddit_trends")


def generate_pdf(
    output_path: Path,
    niche: str,
    days: int,
    selected_subreddits: list[SubredditCandidate],
    trends: list[Trend],
    post_counts_by_subreddit: dict[str, int],
    total_posts_analyzed: int
) -> None:
    """
    Generate comprehensive PDF report.
    
    Args:
        output_path: Path to output PDF file
        niche: Analyzed niche
        days: Time window in days
        selected_subreddits: Selected subreddits with metrics
        trends: Ranked trends
        post_counts_by_subreddit: Dictionary mapping subreddit name to actual post count
        total_posts_analyzed: Total number of posts analyzed
    """
    logger.info(f"Generating PDF report: {output_path}")
    
    # Create document
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=letter,
        rightMargin=0.75 * inch,
        leftMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch
    )
    
    # Styles
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#1a1a1a'),
        spaceAfter=30,
        alignment=TA_CENTER
    )
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=16,
        textColor=colors.HexColor('#2c3e50'),
        spaceAfter=12,
        spaceBefore=12
    )
    normal_style = styles['Normal']
    
    # Build content
    story = []
    
    # Title page
    story.append(Paragraph("Reddit Trends Analysis Report", title_style))
    story.append(Spacer(1, 0.2 * inch))
    
    story.append(Paragraph(f"<b>Niche:</b> {sanitize_text(niche)}", normal_style))
    story.append(Paragraph(f"<b>Time Window:</b> {days} days", normal_style))
    story.append(Paragraph(f"<b>Total Posts Analyzed:</b> {total_posts_analyzed:,}", normal_style))
    story.append(Paragraph(f"<b>Generated:</b> {datetime.now().strftime('%Y-%m-%d %H:%M')}", normal_style))
    story.append(Spacer(1, 0.3 * inch))
    
    # Selected Subreddits Section
    story.append(Paragraph("Selected Subreddits", heading_style))
    story.append(Spacer(1, 0.1 * inch))
    
    if selected_subreddits:
        subreddit_data = [["Subreddit", "Relevance", "Activity", "Posts", "Avg Score"]]
        for sub in selected_subreddits:
            # Get actual post count for this subreddit
            actual_post_count = post_counts_by_subreddit.get(sub.name, 0)
            subreddit_data.append([
                f"r/{sanitize_text(sub.name)}",
                f"{sub.relevance_score:.2f}",
                f"{sub.activity_score:.2f}",
                str(actual_post_count),
                f"{sub.activity_avg_score:.1f}"
            ])
        
        subreddit_table = Table(subreddit_data, colWidths=[2*inch, 1*inch, 1*inch, 0.8*inch, 1*inch])
        subreddit_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#3498db')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('FONTSIZE', (0, 1), (-1, -1), 9),
        ]))
        story.append(subreddit_table)
    
    story.append(Spacer(1, 0.3 * inch))
    
    # Trends Section
    story.append(Paragraph("Top Trends", heading_style))
    story.append(Spacer(1, 0.1 * inch))
    
    if trends:
        trend_data = [["Rank", "Theme", "Posts", "Upvotes", "Comments", "TrendScore"]]
        for rank, trend in enumerate(trends, 1):
            trend_data.append([
                str(rank),
                sanitize_text(trend.theme_name[:30]),
                str(trend.post_count),
                f"{trend.total_upvotes:,}",
                f"{trend.total_comments:,}",
                f"{trend.trend_score:,}"
            ])
        
        trend_table = Table(trend_data, colWidths=[0.6*inch, 2*inch, 0.7*inch, 1*inch, 1*inch, 1.3*inch])
        trend_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2ecc71')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('ALIGN', (0, 0), (0, -1), 'CENTER'),  # Rank column centered
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 9),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.lightgrey),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('FONTSIZE', (0, 1), (-1, -1), 8),
        ]))
        story.append(trend_table)
    
    story.append(PageBreak())
    
    # Detailed Trend Sections
    story.append(Paragraph("Trend Details", heading_style))
    story.append(Spacer(1, 0.2 * inch))
    
    for rank, trend in enumerate(trends, 1):
        # Trend heading
        trend_title = f"{rank}. {sanitize_text(trend.theme_name)}"
        story.append(Paragraph(trend_title, ParagraphStyle(
            'TrendTitle',
            parent=styles['Heading3'],
            fontSize=13,
            textColor=colors.HexColor('#34495e'),
            spaceAfter=8
        )))
        
        # Metrics
        metrics_text = (
            f"<b>Posts:</b> {trend.post_count} | "
            f"<b>Upvotes:</b> {trend.total_upvotes:,} | "
            f"<b>Comments:</b> {trend.total_comments:,} | "
            f"<b>TrendScore:</b> {trend.trend_score:,}"
        )
        story.append(Paragraph(metrics_text, normal_style))
        story.append(Spacer(1, 0.1 * inch))
        
        # Insights (simple auto-generated)
        if trend.post_count > 0:
            avg_upvotes = trend.total_upvotes // trend.post_count
            avg_comments = trend.total_comments // trend.post_count
            
            insights = [
                f"This theme has strong community engagement with an average of {avg_upvotes} upvotes per post.",
                f"Discussions generate approximately {avg_comments} comments per post on average."
            ]
            
            for insight in insights:
                story.append(Paragraph(f"• {sanitize_text(insight)}", normal_style))
        
        story.append(Spacer(1, 0.1 * inch))
        
        # Example links
        if trend.example_links:
            story.append(Paragraph("<b>Example Posts:</b>", normal_style))
            for i, link in enumerate(trend.example_links[:3], 1):
                link_text = sanitize_text(link)
                story.append(Paragraph(f"{i}. <link href='{link_text}'>{link_text}</link>", normal_style))
        
        story.append(Spacer(1, 0.2 * inch))
    
    # Formula explanation
    story.append(PageBreak())
    story.append(Paragraph("TrendScore Formula", heading_style))
    story.append(Spacer(1, 0.1 * inch))
    story.append(Paragraph(
        "TrendScore = (# of posts) × (total upvotes) × (total comments)",
        normal_style
    ))
    story.append(Spacer(1, 0.1 * inch))
    story.append(Paragraph(
        "This formula prioritizes themes that have high volume, strong community approval (upvotes), "
        "and active discussion (comments). Themes with balanced engagement across all three metrics "
        "rank highest.",
        normal_style
    ))
    
    # Build PDF
    try:
        doc.build(story)
        logger.info(f"PDF report generated successfully: {output_path}")
    except Exception as e:
        logger.error(f"Error generating PDF: {e}", exc_info=True)
        raise

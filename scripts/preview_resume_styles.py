#!/usr/bin/env python3
"""
Local dev script to preview resume PDF styles.

Renders the resume template with sample data across multiple style presets,
outputs PDFs to tmp/, and opens them in Preview.app.

Usage:
    python3 scripts/preview_resume_styles.py              # render all presets
    python3 scripts/preview_resume_styles.py classic       # render one preset
    python3 scripts/preview_resume_styles.py --no-open     # render without opening
"""

import io
import os
import subprocess
import sys
from pathlib import Path

from jinja2 import Environment, FileSystemLoader
from markupsafe import Markup
from xhtml2pdf import pisa

SCRIPT_DIR = Path(__file__).parent
PROJECT_ROOT = SCRIPT_DIR.parent
TEMPLATE_DIR = PROJECT_ROOT / "src" / "melting" / "core" / "templates"
OUTPUT_DIR = PROJECT_ROOT / "tmp" / "resume_previews"

SAMPLE_SECTIONS = {
    "header": {
        "name": "Davis Cohen",
        "email": "daviscohen090@gmail.com",
        "phone": "917 678 8320",
        "location": "New York, NY",
        "linkedin_url": "linkedin.com/in/Davis-Cohen/",
        "github_url": "github.com/davis-cohen-3",
    },
    "summary": (
        "I'm a software engineer who loves building agentic systems and solving real world "
        "problems. I bring backend engineering depth and agentic system design experience from "
        "startups like SoundGTM, Spoken.press, and Datalinx AI. Currently I'm building Melting "
        "— an MCP powered platform that automates job hunting for anyone. Outside of coding, I "
        "teach computer science and basketball to kids across NYC, practice capoeira, & hoop "
        "— the lab is wherever I am!"
    ),
    "experience": [
        {
            "company": "Melting",
            "subtitle": "Conversational Job Search Agent",
            "title": "Founder — AI Engineer",
            "start_date": "November 2025",
            "end_date": None,
            "location": "New York, NY",
            "bullets": [
                "Built an MCP server that powers job hunting workflows — job discovery, company research & news reporting, contact lookup, personalized outreach sequence generation, and automated delivery/tracking — with human-in-the-loop approval flows",
                "Developed a Chrome extension communicating with the app via WebSocket, enabling browser-based job application automation including form detection, auto-fill, and submission via MCP (no LLM streaming)",
                "Deployed a full-stack FastAPI + React platform with JWT auth, asynchronous PostgreSQL, and dockerized deployment, backed by GitHub Actions CI/CD pipeline with 6 linters and 1000+ module and E2E tests",
            ],
        },
        {
            "company": "With Theo",
            "subtitle": "Digital context hub for parents and teachers of students with special needs",
            "title": "Founding Engineer",
            "start_date": "January 2025",
            "end_date": None,
            "location": "New York, NY",
            "bullets": [
                "Engineered the backend with FastAPI, Python, GCP & Postgres to deliver a fully functional web-app with a React frontend hosted on Vercel",
                "Going from 0 to production in 1 week leveraging a Loveable prototype and Claude Code",
            ],
        },
        {
            "company": "Datalinx AI",
            "subtitle": "AI data refinery for consumer data",
            "title": "AI Engineer",
            "start_date": "August 2025",
            "end_date": "November 2025",
            "location": "New York, NY",
            "bullets": [
                "Architected a multi-agent system using LangGraph to improve Datalinx agents' text to sql accuracy from 60% to 90% via reflection sub-graphs and inter-agent communication",
                "Designed sub-agents (code generator, code-security analyzer, bug-fixer) to write python scripts - executed in a FastAPI secure sandbox - that generate synthetic datasets from natural language prompts at scale (100K+ rows)",
                "Engineered automated agent benchmarking infrastructure with isolated test environment, inline conversation capture via API, and a custom Claude Code slash command for systematic LLM-powered grading",
                "Developed a GitHub integration for data pipeline version control, preventing schema drift and data corruption with agent-tools that automated Git operations, conflict resolution, and workspace state management",
            ],
        },
        {
            "company": "TRIQC (GHTech Inc. + University of Cambridge)",
            "subtitle": "AI ethics research lab",
            "title": "AI Engineer",
            "start_date": "February 2025",
            "end_date": "July 2025",
            "location": "New York, NY",
            "bullets": [
                "Developed an automated grant discovery and proposal generation system that scraped GrantsWatch, Grants.gov, & OpenGrants APIs, filtered opportunities aligned with TRIQC's mission, and leveraged LLMs to draft tailored proposals",
                "Fine-tuned a DistilBERT model on HuggingFace datasets to detect AI-generated messages with 83% accuracy, enabling the creation of a 10,000+ comment dataset from Reddit posts for AI ethics research",
            ],
        },
        {
            "company": "Spoken.press",
            "subtitle": "Audiobook platform revolutionizing publishing with AI-powered text-to-speech",
            "title": "Software Engineer",
            "start_date": "January 2024",
            "end_date": "January 2025",
            "location": "New York, NY",
            "bullets": [
                "Deployed and fine-tuned Gemini & OpenAI LLMs to parse audiobook text with 100% content retention — accurately distinguishing dialogue, narration, and tone to deliver Spoken's text-to-speech conversion pipeline",
                "Developed automated QA infrastructure (Playwright and Jest); implemented cross-platform bot integrations (Discord, Reddit, Slack) to automate bug triage, reducing resolution latency by >80%",
            ],
        },
        {
            "company": "SoundGTM",
            "subtitle": "B2B platform powering affiliate partnerships between sales reps and SaaS companies",
            "title": "Software Engineer",
            "start_date": "September 2023",
            "end_date": "January 2025",
            "location": "New York, NY",
            "bullets": [
                "Built and launched a lead-generation platform leveraging LinkedIn and Apollo APIs to accelerate affiliate matching by 50% (200+ new partnerships), and increase retention by 30% through analytics dashboards and personalized email automation",
            ],
        },
    ],
    "education": [
        {
            "institution": "University of Colorado",
            "degree": "B.S. in Computer Science",
            "minor": "Philosophy",
            "graduation_date": "Class of Spring 2023",
            "location": "Boulder, CO",
        },
    ],
    "skills": [
        {
            "items": [
                "Autogen", "AWS", "Azure", "C/C++", "ClaudeCode", "CrewAI", "Databricks",
                "DBT", "Docker", "FastAPI", "FastMCP", "GCP", "Google ADK", "Go", "Git",
                "Hugging Face", "JS", "Kubernetes", "LangChain/LangGraph", "Next.js",
                "Playwright", "PyTorch", "Python", "React", "Redis", "Ruby", "Scala",
                "Selenium", "Snowflake", "SQL", "TypeScript", "Vercel",
            ],
        },
    ],
    "projects": [
        {
            "name": "Open Source CLI Tool",
            "description": "Developer productivity tool with 500+ GitHub stars",
            "url": "github.com/davis-cohen-3/cli-tool",
            "technologies": ["Python", "Click", "Rich"],
        },
    ],
}

DEFAULT_SECTION_ORDER = [
    "header", "summary", "skills", "experience", "projects", "education", "certifications",
]

STYLE_PRESETS = {
    "default": {
        "font_family": "Helvetica, Arial, sans-serif",
        "font_size_body": "9pt",
        "font_size_name": "24pt",
        "font_size_section_heading": "14pt",
        "font_size_entry_title": "11pt",
        "font_size_header_contact": "8pt",
        "margin_top": "0.25in",
        "margin_bottom": "0.24in",
        "margin_left": "0.25in",
        "margin_right": "0.07in",
        "line_height": "1.15",
        "bullet_line_height": "1.25",
        "section_spacing": "4pt",
        "entry_spacing": "3pt",
        "compact": False,
        "section_order": None,
    },
    "compact": {
        "font_family": "Helvetica, Arial, sans-serif",
        "font_size_body": "8.5pt",
        "font_size_name": "22pt",
        "font_size_section_heading": "13pt",
        "font_size_entry_title": "10pt",
        "font_size_header_contact": "7.5pt",
        "margin_top": "0.2in",
        "margin_bottom": "0.2in",
        "margin_left": "0.2in",
        "margin_right": "0.07in",
        "line_height": "1.15",
        "bullet_line_height": "1.4",
        "section_spacing": "7pt",
        "entry_spacing": "4pt",
        "compact": True,
        "section_order": None,
    },
    "spacious": {
        "font_family": "Helvetica, Arial, sans-serif",
        "font_size_body": "10pt",
        "font_size_name": "26pt",
        "font_size_section_heading": "15pt",
        "font_size_entry_title": "12pt",
        "font_size_header_contact": "8.5pt",
        "margin_top": "0.4in",
        "margin_bottom": "0.4in",
        "margin_left": "0.5in",
        "margin_right": "0.25in",
        "line_height": "1.3",
        "bullet_line_height": "1.5",
        "section_spacing": "14pt",
        "entry_spacing": "10pt",
        "compact": False,
        "section_order": None,
    },
    "serif": {
        "font_family": "Georgia, 'Times New Roman', Times, serif",
        "font_size_body": "9.5pt",
        "font_size_name": "24pt",
        "font_size_section_heading": "14pt",
        "font_size_entry_title": "11pt",
        "font_size_header_contact": "8pt",
        "margin_top": "0.3in",
        "margin_bottom": "0.3in",
        "margin_left": "0.3in",
        "margin_right": "0.1in",
        "line_height": "1.25",
        "bullet_line_height": "1.47",
        "section_spacing": "10pt",
        "entry_spacing": "6pt",
        "compact": False,
        "section_order": None,
    },
}


def _make_heading_line_filter(style):
    """Create a heading_line filter calibrated to the current page width and font."""
    from reportlab.pdfbase.pdfmetrics import stringWidth

    def _parse_inches(val):
        return float(val.replace("in", "")) * 72

    page_w = 612  # letter width in points
    margin_l = _parse_inches(style["margin_left"])
    margin_r = _parse_inches(style["margin_right"])
    available = page_w - margin_l - margin_r

    font_name = "Helvetica-Bold"
    font_size = float(style["font_size_section_heading"].replace("pt", ""))

    def heading_line(text):
        text_w = stringWidth(text, font_name, font_size)
        underscore_w = stringWidth("_", font_name, font_size)
        count = int((available - text_w) / underscore_w)
        return Markup(f"{text}{'_' * count}")

    return heading_line


def render_html(sections, style, section_order):
    """Render resume sections to HTML via Jinja2 template."""
    env = Environment(loader=FileSystemLoader(str(TEMPLATE_DIR)), autoescape=True)
    env.filters["heading_line"] = _make_heading_line_filter(style)
    template = env.get_template("resume_default.html")
    # Mark style values as safe — they're trusted config (not user input)
    # and get rendered inside <style> where HTML-escaping breaks CSS
    safe_style = {k: Markup(v) if isinstance(v, str) else v for k, v in style.items()}
    return template.render(sections=sections, style=safe_style, section_order=section_order)


def generate_pdf(html_content):
    """Convert HTML to PDF bytes via xhtml2pdf."""
    output = io.BytesIO()
    result = pisa.CreatePDF(io.StringIO(html_content), dest=output)
    if result.err:
        print(f"  WARNING: PDF generation had {result.err} error(s)")
    return output.getvalue()


def main():
    args = sys.argv[1:]
    no_open = "--no-open" in args
    args = [a for a in args if a != "--no-open"]

    # Filter to specific preset(s) if requested
    if args:
        preset_names = [a for a in args if a in STYLE_PRESETS]
        if not preset_names:
            print(f"Unknown preset(s): {args}")
            print(f"Available: {', '.join(STYLE_PRESETS.keys())}")
            sys.exit(1)
    else:
        preset_names = list(STYLE_PRESETS.keys())

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    pdf_paths = []

    for name in preset_names:
        style = dict(STYLE_PRESETS[name])
        section_order = style.pop("section_order", None) or DEFAULT_SECTION_ORDER

        print(f"Rendering '{name}' preset...")
        html = render_html(SAMPLE_SECTIONS, style, section_order)
        pdf_bytes = generate_pdf(html)

        out_path = OUTPUT_DIR / f"resume_{name}.pdf"
        out_path.write_bytes(pdf_bytes)
        pdf_paths.append(out_path)
        print(f"  → {out_path} ({len(pdf_bytes):,} bytes)")

    print(f"\nGenerated {len(pdf_paths)} PDF(s) in {OUTPUT_DIR}/")

    if not no_open and sys.platform == "darwin":
        subprocess.run(["open"] + [str(p) for p in pdf_paths])


if __name__ == "__main__":
    main()

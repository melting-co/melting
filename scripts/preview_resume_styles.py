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
        "name": "Jane Doe",
        "email": "jane.doe@example.com",
        "phone": "555-000-1234",
        "location": "San Francisco, CA",
        "linkedin_url": "linkedin.com/in/janedoe",
        "github_url": "github.com/janedoe",
    },
    "summary": (
        "Full-stack software engineer with 5+ years of experience building scalable web "
        "applications and distributed systems. Passionate about developer tools, API design, "
        "and shipping products that solve real problems. Strong background in Python, TypeScript, "
        "and cloud infrastructure."
    ),
    "experience": [
        {
            "company": "Acme Corp",
            "subtitle": "Enterprise SaaS platform for workflow automation",
            "title": "Senior Software Engineer",
            "start_date": "March 2023",
            "end_date": None,
            "location": "San Francisco, CA",
            "bullets": [
                "Designed and built a real-time event processing pipeline handling 50K+ events/sec using Kafka, Python, and PostgreSQL, reducing data latency from minutes to sub-second",
                "Led migration of monolithic Django app to FastAPI microservices, improving deployment velocity by 3x and reducing P99 latency by 40%",
                "Mentored 3 junior engineers through code reviews, architecture sessions, and pair programming",
            ],
        },
        {
            "company": "StartupXYZ",
            "subtitle": "AI-powered developer productivity platform",
            "title": "Software Engineer",
            "start_date": "June 2021",
            "end_date": "February 2023",
            "location": "New York, NY",
            "bullets": [
                "Built a multi-agent system using LangGraph to automate code review workflows, improving review throughput by 60%",
                "Developed a Chrome extension with WebSocket communication for real-time IDE integration",
                "Implemented CI/CD pipeline with GitHub Actions, achieving 95% test coverage across 800+ tests",
            ],
        },
        {
            "company": "TechCo Industries",
            "subtitle": "Cloud infrastructure and DevOps tooling",
            "title": "Backend Engineer",
            "start_date": "January 2020",
            "end_date": "May 2021",
            "location": "Austin, TX",
            "bullets": [
                "Architected a distributed job scheduling system on Kubernetes handling 10K+ concurrent tasks with automatic retry and dead-letter queuing",
                "Designed RESTful APIs serving 100+ enterprise clients with 99.9% uptime SLA",
            ],
        },
        {
            "company": "DataFlow Inc.",
            "subtitle": "Data analytics platform for e-commerce",
            "title": "Junior Software Engineer",
            "start_date": "July 2018",
            "end_date": "December 2019",
            "location": "Seattle, WA",
            "bullets": [
                "Built ETL pipelines processing 5TB+ daily using Apache Spark and Airflow",
                "Developed dashboards with React and D3.js visualizing real-time sales metrics for 50+ merchants",
            ],
        },
    ],
    "education": [
        {
            "institution": "University of Washington",
            "degree": "B.S. in Computer Science",
            "minor": "Mathematics",
            "graduation_date": "Class of 2018",
            "location": "Seattle, WA",
        },
    ],
    "skills": [
        {
            "items": [
                "Python", "TypeScript", "Go", "React", "FastAPI", "Django", "PostgreSQL",
                "Redis", "Kafka", "Docker", "Kubernetes", "AWS", "GCP", "Terraform",
                "GitHub Actions", "Playwright", "Jest", "GraphQL", "gRPC",
            ],
        },
    ],
    "projects": [
        {
            "name": "OSS Task Runner",
            "description": "Developer productivity CLI tool with 500+ GitHub stars",
            "url": "github.com/janedoe/task-runner",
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
    heading_line = _make_heading_line_filter(style)
    template = env.get_template("resume_default.html")
    # Mark style values as safe — they're trusted config (not user input)
    # and get rendered inside <style> where HTML-escaping breaks CSS
    safe_style = {k: Markup(v) if isinstance(v, str) else v for k, v in style.items()}
    return template.render(sections=sections, style=safe_style, section_order=section_order, heading_line=heading_line)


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

"""
Skills API Routes

Serves MCP skill metadata and provides a download endpoint
that bundles all skills into a zip archive for Claude Desktop.
"""

import io
import zipfile
from pathlib import Path
from typing import Any, Dict

import yaml
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

from melting.api.response_handler import ResponseHandler, handle_exceptions

router = APIRouter()

SKILLS_DIR = Path(__file__).resolve().parents[2] / "mcp_server" / "skills"


def _parse_frontmatter(skill_path: Path) -> Dict[str, str]:
    """Parse YAML frontmatter from a SKILL.md file."""
    text = (skill_path / "SKILL.md").read_text()
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}
    return yaml.safe_load(parts[1]) or {}


@router.get("")
@handle_exceptions
async def list_skills() -> Dict[str, Any]:
    """List all available skills with metadata."""
    skills = []
    for skill_dir in sorted(SKILLS_DIR.iterdir()):
        if not skill_dir.is_dir() or not (skill_dir / "SKILL.md").exists():
            continue
        frontmatter = _parse_frontmatter(skill_dir)
        skills.append(
            {
                "name": frontmatter["name"],
                "description": frontmatter["description"],
                "has_references": (skill_dir / "references").is_dir(),
            }
        )
    return ResponseHandler.success({"skills": skills})


def _zip_single_skill(skill_dir: Path) -> bytes:
    """Create a zip archive for a single skill directory."""
    name = skill_dir.name
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(skill_dir / "SKILL.md", f"{name}/SKILL.md")
        refs_dir = skill_dir / "references"
        if refs_dir.is_dir():
            for ref_file in sorted(refs_dir.iterdir()):
                if ref_file.is_file():
                    zf.write(ref_file, f"{name}/references/{ref_file.name}")
    buf.seek(0)
    return buf.getvalue()


@router.get("/download")
@handle_exceptions
async def download_skills():
    """Download all skills as a single zip with skill directories inside."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for skill_dir in sorted(SKILLS_DIR.iterdir()):
            if not skill_dir.is_dir() or not (skill_dir / "SKILL.md").exists():
                continue
            name = skill_dir.name
            zf.write(skill_dir / "SKILL.md", f"melting-skills/{name}/SKILL.md")
            refs_dir = skill_dir / "references"
            if refs_dir.is_dir():
                for ref_file in sorted(refs_dir.iterdir()):
                    if ref_file.is_file():
                        zf.write(ref_file, f"melting-skills/{name}/references/{ref_file.name}")
    buf.seek(0)
    return Response(
        content=buf.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="melting-skills.zip"'},
    )


@router.get("/{skill_name}/download")
@handle_exceptions
async def download_skill(skill_name: str):
    """Download a single skill as a zip archive."""
    skill_dir = SKILLS_DIR / skill_name
    if not skill_dir.is_dir() or not (skill_dir / "SKILL.md").exists():
        raise HTTPException(status_code=404, detail=f"Skill '{skill_name}' not found")
    return Response(
        content=_zip_single_skill(skill_dir),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{skill_name}.zip"'},
    )

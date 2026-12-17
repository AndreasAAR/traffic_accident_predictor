import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def test_readme_has_no_local_file_links_and_relative_links_exist():
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "file://" not in readme.lower(), "README.md must use relative GitHub links, never local file:// URIs"

    for raw_target in MD_LINK_RE.findall(readme):
        if raw_target.startswith(("http://", "https://", "#", "mailto:")):
            continue
        rel_path = raw_target.split("#", 1)[0].strip()
        assert rel_path, "Empty markdown link target in README.md"
        target = REPO_ROOT / rel_path
        assert target.exists(), f"Broken relative link target in README.md: {raw_target}"


def test_readme_contains_portfolio_essentials():
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "ci.yml/badge.svg" in readme
    assert "```mermaid" in readme
    assert "https://andreasaar.github.io/traffic_accident_predictor/docs/" in readme
    assert "Real Engineering Lessons" in readme
    assert "Quick Start" in readme


def test_agents_md_enforces_continuous_public_docs_maintenance():
    agents_md = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "README.md" in agents_md
    assert "specs/roadmap.md" in agents_md
    assert "specs/portfolio_14_evenings.md" in agents_md
    assert "file://" in agents_md or "Relative Links" in agents_md

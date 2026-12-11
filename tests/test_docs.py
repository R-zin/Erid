"""The documentation site must keep up with the code.

Every setting the API reads must appear in the configuration reference, every
MCP tool, resource and prompt in the MCP reference, and every event type in
the events reference. A new setting or tool without docs fails here.
"""

import re
from pathlib import Path

import pytest
from app.mcp_server import mcp

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"


def _app_settings() -> set[str]:
    source = "\n".join(p.read_text() for p in (ROOT / "api" / "app").rglob("*.py"))
    names = set(re.findall(r'"((?:ERID|EVENT_BUS|CORS|DATABASE|FRONTEND)_[A-Z_]+)"', source))
    return {n for n in names if not n.endswith("_")}


def test_every_setting_is_documented():
    page = (DOCS / "reference" / "configuration.md").read_text()
    missing = sorted(n for n in _app_settings() if f"`{n}`" not in page)
    assert not missing, f"settings missing from docs/reference/configuration.md: {missing}"


@pytest.mark.asyncio
async def test_every_mcp_tool_resource_and_prompt_is_documented():
    page = (DOCS / "reference" / "mcp-tools.md").read_text()
    names = [t.name for t in await mcp.list_tools()]
    names += [p.name for p in await mcp.list_prompts()]
    names += [r.uriTemplate for r in await mcp.list_resource_templates()]
    names += [str(r.uri) for r in await mcp.list_resources()]
    missing = sorted(n for n in names if f"`{n}`" not in page)
    assert not missing, f"missing from docs/reference/mcp-tools.md: {missing}"


def test_every_event_type_is_documented():
    source = "\n".join(p.read_text() for p in (ROOT / "api" / "app" / "services").rglob("*.py"))
    emitted = set(
        re.findall(
            r'"((?:task|decision|handoff|presence|files|workspace)_(?:created|updated|deleted|claimed|released))"',
            source,
        )
    )
    page = (DOCS / "reference" / "events.md").read_text()
    missing = sorted(e for e in emitted if e not in page)
    assert emitted and not missing, f"event types missing from docs/reference/events.md: {missing}"


def test_every_nav_page_exists_and_every_page_is_in_nav():
    import yaml

    class _Loader(yaml.SafeLoader):
        pass

    # mkdocs.yml uses !!python/name tags for extensions; they're irrelevant here.
    _Loader.add_multi_constructor("tag:yaml.org,2002:python/", lambda loader, suffix, node: None)
    config = yaml.load((ROOT / "mkdocs.yml").read_text(), Loader=_Loader)

    def pages(nav):
        for item in nav:
            for value in item.values():
                yield from pages(value) if isinstance(value, list) else [value]

    in_nav = set(pages(config["nav"]))
    on_disk = {str(p.relative_to(DOCS)) for p in DOCS.rglob("*.md")}
    assert in_nav <= on_disk, f"nav points at missing pages: {sorted(in_nav - on_disk)}"
    assert on_disk <= in_nav, f"pages not reachable from the nav: {sorted(on_disk - in_nav)}"

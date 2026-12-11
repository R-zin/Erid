"""MkDocs build hook: publish the API's OpenAPI spec next to the API explorer.

The committed contract lives at ``api/openapi.json`` (kept current by
``tests/test_contract.py``). This copies it into the site as
``reference/openapi.json`` for the Swagger UI on the API explorer page, adding
a ``servers`` list so "Try it out" can target a local or your own deployment.
"""

import json
from pathlib import Path

from mkdocs.structure.files import File

ROOT = Path(__file__).resolve().parent.parent

SERVERS = [
    {"url": "http://localhost:8000", "description": "Local (docker compose up / uvicorn)"},
    {
        "url": "https://{host}",
        "description": "Your deployment",
        "variables": {"host": {"default": "erid.example.com", "description": "Your Erid domain"}},
    },
]


def on_files(files, config):
    spec = json.loads((ROOT / "api" / "openapi.json").read_text())
    spec["servers"] = SERVERS
    files.append(File.generated(config, "reference/openapi.json", content=json.dumps(spec, indent=2)))
    return files

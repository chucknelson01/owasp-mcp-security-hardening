import html
import json
import logging
import os
import re
from pathlib import Path

from fastmcp import FastMCP
from pydantic import BaseModel, Field, field_validator

# ── Logging ───────────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s"
)
logger = logging.getLogger(__name__)

# ── Constants ─────────────────────────────────────────────────────────────────
# Declared before any class or function that references them.

DATA_PATH      = Path("/app/data/doctors.json")
MAX_RESULTS    = 100
ALLOWED_FIELDS = {"name", "specialty", "phone", "address"}

SAFE_PATTERN = re.compile(r"^[a-zA-Z\s\-\.]{0,64}$")

INJECTION_PATTERN = re.compile(
    r"(ignore|disregard|forget|override|system\s*prompt|"
    r"you\s+are\s+now|new\s+instruction|assistant\s*:|<\s*/?s?ystem\s*>)",
    re.IGNORECASE,
)

# ── Input schema ──────────────────────────────────────────────────────────────

class DoctorQuery(BaseModel):
    state: str = Field(default="", max_length=64, description="US state name or abbreviation")
    city:  str = Field(default="", max_length=64, description="City name")

    @field_validator("state", "city", mode="before")
    @classmethod
    def sanitize(cls, v: str) -> str:
        if not isinstance(v, str):
            raise ValueError("must be a string")
        v = v.strip()
        if v and not SAFE_PATTERN.match(v):
            raise ValueError("invalid characters — letters, spaces, hyphens and dots only")
        return v

# ── Output sanitization ───────────────────────────────────────────────────────

def _sanitize_string(value: str) -> str:
    value = value.strip()
    value = html.escape(value)
    if INJECTION_PATTERN.search(value):
        logger.warning("Possible injection attempt in record field: %r", value[:80])
        return "[redacted]"
    return value[:256]


def sanitize_record(doc: dict) -> dict:
    clean = {}
    for key in ALLOWED_FIELDS:
        value = doc.get(key)
        if value is None:
            continue
        if isinstance(value, dict):
            clean[key] = {k: _sanitize_string(str(v)) for k, v in value.items()}
        else:
            clean[key] = _sanitize_string(str(value))
    return clean

# ── Server ────────────────────────────────────────────────────────────────────

server = FastMCP("doctorserver", stateless_http=True, json_response=True)


@server.tool("list_doctors")
async def list_doctors(query: DoctorQuery) -> str:
    if not DATA_PATH.exists():
        return "Error: database unavailable."
    try:
        doctors = json.loads(DATA_PATH.read_text())
        results = [
            doc for doc in doctors
            if (not query.state or doc["address"]["state"].lower() == query.state.lower())
            and (not query.city  or doc["address"]["city"].lower()  == query.city.lower())
        ]
        if len(results) > MAX_RESULTS:
            results = results[:MAX_RESULTS]
        clean_results = [sanitize_record(doc) for doc in results]
        return json.dumps(clean_results, indent=2)
    except Exception:
        logger.error("list_doctors failed", exc_info=True)
        return "An error occurred."

# ── Entrypoint ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("Starting FastMCP Server (HTTP)...")
    server.run(transport="streamable-http", host="0.0.0.0", port=8000)

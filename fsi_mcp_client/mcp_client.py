"""Thin Apache-2.0 MCP forwarding client with automatic offline Layer-A preview fallback.

Modes:
  * Remote mode: set FSI_API_BASE and FSI_API_KEY. Calls GET /v1/plan on startup to
    detect plan tier (demo / pro) and forwards tool calls to the hosted API.
  * Offline preview mode: when FSI_API_KEY is unset, runs the clean-room Layer-A
    PreviewEngine over data/fsi_preview.sqlite with zero network traffic.
"""

from __future__ import annotations

import os
from typing import Any

import httpx

try:
    from mcp.server.mcpserver import MCPServer as FastMCP
except ImportError:
    from mcp.server.fastmcp import FastMCP

from .preview_engine import PreviewEngine

_VALID_REGIONS = ("SG", "HK", "US", "UK", "AU", "EU_CH", "GLOBAL")
DEFAULT_API_BASE = "https://engine.7bank.uk"

mcp = FastMCP(
    "fsi-mcp-client",
    instructions=(
        "English-only FSI & Supporting Tech role normalization, JD calibration, and "
        "deterministic gap scoring across SG, HK, US, UK, AU, EU_CH, and GLOBAL. "
        "Strip all candidate names, emails, phones, NRIC/HKID, LinkedIn URLs, and "
        "employer names before calling any tool. "
        "When data_coverage_note is 'preview_layer_a_only', results come from the open "
        "Layer-A offline preview (no empirical market weights, rule_traces, or Unicorn Alert). "
        "Set FSI_API_KEY (and optionally FSI_API_BASE, defaulting to https://engine.7bank.uk) "
        "to unlock the full hosted engine."
    ),
)

_preview: PreviewEngine | None = None
_plan_cache: dict[str, Any] | None = None


def _api_config() -> tuple[str, str] | None:
    key = os.environ.get("FSI_API_KEY", "").strip()
    if not key:
        return None
    base = (os.environ.get("FSI_API_BASE", "").strip() or DEFAULT_API_BASE).rstrip("/")
    return base, key


def _get_preview() -> PreviewEngine:
    global _preview
    if _preview is None:
        _preview = PreviewEngine()
    return _preview


def _remote_post(path: str, payload: dict[str, Any]) -> dict[str, Any]:
    cfg = _api_config()
    assert cfg is not None
    base, key = cfg
    with httpx.Client(timeout=20.0) as client:
        resp = client.post(f"{base}{path}", json=payload, headers={"X-API-Key": key})
        resp.raise_for_status()
        return resp.json()


def get_runtime_plan() -> dict[str, Any]:
    """Detect whether client is running in offline preview or hosted demo/pro mode."""
    global _plan_cache
    cfg = _api_config()
    if cfg is None:
        return {
            "mode": "preview",
            "tier": "preview",
            "enabled_features": ["enhance_fsi_jd", "normalize_fsi_profile", "compute_role_gap"],
            "data_coverage": "preview_layer_a_only",
        }
    if _plan_cache is None:
        base, key = cfg
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(f"{base}/v1/plan", headers={"X-API-Key": key})
            resp.raise_for_status()
            _plan_cache = {"mode": "remote", **resp.json()}
    return _plan_cache


@mcp.tool()
def enhance_fsi_jd(text_en: str, region: str = "SG") -> dict[str, Any]:
    """Calibrate an English FSI/Tech JD (canonical role, skills, licences; full mode adds Unicorn Alert)."""
    if region not in _VALID_REGIONS:
        raise ValueError(f"region must be one of {_VALID_REGIONS}")
    if _api_config() is not None:
        return _remote_post("/v1/enhance", {"text_en": text_en, "region": region})
    return _get_preview().enhance_jd(text_en, region).model_dump()


@mcp.tool()
def normalize_fsi_profile(text_en: str, region: str = "GLOBAL") -> dict[str, Any]:
    """Map anonymized English resume/JD text to canonical SWDA/O*NET role & skill IDs and licences."""
    if region not in _VALID_REGIONS:
        raise ValueError(f"region must be one of {_VALID_REGIONS}")
    if _api_config() is not None:
        return _remote_post("/v1/normalize", {"text_en": text_en, "region": region})
    return _get_preview().normalize(text_en, region).model_dump()


@mcp.tool()
def compute_role_gap(
    normalized_profile: dict[str, Any], target_role_id: str, target_region: str = "SG"
) -> dict[str, Any]:
    """Score deterministic role transferability 0-100 with missing skills and adjacent roles."""
    if _api_config() is not None:
        return _remote_post(
            "/v1/gap",
            {
                "normalized_profile": normalized_profile,
                "target_role_id": target_role_id,
                "target_region": target_region,
            },
        )
    return _get_preview().compute_gap(normalized_profile, target_role_id, target_region).model_dump()


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()

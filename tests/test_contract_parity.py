"""Verify preview output shapes match the shared public wire contract."""

from __future__ import annotations

import asyncio

from fsi_mcp_client import contract, mcp_client
from fsi_mcp_client.preview_engine import COVERAGE_NOTE, PreviewEngine


def test_preview_normalize_contract_parity():
    eng = PreviewEngine()
    try:
        r = eng.normalize("AML KYC analyst Python", "SG")
        assert isinstance(r, contract.NormalizeResponse)
        assert r.data_coverage_note == COVERAGE_NOTE
        assert {"SK-AML", "SK-KYC"}.issubset({s.skill_id for s in r.skills})
        assert r.applicable_licences
        assert r.attributions
    finally:
        eng.close()


def test_preview_enhance_contract_parity():
    eng = PreviewEngine()
    try:
        r = eng.enhance_jd("AML KYC regulatory reporting", "SG")
        assert isinstance(r, contract.EnhanceResponse)
        assert r.data_coverage_note == COVERAGE_NOTE
        assert r.unicorn_alert is None
        assert r.sourcer_handoff.boolean_string
    finally:
        eng.close()


def test_preview_gap_contract_parity():
    eng = PreviewEngine()
    try:
        r = eng.compute_gap({"skills": [{"skill_id": "SK-AML"}]}, "SWDA-FSI-AML-L3", "SG")
        assert isinstance(r, contract.GapResponse)
        assert r.data_coverage_note == COVERAGE_NOTE
        assert 0.0 <= r.transferability_score <= 100.0
        assert r.anti_bs_probes == []
        assert r.genai_exposure is None
    finally:
        eng.close()


def test_mcp_tools_registered_and_offline_plan(monkeypatch):
    monkeypatch.delenv("FSI_API_BASE", raising=False)
    monkeypatch.delenv("FSI_API_KEY", raising=False)
    plan = mcp_client.get_runtime_plan()
    assert plan["mode"] == "preview"
    assert plan["data_coverage"] == COVERAGE_NOTE

    tools = asyncio.run(mcp_client.mcp.list_tools())
    assert {t.name for t in tools} == {
        "enhance_fsi_jd",
        "normalize_fsi_profile",
        "compute_role_gap",
    }

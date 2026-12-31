"""Firewall tests ensuring the public preview repo leaks zero Layer B or private IP."""

from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PREVIEW_DB = ROOT / "data" / "fsi_preview.sqlite"
SHA_FILE = ROOT / "data" / "fsi_preview.sqlite.sha256"
EXCLUDED_TOKENS = ("RMCD-BASE/2025", "SFIA 9", "CDMC", "DCAM", "LAYER-B-STATS")


def test_preview_db_sha256_matches():
    assert PREVIEW_DB.exists() and SHA_FILE.exists()
    expected = SHA_FILE.read_text(encoding="utf-8").strip().split()[0]
    actual = hashlib.sha256(PREVIEW_DB.read_bytes()).hexdigest()
    assert actual == expected


def test_preview_db_contains_zero_layer_b_rows():
    conn = sqlite3.connect(f"file:{PREVIEW_DB}?mode=ro&immutable=1", uri=True)
    try:
        assert conn.execute("PRAGMA journal_mode").fetchone()[0].lower() == "delete"
        for tbl in (
            "market_signal",
            "skill_cooccurrence",
            "control",
            "role_control",
            "genai_exposure",
            "comp_band",
            "implicit_reg_rule",
        ):
            assert conn.execute(f"SELECT count(*) FROM {tbl}").fetchone()[0] == 0, tbl
        sources = {r[0] for r in conn.execute("SELECT source_id FROM source").fetchall()}
        assert "LAYER-B-STATS" not in sources
        assert conn.execute("SELECT count(*) FROM role").fetchone()[0] > 0
        assert conn.execute("SELECT count(*) FROM skill").fetchone()[0] > 0
        assert conn.execute("SELECT count(*) FROM licence").fetchone()[0] > 0
    finally:
        conn.close()


def test_no_excluded_tokens_in_public_source():
    offenders = []
    for path in (ROOT / "fsi_mcp_client").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        for token in EXCLUDED_TOKENS:
            if token in text:
                offenders.append((str(path.relative_to(ROOT)), token))
    assert not offenders, offenders

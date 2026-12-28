"""Clean-room minimal offline Layer-A preview engine (Apache-2.0).

Uses only open-licensed Layer A tables in data/fsi_preview.sqlite (role, skill,
role_skill, alias, licence, source). Contains NO Layer B market signals, NO
co-occurrence matrices, NO private heuristics, and NO anti-BS probe banks.
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Iterable

from .contract import (
    AdjacentRole,
    Attribution,
    EnhanceResponse,
    GapResponse,
    MissingSkill,
    NormalizeResponse,
    Region,
    RoleMatch,
    SkillMatch,
    SourcerHandoff,
)

DEFAULT_PREVIEW_DB = Path(__file__).resolve().parent.parent / "data" / "fsi_preview.sqlite"
COVERAGE_NOTE = "preview_layer_a_only"
_TOKEN_RE = re.compile(r"[a-z0-9+#.]+")


def _tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN_RE.findall(text.lower()) if len(t) > 1]


def _weight_tier(weight: float) -> str:
    if weight >= 0.85:
        return "Critical"
    if weight >= 0.65:
        return "High"
    if weight >= 0.40:
        return "Moderate"
    return "Low"


class PreviewEngine:
    """Stateless read-only query engine over the open Layer-A preview SQLite DB."""

    def __init__(self, db_path: str | Path = DEFAULT_PREVIEW_DB):
        p = Path(db_path)
        if not p.exists():
            raise FileNotFoundError(f"Preview database not found: {p}")
        self.conn = sqlite3.connect(
            f"file:{p}?mode=ro&immutable=1", uri=True, check_same_thread=False
        )
        self.conn.row_factory = sqlite3.Row
        self._aliases: list[tuple[int, str, str, str, str]] = []
        for row in self.conn.execute("SELECT alias, canonical_id, canonical_kind FROM alias"):
            toks = _tokenize(row["alias"])
            if toks:
                phrase = " " + " ".join(toks) + " "
                self._aliases.append(
                    (len(phrase), phrase, row["alias"], row["canonical_id"], row["canonical_kind"])
                )
        self._aliases.sort(key=lambda x: (-x[0], x[2]))

        self._role_skills: dict[str, dict[str, float]] = {}
        for r in self.conn.execute("SELECT role_id, skill_id, importance FROM role_skill"):
            self._role_skills.setdefault(r["role_id"], {})[r["skill_id"]] = float(r["importance"])
        self._role_titles: dict[str, str] = {
            r["role_id"]: r["title"] for r in self.conn.execute("SELECT role_id, title FROM role")
        }

    def close(self) -> None:
        self.conn.close()

    def _attributions(self, source_ids: Iterable[str]) -> list[Attribution]:
        ids = sorted({s for s in source_ids if s})
        if not ids:
            return []
        marks = ",".join("?" for _ in ids)
        rows = self.conn.execute(
            f"SELECT source_id, title, license, version, url FROM source WHERE source_id IN ({marks})",
            ids,
        ).fetchall()
        return [Attribution(**dict(r)) for r in rows]

    def _lookup_aliases(self, text: str) -> tuple[list[RoleMatch], list[SkillMatch], list[dict[str, str]]]:
        normalized = " " + " ".join(_tokenize(text)) + " "
        roles: list[RoleMatch] = []
        skills: list[SkillMatch] = []
        resolved: list[dict[str, str]] = []
        seen: set[str] = set()
        for _, phrase, alias, cid, kind in self._aliases:
            if phrase not in normalized:
                continue
            key = f"{kind}:{cid}"
            if key in seen:
                continue
            seen.add(key)
            resolved.append({"alias": alias, "canonical_id": cid, "kind": kind})
            if kind == "role":
                r = self.conn.execute(
                    "SELECT role_id, title, region, framework FROM role WHERE role_id=?", (cid,)
                ).fetchone()
                if r:
                    roles.append(
                        RoleMatch(
                            role_id=r["role_id"],
                            title=r["title"],
                            region=r["region"],
                            framework=r["framework"],
                            overlap_pct=100.0,
                        )
                    )
            else:
                s = self.conn.execute(
                    "SELECT skill_id, name, framework FROM skill WHERE skill_id=?", (cid,)
                ).fetchone()
                if s:
                    skills.append(
                        SkillMatch(
                            skill_id=s["skill_id"],
                            name=s["name"],
                            framework=s["framework"],
                            level=3,
                            confidence=1.0,
                            matched_alias=alias,
                        )
                    )
        return roles, skills, resolved

    def _licences(self, region: Region) -> tuple[list[str], set[str]]:
        juris = ("SG", "HK") if region == "GLOBAL" else (region,)
        marks = ",".join("?" for _ in juris)
        rows = self.conn.execute(
            f"SELECT licence_code, name, source_id FROM licence WHERE jurisdiction IN ({marks}) LIMIT 4",
            juris,
        ).fetchall()
        return [f"{r['licence_code']}: {r['name']}" for r in rows], {r["source_id"] for r in rows}

    def _adjacent(self, role_id: str) -> list[AdjacentRole]:
        src = set(self._role_skills.get(role_id, ()))
        if not src:
            return []
        out: list[AdjacentRole] = []
        for other_id, smap in self._role_skills.items():
            if other_id == role_id or not smap:
                continue
            tgt = set(smap)
            pct = round(100.0 * len(src & tgt) / len(src | tgt), 1)
            if pct >= 30.0:
                out.append(AdjacentRole(role_id=other_id, title=self._role_titles[other_id], overlap_pct=pct))
        return sorted(out, key=lambda a: (-a.overlap_pct, a.role_id))[:2]

    def normalize(self, text_en: str, region: Region = "GLOBAL") -> NormalizeResponse:
        roles, skills, resolved = self._lookup_aliases(text_en)
        licences, lic_src = self._licences(region)
        sources = {r.framework for r in roles} | {s.framework for s in skills} | lic_src
        return NormalizeResponse(
            matched_roles=sorted(roles, key=lambda r: r.role_id)[:3],
            skills=sorted(skills, key=lambda s: s.skill_id),
            resolved_aliases=resolved,
            reg_exposure_tags=[],
            estimated_level=3,
            title_inflation_flag="insufficient_signal",
            title_inflation_note="Unavailable in offline Layer-A preview; connect FSI_API_KEY for full analysis.",
            mpc_pitch_card=[],
            applicable_licences=licences,
            optional_cn_ref_code=None,
            attributions=self._attributions(sources),
            data_coverage_note=COVERAGE_NOTE,
        )

    def enhance_jd(self, text_en: str, region: Region = "SG") -> EnhanceResponse:
        prof = self.normalize(text_en, region)
        primary = prof.matched_roles[0] if prof.matched_roles else None
        inferred: list[str] = []
        if primary:
            have = {s.skill_id for s in prof.skills}
            ranked = sorted(
                self._role_skills.get(primary.role_id, {}).items(), key=lambda kv: (-kv[1], kv[0])
            )
            for sid, _ in ranked:
                if sid in have:
                    continue
                row = self.conn.execute("SELECT name FROM skill WHERE skill_id=?", (sid,)).fetchone()
                if row:
                    inferred.append(row["name"])
                if len(inferred) >= 4:
                    break
        title_clause = f'("{primary.title}")' if primary else '("Financial Services")'
        return EnhanceResponse(
            primary_role=primary,
            inferred_level=3,
            explicit_skills=prof.skills,
            inferred_skills=inferred,
            unicorn_alert=None,
            compliance_lint_flags=[],
            applicable_licences=prof.applicable_licences,
            sourcer_handoff=SourcerHandoff(
                hidden_adjacent_titles=self._adjacent(primary.role_id) if primary else [],
                anti_personas=[],
                boolean_string=title_clause,
            ),
            attributions=prof.attributions,
            data_coverage_note=COVERAGE_NOTE,
        )

    def compute_gap(
        self, normalized_profile: dict, target_role_id: str, target_region: str = "SG"
    ) -> GapResponse:
        target = self.conn.execute(
            "SELECT role_id, title, region, framework FROM role WHERE role_id=?", (target_role_id,)
        ).fetchone()
        if target is None:
            raise ValueError(f"Unknown target_role_id: {target_role_id}")

        have_ids = set(normalized_profile.get("canonical_skill_ids") or [])
        for s in normalized_profile.get("skills", []):
            if isinstance(s, dict) and s.get("skill_id"):
                have_ids.add(s["skill_id"])

        req = self._role_skills.get(target_role_id, {})
        total = sum(req.values())
        earned = sum(w for sid, w in req.items() if sid in have_ids)
        score = round(100.0 * earned / total, 1) if total else 0.0

        missing: list[MissingSkill] = []
        for sid, imp in req.items():
            if sid in have_ids:
                continue
            row = self.conn.execute("SELECT name FROM skill WHERE skill_id=?", (sid,)).fetchone()
            missing.append(
                MissingSkill(
                    skill_id=sid,
                    name=row["name"] if row else sid,
                    market_weight=round(imp, 2),
                    weight_tier=_weight_tier(imp),
                    gap_levels=2,
                    trend=0.0,
                )
            )
        missing.sort(key=lambda m: (-m.market_weight, m.skill_id))
        return GapResponse(
            target_role={"id": target["role_id"], "title": target["title"], "region": target["region"]},
            transferability_score=score,
            missing_skills=missing,
            genai_exposure=None,
            reg_control_gaps=[],
            calibration_questions=[],
            anti_bs_probes=[],
            crm_rediscovery_boolean="",
            eeo_template_version="preview-none",
            eeo_disposition_note="",
            adjacent_inspiration=self._adjacent(target_role_id),
            attributions=self._attributions([target["framework"]]),
            data_coverage_note=COVERAGE_NOTE,
        )

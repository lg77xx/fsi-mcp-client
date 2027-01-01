# fsi-mcp-client

**Apache-2.0 thin MCP client & offline Layer-A preview for FSI-Skill-Core.**

Run locally in **offline preview mode** with zero API key or network traffic (open Layer-A SWDA + O\*NET + factual licensing metadata), or set `FSI_API_BASE` + `FSI_API_KEY` to auto-upgrade to the hosted **FSI-Skill-Core** engine (multi-region Layer B weights, institutional Jaccard `unicorn_alert`, Green/Red Flag `anti_bs_probes`, seniority calibration, and versioned compliance templates).

## Install & Run (MCP stdio)

```bash
pip install -e ".[dev]"
pytest -v
fsi-mcp-client
```

### Claude Desktop / Cursor MCP Config

```json
{
  "mcpServers": {
    "fsi-skill-core": {
      "command": "fsi-mcp-client",
      "env": {
        "FSI_API_BASE": "https://engine.7bank.uk",
        "FSI_API_KEY": "optional-leave-blank-for-offline-preview"
      }
    }
  }
}
```

## Offline Preview vs. Hosted Full API

Same tool names, same JSON wire contract (`fsi_mcp_client/contract.py`). Every response includes `data_coverage_note` so callers always know whether empirical Layer B signals were applied.

| Capability | Offline Preview (`preview_layer_a_only`) | Hosted API (`full_layer_a_and_b`) |
| :--- | :--- | :--- |
| Canonical role / skill match (SG SWDA + TechReg + O\*NET tools) | Exact alias lookup | Full engine + title/seniority matching |
| Applicable licences (SG/HK/UK/US/EU\_CH) | Open registry lookup | Track- and domain-gated statutory check |
| `unicorn_alert` (empirical Jaccard co-occurrence) | `null` | Full `SG/HK/US/UK/AU/EU_CH/GLOBAL` (`k>=20, orgs>=5`) |
| `rule_traces` (SoD/conflation, implicit reg rules, bridges) | `[]` | Full deterministic `v1.6.0-techreg` ruleset (33 reg rules, 5 conflation rules, 13 bridges) |
| `transferability_score` weights | Layer-A importance only | Seniority-split multi-region Layer B weights |
| `anti_bs_probes` (Green/Red Flag rubrics) | `[]` | Full domain rubric bank |
| `mpc_pitch_card` / `eeo_disposition_note` | Empty | Versioned server templates |
| `POST /v1/benchmark` | Unavailable | `pro` key + v2 flag only |

## Privacy & License

- **Client code**: [Apache-2.0](LICENSE).
- **Preview database**: `data/fsi_preview.sqlite` (open-licensed Layer A tables only, pinned `.sha256`). See [ATTRIBUTION.md](ATTRIBUTION.md).
- **Strip PII** (names, emails, phones, NRIC/HKID, LinkedIn URLs, employer names) before passing text to any tool.

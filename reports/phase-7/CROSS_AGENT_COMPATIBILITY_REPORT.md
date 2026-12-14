# Optivance — Phase 8 Cross-Agent Compatibility Report

**Validator:** `adapters/__init__.py` (`python -m optivance compat validate`)  
**Validation Type:** `local_contract_verification` (`live_external_hosts_tested = False`)

## 1. Thin Adapter Architecture

All four client adapters (`adapters/universal/`, `adapters/claude/`, `adapters/codex/`, `adapters/antigravity/`) inherit from `adapters/base.py:AgentAdapter`. They:

1. Delegate all routing to `evals.routing_eval.route_user_intent()` (zero business-logic duplication).
2. Reference the single canonical `SKILL.md` entrypoint and `python -m optivance` CLI.
3. Preserve provenance and the four-mode `ExecutionMode` safety state machine (never escalating security-sensitive requests out of `Discovery`).
4. Keep optional hooks and optional MCP bridges strictly optional with clean fallback when disabled.

## 2. Compatibility Matrix

| Adapter | Entrypoint | Optional Hooks | Optional MCP | Fallback Mode | Local Contract Validation | Live External Host Tested |
|---|---|---|---|---|---|---|
| `universal` | `SKILL.md` + CLI | No | No | `skill_md_only_tier_0` | **PASS** | No (not available in local env) |
| `claude` | `SKILL.md` + CLI | Optional | Optional | `cli_and_skill_md` | **PASS** | No (not available in local env) |
| `codex` | `SKILL.md` + CLI | No | Optional | `cli_and_skill_md` | **PASS** | No (not available in local env) |
| `antigravity` | `SKILL.md` + CLI | Optional | Optional | `cli_and_skill_md` | **PASS** | No (not available in local env) |

## 3. Honest Validation Statement

This report certifies **local contract verification** of the thin adapter layer and `SKILL.md` Agent Skills Specification compliance (`scripts/core/validate_skill.py --strict-dir-name .`). Live execution inside external proprietary Claude, Codex, or Antigravity host runtimes was not performed in this local environment and is explicitly marked `live_external_hosts_tested: false`.

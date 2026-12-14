# Optivance `v1.0.0-rc.1` — Repository Release Readiness Checklist

This checklist separates items completed locally from items intentionally reserved for owner approval, branding, and public launch.

## Completed Locally (Phase 9 Engineering Closure)

- [x] All 5 engines and 26 modules implemented and regression-tested (`149/149` strict, `142/142` stdlib-only).
- [x] `P7-REVIEW-01` (1-to-1 precision) and `P7-REVIEW-02` (real `AuditGate` verification) remediated and verified.
- [x] All 16 local ground-truth fixtures (`F01`–`F16`) verified (`16/16` passed, `0` FP, `0` FN, `0` F01 Critical/High FP).
- [x] Held-out routing evaluation verified (`44/45` = `97.78%` >= 90% target).
- [x] All 4 thin agent adapters (`universal`, `claude`, `codex`, `antigravity`) passed local contract verification.
- [x] `pyproject.toml` (`1.0.0rc1`, `dependencies = []`) and `SKILL.md` (`v1.0.0-rc.1`, `851` tokens) aligned.
- [x] Repository hygiene files added (`.gitignore`, `.gitattributes`, `.editorconfig`, `.github/ISSUE_TEMPLATE/`, `.github/PULL_REQUEST_TEMPLATE.md`, `.github/workflows/ci.yml`).
- [x] Documentation completed (`README.md`, `docs/installation.md`, `docs/quickstart.md`, `docs/architecture.md`, `docs/limitations.md`, `CHANGELOG.md`).
- [x] Branding brief (`docs/branding/BRAND_IDENTITY_BRIEF.md`), launch drafts (`docs/launch/LAUNCH_CONTENT_DRAFTS.md`), and landing page brief (`docs/launch/PROJECT_LANDING_PAGE_BRIEF.md`) prepared.
- [x] License guard, secret scan, privacy scan, and strict Agent Skills validation passed.
- [x] `optivance-v1.0-release-candidate.zip` built, extracted to clean `optivance/`, re-validated, and SHA-256 hashed.

## Reserved for Owner Authorization & Remote Setup

- [ ] Initialize Git repository (`git init`) or connect to target GitHub repository (`git remote add origin ...`).
- [ ] Replace `OWNER_PLACEHOLDER` / `<REPOSITORY_URL_PLACEHOLDER>` in `.github/ISSUE_TEMPLATE/config.yml`, `docs/installation.md`, and launch drafts with the final GitHub repository URL.
- [ ] Verify GitHub Actions CI run across Python 3.11, 3.12, and 3.13 on `ubuntu-latest`.
- [ ] Approve GitHub repository description, About text, and Topics list.

## Reserved for Tomorrow's Branding Work

- [ ] Select final logo direction, color palette, and typography from `docs/branding/BRAND_IDENTITY_BRIEF.md`.
- [ ] Generate SVG/PNG logos, favicon set, GitHub social preview (`1280x640`), and README banner.
- [ ] Replace placeholder comments at top of `README.md` with approved visual assets.

## Reserved for Tomorrow's Public Launch

- [ ] Set GitHub repository visibility to Public (owner decision).
- [ ] Create annotated tag `v1.0.0-rc.1` (or `v1.0.0` after CI + branding sign-off) and publish GitHub Release.
- [ ] Review and publish selected announcements from `docs/launch/LAUNCH_CONTENT_DRAFTS.md`.

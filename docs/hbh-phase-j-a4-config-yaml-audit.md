# HBH Phase J-A4 — Config YAML Packaging Audit & Implementation Plan

- **Repository:** `MOERIIHQ/HBH`
- **Branch:** `arena/acaf6318-hbh`
- **Expected HEAD:** `29038da449f65b7f76a218d5838557a702e2b8e9` — actual = expected ✅
- **Scope:** M4 only — Config YAML Packaging
- **Mode:** READ-ONLY audit & planning (no source/`pyproject.toml`/YAML changes, no installs, no commit/push, no PR changes, `~/.hbh` untouched)
- **Date:** 2026-12-13

---

## 1. Executive summary

**M4 is a real, confirmed defect (FAIL), with two independent layers:**

1. **Packaging layer (tested):** `config/default_policy.yaml` is **absent from both the wheel and the sdist** — proven by building both artifacts from an isolated copy. A user installing from any distribution has no copy of the default policy anywhere.
2. **Runtime layer (tested):** the default `policy_path` resolves to **`~/.hbh/config/default_policy.yaml`** (home-based — *not* repo-relative, *not* module-relative), and **`hbh init` does not copy anything into it**. A fresh install + `hbh init` therefore yields `Policy file not found` → `hbh status` reports INVALID and `hbh policy show` errors, **even when run from a full source checkout** (the repo's YAML is never read by any runtime code path).

Net effect: the repository YAML is effectively **dead configuration** — not shipped, not loaded, not materialized. Recommended fix: **Option C (Hybrid)** — ship the YAML as package data and materialize it into `~/.hbh/config/` on first `hbh init` with an exists-guard so user configuration is never overwritten. Implementation is **NOT started** — awaiting explicit approval.

## 2. Pre-flight verification

| # | Check | Result |
|---|---|---|
| 1 | Repository & remote | `origin` → `https://github.com/MOERIIHQ/HBH.git` — PASS |
| 2 | Branch | `arena/acaf6318-hbh` — PASS |
| 3 | HEAD | `29038da449f65b7f76a218d5838557a702e2b8e9` = expected — PASS (no divergence, no forced state) |
| 4 | PR #1 | OPEN, `master` ← `arena/acaf6318-hbh`, 3 commits, untouched — PASS |
| 5 | Working tree | `M core/context_package.py` (M3, uncommitted) + untracked J-A2/J-A3 reports — **expected, not assumed clean** — PASS |
| 6 | M1 | `[tool.setuptools.package-dir] hbh = "."` present — PASS |
| 7 | M2 & M3 status | M2: `discovery/github/` still no `__init__.py` ✓; M3: `core/context_package.py` line 1 = `from __future__ import annotations` ✓ |
| 8 | Laporan J-A1, J-A2, J-A3 | all present in `docs/` — PASS |
| 9 | Backup Phase I-A | bundle + source archive `sha256sum -c` → OK — PASS |

## 3. Struktur konfigurasi

- **All YAML files in repo:** exactly **one** — `config/default_policy.yaml` (368 B). (`config/discovery_config.yaml` referenced by code does **not** exist in the repo.)
- `config/` contains no `__init__.py` → **not a Python package**; not listed in `pyproject` `packages`.
- `core/config.py` — resolves all paths once at startup (home/env/defaults).
- `cli/main.py` — `init`, `status`, `policy show` subcommands.
- `pyproject.toml` — setuptools backend, explicit `packages` (5), `package-dir hbh="."`.
- Modules reading/writing config: `core/config.py` (resolver), `core/policy.py` (policy loader), `discovery/config.py` (discovery loader), `discovery/runtime.py` (calls discovery loader), `cli/main.py` (CLI caller).

## 4. Dependency graph konfigurasi

```
hbh (cli/main.py: run)
├── init        → load_config() → Config.ensure_home()      [mkdir ~/.hbh, ~/.hbh/config]
│               → Database.create → ensure_schema            [NO YAML materialization]
├── status      → load_config() → _check_policy
│               → load_policy(config.policy_path)            [core/policy.py — fail-closed]
└── policy show → load_config() → load_policy(config.policy_path)

Config resolution (core/config.py):
  policy_path = explicit arg  >  $HBH_POLICY_PATH  >  "config/default_policy.yaml"
              → _as_absolute_under_home() → $HBH_HOME/config/default_policy.yaml
              ($HBH_HOME default = ~/.hbh)
  discovery_config_path = ... → $HBH_HOME/config/discovery_config.yaml

discovery/runtime.py:166 → load_discovery_config(config)
              → missing file: log "discovery_config_not_found", continue with 0 sources

Repo asset config/default_policy.yaml → referenced by NO runtime code
  (only tests reference a path *named* default_policy.yaml, under tmp_path)
```

## 5. Hasil audit pyproject

| Item | Finding | Status |
|---|---|---|
| `[build-system]` | `setuptools>=40.8.0`, `setuptools.build_meta` | PASS (observed) |
| `[tool.setuptools]` | explicit `packages = [hbh, hbh.cli, hbh.core, hbh.discovery, hbh.discovery.github]` | PASS |
| `[tool.setuptools.package-dir]` | `hbh = "."` (M1) | PASS — untouched |
| `packages.find` | not used (explicit list) | NOT APPLICABLE |
| `include-package-data` | **absent** (setuptools default `False`) | FAIL (contributing cause) |
| `package-data` | **absent** | **FAIL — root cause of packaging gap** |
| `MANIFEST.in` | **does not exist** | FAIL (contributing cause) |
| `requires-python >=3.14` | present, unchanged | PASS (not modified per rules) |

## 6. Hasil audit wheel dan sdist (TESTED, not estimated)

Method: isolated temp copy of the repo; artifacts built via `setuptools.build_meta.build_wheel/build_sdist` directly (no pip, no installs, no repo changes).

| Artifact | Built | Contains `config/default_policy.yaml`? | Status |
|---|---|---|---|
| Wheel `hbh-0.1.0-py3-none-any.whl` (30 entries) | YES | **NO** (top-level = `hbh`, `dist-info` only) | **FAIL** |
| Sdist `hbh-0.1.0.tar.gz` (40 entries) | YES | **NO** (no `config/` at all) | **FAIL** |
| Editable install | not built (install forbidden) | reasoned: runtime never reads a repo-relative path, so outcome is identical to wheel | BLOCKED (direct test) |
| Fresh environment install | same artifacts as wheel | NO copy of default policy reaches the user | **FAIL** (follows from wheel result) |

**Option A feasibility probe (metadata changed ONLY in the temp copy):** appending `[tool.setuptools.package-data] hbh = ["config/*.yaml"]` to the copy's pyproject → rebuild → **wheel contains `hbh/config/default_policy.yaml` ✓ and sdist contains `hbh-0.1.0/config/default_policy.yaml` ✓**. Repo pyproject verified untouched (`package-data` count = 0).

## 7. Hasil audit runtime (TESTED in isolated `$HBH_HOME` temp home; `~/.hbh` untouched)

| # | Question | Evidence | Status |
|---|---|---|---|
| 1 | Read via repo-relative path? | `policy_path = /tmp/.../fakehome/config/default_policy.yaml`; repo path NOT involved | **NO** |
| 2 | Read via module-relative path? | No `__file__`-based lookup anywhere in `core/config.py` | **NO** |
| 3 | Searched via home directory? | Yes — always `$HBH_HOME/config/...` (default `~/.hbh`) | **YES** |
| 4 | User config overrides default? | Single resolved path + `$HBH_POLICY_PATH` env override (unit-tested); user file *is* the file | PASS |
| 5 | `hbh init` creates default config? | After init: `config dir: []` — **empty**; `default_policy copied? False` | **FAIL** |
| 6 | Initialization idempotent? | 2nd `_cmd_init` → rc 0; `ensure_home` `makedirs(exist_ok=True)`; `ensure_schema` documented idempotent | PASS |
| 7 | Existing user config? | Init never reads/writes YAML → existing file untouched | PASS |
| 8 | User config overwrite risk? | **Currently zero** — nothing ever writes YAML (also why default never appears) | PASS (risk = future guard requirement) |
| 9 | Runs without source repo? | Wheel code imports fine (J-A2), CLI runs, but policy always missing → `load_policy` → `Policy file not found: …` → `status` INVALID, `policy show` errors | **FAIL** |
| 10 | Default found after wheel install? | No — not packaged (§6) and not materialized (Q5) | **FAIL** |

Observed fresh-install sequence (temp home): `init` rc=0 → `_check_policy` = **False** → `load_policy` raises `PolicyFile not found: <home>/config/default_policy.yaml`. Discovery config missing → logs `discovery_config_not_found` and continues with **0 sources** (fail-open, unlike policy's fail-closed).

## 8. Hasil audit test

| Area | Finding | Status |
|---|---|---|
| Config loading | `tests/test_config.py` — path-shape & env-override assertions only; **no file-existence assertion** | partial coverage |
| Default policy | `tests/test_policy.py` uses its own tmp fixtures; **never touches repo `config/default_policy.yaml`**; has `test_missing_file_raises` (L254) | unit-covered, integration gap |
| Initialization | **NO tests for `_cmd_init` / CLI at all** (`grep _cmd_init\|cli.main` → none) | **FAIL (gap)** |
| Missing configuration | policy: unit-tested; discovery missing: **no test** | partial |
| Custom configuration | env overrides tested (`HBH_*`) | PASS (unit) |
| YAML parsing | covered in `test_policy.py` / `test_discovery_config.py` | PASS (unit) |
| Package installation | **NO installation/wheel/sdist/importlib.resources tests exist** | **FAIL (gap)** |
| Checkout-structure reliance | tests import `hbh.*`; 3 files `sys.path.insert` the repo root; `import hbh` unresolvable from checkout on case-sensitive FS | environment-dependent |
| Suite execution | pytest not installed; install forbidden | **BLOCKED** |

## 9. Risiko yang ditemukan

1. **R1 (confirmed):** wheel/sdist users have no default policy → `hbh status` permanently INVALID out-of-the-box. Severity: high (fail-closed CLI is unusable after install).
2. **R2 (confirmed):** even source-checkout users hit the same wall — `init` never materializes the repo YAML; no README/setup instruction exists anywhere.
3. **R3:** `discovery_config.yaml` has **no template in the repo at all**; discovery silently runs with 0 sources when missing (fail-open) — separate scope decision, not covered by M4's single-YAML mandate.
4. **R4:** any future init-time copy **must exists-guard**, or it could overwrite a user's hand-edited policy (currently zero risk because nothing writes; the fix introduces the risk if done naively).
5. **R5:** `test_config.py` path-shape assertions give false confidence (they pass while the file never exists).
6. **R6:** no CLI/init/installation tests → regressions in this area are invisible to CI.

## 10. Perbandingan opsi A, B, C

| Criterion | **A — Package data** | **B — Resource loading** (`importlib.resources`) | **C — Hybrid (A + guarded copy at init)** |
|---|---|---|---|
| Changes needed | `pyproject.toml` only | pyproject (package-data required) + loader code (`core/policy.py` or `core/config.py`) | pyproject + `cli/main.py` (`_cmd_init`) + small resource helper + tests |
| Compatibility with M1 | additive section only; `package-dir` untouched | same | same |
| Python minimum | fine (≥3.7 semantics) | `importlib.resources.files()` needs ≥3.9 — OK vs `>=3.14` | same as B |
| Editable install | file present in-place at `hbh/config/…` → works | works (resource resolves to repo file) | works |
| Wheel install | file inside wheel ✓ (tested in probe) | file inside wheel ✓ + readable at runtime | file inside wheel ✓ + materialized at init |
| sdist | included ✓ (tested in probe) | same | same |
| User-config loss risk | none (no writes) | none (read-only) | **introduced** — mitigated by exists-guard (never overwrite) |
| Maintenance | trivial | low; loader must handle missing resource | low; copy logic + guard must be tested |
| Migration | none | none | none (guard makes it no-op for existing users) |
| Tests required | artifact-content test | resource-read test + missing-resource behavior | init-copies, init-no-overwrite, status-after-init, artifact-content |
| **Alone sufficient?** | **NO** — ships the file but runtime still points at an empty home path | **Partially** — fixes reading, but changes fail-closed semantics (silent bundled fallback) or still needs a materialization story for the path-based loader | **YES** — ships *and* materializes while preserving `load_policy`'s strict fail-closed contract |

## 11. Rekomendasi solusi

**Primary: Option C (Hybrid)** — with Option A's package-data configuration as its foundation.

Technical reasons:
1. It is the only option that closes the *tested* end-to-end gap: after `hbh init`, `~/.hbh/config/default_policy.yaml` exists → `status` → Policy OK, `policy show` works — without requiring the user to possess the source tree.
2. It preserves `load_policy`'s documented fail-closed contract ("never silently falls back to an arbitrary default") — no new fallback semantics; the loader stays untouched.
3. The exists-guard keeps overwrite risk at zero (matches current observed behavior where init never writes YAML), and needs no migration for existing users.
4. Package-data (A) was empirically validated to fix both wheel and sdist inclusion with a single additive pyproject section.

Option B remains a valid fallback if materialization is later rejected (e.g., read-only `~/.hbh` environments), at the cost of changing load-time semantics.

## 12. Rencana implementasi terperinci (NOT executed — awaiting approval)

1. **`pyproject.toml`:** append `[tool.setuptools.package-data]` with `hbh = ["config/*.yaml"]`. Do not touch M1 `package-dir`, `packages`, or `requires-python`.
2. **`cli/main.py` — `_cmd_init`:** after `config.ensure_home()`, materialize the default policy:
   - target = `os.path.join(config.home, "config", "default_policy.yaml")`
   - if target does **not** exist → copy bytes from the package resource (`importlib.resources.files("hbh") / "config" / "default_policy.yaml"`)
   - if it exists → leave untouched (guard), optionally log "existing policy preserved"
   - keep init idempotent (verified idempotency must remain).
3. **Resource helper** (small, in `cli/main.py` or `core/config.py` — decide at implementation; prefer keeping `core/policy.py` untouched).
4. **Tests (new):**
   - `tests/test_cli_init.py`: init materializes default policy into a temp `HBH_HOME`; second init does not overwrite a modified policy; `load_policy` succeeds after init; `ensure_home` behavior unchanged.
   - artifact test (optional, needs build tooling): wheel/sdist contains `hbh/config/default_policy.yaml`.
5. **Validation:** rebuild wheel+sdist from temp copy → assert YAML present; temp-home e2e (init → status → Policy OK → policy show); no-overwrite probe; full pytest suite in an environment with dev extras (currently BLOCKED here).

## 13. Daftar file yang perlu diubah (saat implementasi M4 disetujui)

- `pyproject.toml` — additive `package-data` section only
- `cli/main.py` — `_cmd_init` materialization + guard
- `tests/test_cli_init.py` — new (and optionally an artifact test file)
- (possibly) `core/config.py` — only if the resource helper is placed there

## 14. Daftar file yang tidak boleh diubah

- `core/policy.py` (fail-closed contract), `config/default_policy.yaml` (content), `requires-python`, M1 `package-dir`, M2 (`discovery/github/` — no `__init__.py`), M3 (`core/context_package.py`), discovery runtime semantics, YAML config in general, backups (`/home/user/hbh-backup/`), prior reports (J-A1/J-A2/J-A3), PR #1, git history.

## 15. Strategi validasi

1. Temp-copy build → wheel zip entry `hbh/config/default_policy.yaml` present; sdist entry present.
2. Temp `$HBH_HOME` e2e: `init` → file exists → `load_policy` OK → `_check_policy` True → `policy show` renders.
3. Overwrite guard: pre-create modified policy → `init` → content byte-identical.
4. Idempotency: double init → rc 0 both times, single file.
5. Regression: existing unit suites (config/policy/discovery) still pass in a pytest-enabled environment.
6. Editable smoke (when installs allowed): resource resolves to in-repo file.

## 16. Status akhir fase

**COMPLETE** — all configuration flows traced and exercised; wheel/sdist packaging verified by actual builds (FAIL documented); runtime behavior tested in an isolated home; user-config-loss risk evaluated (currently zero; guard required for fix); recommendation evidence-backed; implementation plan has clear file and test boundaries; **no source code changed** (only this report created, left uncommitted).

Known BLOCKED items (documented, not silently passed): direct editable-install test (installs forbidden), pytest suite execution (pytest not installed; install forbidden).

**M4 not implemented. M5 not started.**

---

*End of Phase J-A4 audit report.*

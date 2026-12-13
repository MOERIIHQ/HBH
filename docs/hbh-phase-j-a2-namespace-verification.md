# HBH Phase J-A2 — Namespace Package Verification

- **Mode:** READ-ONLY (no source/`pyproject.toml` changes, no `__init__.py` added, no installs, no commit/push, no PR changes, no backup deletion)
- **Target:** M2 — `discovery/github/`
- **Repository:** `MOERIIHQ/HBH`
- **Branch:** `arena/acaf6318-hbh` (HEAD `29038da449f65b7f76a218d5838557a702e2b8e9`)
- **Date:** 2026-12-13

---

## 1. Pre-flight

| Check | Result |
|---|---|
| Branch | `arena/acaf6318-hbh` — PASS |
| HEAD | `29038da` (docs) ← `98c5559` (M1 fix) ← `e39352d` (Phase H/I/I-A) — PASS |
| PR #1 | OPEN, base `master` ← head `arena/acaf6318-hbh`, 3 commits, tracking in sync — PASS |
| Remote | `origin` → `https://github.com/MOERIIHQ/HBH.git` — PASS |
| M1 intact in `pyproject.toml` | `[tool.setuptools.package-dir] hbh = "."` + `packages = [... "hbh.discovery.github"]` present — PASS |
| Unapproved changes | working tree clean (`git status --porcelain` empty) — PASS |
| Backup intact | `/home/user/hbh-backup/`: bundle `sha256sum -c` → OK; source archive `sha256sum -c` → OK — PASS |
| Tooling (no new installs) | Python 3.11.2, wheel 0.38.4, setuptools 66.1.1; `build` module absent (sdist frontend unavailable; wheel via `pip wheel --no-build-isolation` as in J-A1) |

No git reset, checkout, or other git mutation was performed.

## 2. Isolated wheel build

- Temp copy at `/tmp/hbh-ja2-*/src/` (repo structure preserved, `.git` excluded from the copy only; main repo untouched).
- M1 (`package-dir`) present in the copy — verified before build.
- `requires-python` lowered `>=3.14` → `>=3.11` **only in the temp copy** (main repo unchanged).
- Build: `python3 -m pip wheel --no-build-isolation --no-deps` with existing tooling.
- **Result:** `hbh-0.1.0-py3-none-any.whl`, 56,944 B, sha256 `c89b32c299ca68cae9b10d6a1f8076b412077eeae2de69a97d6906f92bdeccff` — SUCCESS.

## 3. Artifact inspection (file-level, exact ZIP entries)

30 total entries. Explicit per-file checks (not directory-presence inference):

| Required entry | Result |
|---|---|
| `hbh/discovery/__init__.py` | **PASS** (present as exact zip entry) |
| `hbh/discovery/github/adapter.py` | **PASS** (16,443 B) |
| `hbh/discovery/github/http_client.py` | **PASS** (6,652 B) |
| `hbh/discovery/github/metadata_adapter.py` | **PASS** (10,488 B) |

- `hbh/discovery/github/` contains **exactly** the three modules and **no `__init__.py`** (as expected for the M2 subject).
- No `__pycache__` / `.pyc` contamination in the wheel.

## 4. Import tests (wheel extraction, `PYTHONPATH`-only)

Method: wheel extracted to a fresh temp dir; tests run from a neutral temp cwd with `PYTHONPATH` = extraction dir; **origin assertions require every `hbh` module's `__file__` to start with the extraction path**. The `/home/user/HBH` checkout was NOT on `sys.path` (its directory-name casing differs from the package name, per spec).

### Test A — `import hbh` (no stub)
- **OK** → `/tmp/hbh-ja2-*/extract/hbh/__init__.py` (origin in extraction ✓)

### Test B — `import hbh.discovery` (no stub)
- **FAIL:** `ModuleNotFoundError: No module named 'yaml'`
- **Cause: dependency/environment, NOT namespace.** `PyYAML>=5.0` is a *declared* dependency (`pyproject.toml` line 11) but is not installed in this environment; installing dependencies is forbidden by this phase. `yaml` is imported by `hbh/discovery/config.py` (function-level usage only) and `core/policy.py`.
- Classification: isolated from the namespace question per spec §4.

### Test C — full chain with documented in-memory `yaml` stub
A minimal `yaml` stub was injected into `sys.modules` **in-memory inside the test process only** (no file written, no package installed, nothing added to the repo) solely to bypass Test B's dependency gap and let the import chain reach the namespace package under test:

| Import | Result | Module origin |
|---|---|---|
| `hbh` | **OK** | `…/extract/hbh/__init__.py` |
| `hbh.discovery` | **OK** | `…/extract/hbh/discovery/__init__.py` |
| `hbh.discovery.github` | **OK** | **namespace portion: `__file__ = None`**, `__path__ = […/extract/hbh/discovery/github]` |
| `hbh.discovery.github.http_client` | **OK** | `…/extract/hbh/discovery/github/http_client.py` |
| `hbh.discovery.github.adapter` | **OK** | `…/extract/hbh/discovery/github/adapter.py` |
| `hbh.discovery.github.metadata_adapter` | **OK** | `…/extract/hbh/discovery/github/metadata_adapter.py` |

- **Origin audit:** every loaded `hbh*` module came from the wheel extraction — none from the checkout or site-packages (`find_spec('hbh')` in site-packages: `None`).
- **Namespace structure:** `hbh.discovery.github.__file__ is None`; its `__path__` points at the extraction dir; no `__init__.py` in that directory → confirmed PEP 420 namespace package.
- **Functional smoke:** public attributes resolve in all three modules (`GitHubHTTPClient`, `GitHubHTTPResponse`, `GitHubHTTPError`, `AdapterResult`, `AdapterStatus`, `BountyCandidate`, `ADAPTER_CONTRACT_VERSION`, …). GitHub modules use **stdlib only** (json, re, time, dataclasses, typing, os, urllib, datetime).

## 5. M2 decision: **A — preserve namespace package**

Evidence:
1. The wheel ships all three `github/` modules as exact zip entries (§3).
2. With the files present, `import hbh.discovery.github` succeeds with `__file__ = None` — textbook PEP 420 namespace behavior (§4).
3. All three GitHub submodules import and expose their public API from the extraction (§4).
4. No packaging or import failure is attributable to the absence of `__init__.py`; the only failure encountered (Test B) is a missing declared dependency in this environment.

→ **No file needs to be added.** Option B (regular package) is NOT applied (and not permitted automatically by this phase).

## 6. Risks & recommendations

1. **PyYAML not installed in the verification environment** — expected under the no-install constraint; production installs receive it via declared `dependencies`. Not an M2 issue.
2. **Import-time coupling:** `hbh/discovery/__init__.py` eagerly imports `config`, which imports `yaml` — any consumer importing `hbh.discovery` needs PyYAML present. Declared, but worth noting for minimal-install scenarios (future optional hardening: lazy import).
3. **Namespace portion under a regular parent:** mixed regular (`hbh.discovery`) + namespace (`github`) is fully supported on Python ≥3.3; target `requires-python >=3.14` is safe. Tested here on 3.11.2 (build-env constraint only).
4. **M2 status:** verification complete → M2 is resolved as *namespace preserved*; the J audit's "add `__init__.py`" option is unnecessary for correctness. If strict-regular packaging is ever desired (e.g., for tooling that assumes regular packages), it remains an optional, separately-approved change.
5. **Not tested:** sdist path (no `build` frontend available — same limitation as J-A1); wheel path fully covered.

## 7. Cleanup & main-repo verification

- Temp artifacts (`/tmp/hbh-ja2-*`) removed after testing.
- Main repository verified unchanged: `git status --porcelain` empty; HEAD still `29038da`; M1 intact; no `__init__.py` added; no commit/push; PR #1 untouched; backup checksums OK.
- This report is left **uncommitted** per spec.

---

**Overall status: PASS** — namespace question is cleanly distinguishable from the dependency gap; M2 decision = **A (preserve namespace package)**.

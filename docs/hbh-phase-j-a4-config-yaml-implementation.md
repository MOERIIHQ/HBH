# HBH Phase J-A4-I — Config YAML Packaging & Hybrid Initialization Implementation

- **Repository:** `MOERIIHQ/HBH`
- **Branch:** `arena/acaf6318-hbh`
- **Expected HEAD:** `29038da449f65b7f76a218d5838557a702e2b8e9` — actual = expected ✅
- **Scope:** M4 only — Option C (Hybrid)
- **Mode:** Controlled implementation and verification
- **Date:** 2026-12-13

---

## 1. Tujuan implementasi

Close the two confirmed J-A4 defects: (1) `config/default_policy.yaml` missing from wheel/sdist, and (2) `hbh init` never providing the default policy to users — via Option C: package resource + atomic, never-overwrite provisioning at init, preserving `core/config.py` path contract and `core/policy.py` fail-closed semantics.

## 2. Pre-flight verification

| # | Check | Result |
|---|---|---|
| 1 | Remote | `origin` → `MOERIIHQ/HBH` — PASS |
| 2 | Branch | `arena/acaf6318-hbh` — PASS |
| 3 | HEAD | `29038da…fbac4` = expected — PASS |
| 4 | PR #1 | OPEN, `master` ← branch, 3 commits, untouched — PASS |
| 5 | Working tree | pre-existing: `M core/context_package.py` (M3) + 3 untracked reports — **recognized as pre-M4, not new** — PASS |
| 5b | **Baseline diff saved** pre-implementation (`git diff` captured; M4 delta later isolated) | PASS |
| 6 | M1 | `[tool.setuptools.package-dir] hbh = "."` — PASS |
| 7 | M2 | `discovery/github/` without `__init__.py` — PASS |
| 8 | M3 | `core/context_package.py` line 1 future import present — PASS |
| 9 | Reports J-A1…J-A4 | all present — PASS |
| 10 | Backup Phase I-A | both `sha256sum -c` → OK — PASS |

No reset/checkout/forced state performed.

## 3. File yang diubah (M4 delta vs baseline)

| File | Change |
|---|---|
| `pyproject.toml` | +5 lines: `[tool.setuptools.package-data]` section |
| `cli/main.py` | +93 lines: `ProvisioningError`, resource reader, atomic `_provision_default_policy()`, wiring in `_cmd_init`, status output |
| `tests/test_cli_init.py` | **new** (201 lines): T1–T7 |

**Unchanged (verified):** `core/config.py`, `core/policy.py`, `core/context_package.py` (M3 diff byte-identical to baseline), `config/default_policy.yaml`, discovery modules, `requires-python`, dependencies, M1 `package-dir`, M2 namespace, backups, PR #1.

## 4. Perubahan package-data

```toml
# M4: ship the default policy as an in-package resource
# (hbh/config/default_policy.yaml) so wheel/sdist installs can provision it.
[tool.setuptools.package-data]
hbh = ["config/default_policy.yaml"]
```

Format exactly as specified; no structural check disproved it (probe in J-A4 already validated; re-validated here against the real change). `[tool.setuptools.package-dir] hbh = "."` preserved; no `config/__init__.py` created; no user/local/secret files included.

## 5. Mekanisme resource loading

```python
from importlib.resources import files as resource_files
resource_files("hbh").joinpath("config", "default_policy.yaml").read_bytes()
```

- Correct `importlib.resources.files()` API (Python ≥3.9; compatible with `requires-python >=3.14`).
- Availability is checked by the call itself; any failure → `ProvisioningError("default policy resource unavailable: …")`; empty payload also rejected ("bundled default policy resource is empty").
- Verified resolvable from: source checkout (via `package_dir` mapping) **and** extracted wheel.

## 6. Mekanisme atomic no-overwrite provisioning

`_provision_default_policy(config)` in `cli/main.py`, target = **`config.policy_path`** (existing contract — honors `$HBH_HOME`/`$HBH_POLICY_PATH`; no second path invented):

1. **Fast path:** target exists → return `"exists"`, zero writes (user file can never be touched, even if the publish layer is broken).
2. Read resource bytes; reject empty.
3. `tempfile.mkstemp(dir=target_dir)` — temp in the **same directory** (same filesystem ⇒ hard-link semantics guaranteed).
4. Write, `flush()`, `os.fsync()`, close.
5. **`os.link(tmp, target)`** — atomic publish that *fails if the target exists* (never overwrites; `os.replace()` deliberately NOT used).
6. `FileExistsError` → concurrent initializer won → keep its target, return `"exists"`.
7. `finally:` always `os.unlink(tmp)` — temp removed on success, race, and failure.
8. Any other `OSError` (incl. FS without hard-link support, EROFS, ENOSPC) → `ProvisioningError`, target never created empty, never modified.

**OS/filesystem compatibility:** `os.link` is supported on POSIX (all major FS) and Windows NTFS (Vista+). Filesystems lacking hard links make provisioning **fail loudly** (spec §5.2: mechanism that cannot be guaranteed → do not claim success) — no unsafe fallback is attempted.

**Wiring in `_cmd_init`:** after `ensure_home()` (dir guaranteed), **before** database creation (fail-fast), on `ProvisioningError` → `ERROR: default policy provisioning failed: …` on stderr, **return 1**, no success claim. Success prints one extra line: `Policy: default written to …` or `Policy: existing configuration preserved at …` (clear reporting per §5.1.6).

## 7. Error handling

- Resource missing/empty → informative `ProvisioningError`; **no empty config file** (T5 proved: target absent after failure).
- Publish failure → error with path + OS reason; temp cleaned (T6a proved: config dir empty after failure).
- Existing target → **not an error**; logged as preserved (T2/T6b).
- CLI follows existing convention (stderr `ERROR: …`, exit 1) — same style as database-init failure.

## 8. Test yang ditambahkan

`tests/test_cli_init.py` — follows existing suite conventions (`pytest`, `monkeypatch`, `tmp_path`, `hbh.*` imports):

| ID | Test | Coverage |
|---|---|---|
| T1 | `test_t1_first_init_provisions_default` | init creates file, byte-identical to resource |
| T2 | `test_t2_existing_user_config_not_overwritten` | custom bytes survive init |
| T3 | `test_t3_provisioning_idempotent` | `created`→`exists`, no change, no temp leftovers |
| T4 | `test_t4_concurrent_provisioning_single_winner` | 8 barrier-synchronized threads → exactly 1 `created`, 7 `exists`, valid target, no leftovers |
| T5 | `test_t5_missing_resource_fails_clearly` | `ProvisioningError`("resource unavailable"), no empty file, `_cmd_init` → rc 1 + stderr message |
| T6 | `test_t6_filesystem_error_reported_and_cleaned` | (a) fsync failure → error + temp cleaned + no target; (b) existing user file + broken `os.link` → `exists`, bytes intact |
| T7 | `test_t7_policy_loader_finds_provisioned_file` | after init: `cfg.policy_path` is the provisioned file; real `load_policy()` resolves it |

## 9. Hasil pytest

**BLOCKED** — `python3 -m pytest` → `No module named pytest`; installation forbidden. Tests were **not** run under pytest and no pytest PASS is claimed.

**Alternative validation executed** (documented harness: in-memory `yaml` stub in `sys.modules` *only* to satisfy `cli.main`'s transitive import of `hbh.core.policy`; provisioning logic is yaml-independent; all runs from **wheel-extracted code**, temp homes, `~/.hbh` untouched):

| Test | Alternative result |
|---|---|
| T1 | **PASS** — init rc 0, `Policy: default written to …`, file == resource (sha256 match, 368 B, identical to repo file) |
| T2 | **PASS** — user bytes preserved after init |
| T3 | **PASS** — `created`→`exists`, identical bytes, `leftovers=[]` |
| T4 | **PASS** — `['created', exists×7]`, target valid, no leftovers |
| T5 | **PASS** — `ProvisioningError: default policy resource unavailable: gone`, target not created; init → rc 1 + stderr |
| T6 | **PASS** — (a) `failed to publish … [Errno 30]`, dir empty after; (b) `exists`, user bytes intact |
| T7 | **PARTIAL** — real PyYAML absent (dependency). Loader *found* the provisioned file (error was `must contain a YAML mapping` — stub parse — **not** `Policy file not found`), proving provisioning path ≡ loader path. Full YAML parse BLOCKED. |

## 10. Hasil wheel verification — **PASS (tested)**

Built from updated repo via `setuptools.build_meta` (temp copy; **no metadata adjustment needed** — `build_meta` does not enforce `requires-python`, so the documented 3.11 workaround was unnecessary):

- Wheel `hbh-0.1.0-py3-none-any.whl` contains **`hbh/config/default_policy.yaml`** ✓
- M2 check in wheel: `hbh/discovery/github/__init__.py` **absent** ✓
- Extracted-wheel runtime: `import hbh` ✓ → resource accessible ✓ → YAML bytes 368, **identical to repo canonical file** ✓ → provisioning on temp home from **wheel code** ✓ → provisioned == resource ✓ → no temp leftovers ✓ → user-file preserved ✓ → T5 failure path ✓ (§9).

## 11. Hasil sdist verification — **PASS (tested)**

- `hbh-0.1.0.tar.gz` contains `hbh-0.1.0/config/default_policy.yaml` ✓
- **sdist→wheel round-trip actually performed:** extracted sdist → built wheel from it via `build_meta` → that wheel contains `hbh/config/default_policy.yaml` ✓ (not merely an archive-content inspection).

## 12. Hasil runtime test

See §9 (T1–T7) and §10 — executed from distribution artifacts in isolated temp homes. `~/.hbh` never created/touched. Fresh-install flow now ends with `Policy: default written to …` (previously: silent missing policy → INVALID).

## 13. Hasil regression test

| Item | Result |
|---|---|
| M1 `package-dir` | intact; wheel builds with `hbh/__init__.py` at root — PASS |
| M2 namespace | repo + wheel: no `discovery/github/__init__.py` — PASS |
| M3 | `core/context_package.py` diff **byte-identical to pre-M4 baseline** — PASS |
| M4 delta isolation | vs baseline, changed files = `pyproject.toml` + `cli/main.py` only (+ new untracked test/report) — PASS |
| YAML content | `config/` untouched — PASS |
| `core/policy.py` / `core/config.py` / discovery | not modified — PASS |
| `requires-python` / dependencies | unchanged (`>=3.14`, `PyYAML>=5.0`) — PASS |
| User config | `~/.hbh` absent/untouched — PASS |
| PR #1 | OPEN, 3 commits, untouched — PASS |
| No commit/push | PASS |
| Backups | both checksums OK — PASS |

## 14. Risiko tersisa

1. **Pytest suite not executed** (environment) — tests are written and equivalent assertions passed, but official run pending a pytest-enabled env.
2. **T7 full policy validation blocked** (PyYAML absent) — path wiring proven; content-parse validation pending.
3. **Hard-link dependency:** filesystems without `os.link` fail provisioning loudly (by design). No silent fallback — documented operational constraint.
4. **`HBH_POLICY_PATH` interaction:** init provisions to whatever path the config resolves (existing contract). A user pointing it at a custom missing path receives the default there — follows spec ("ikuti mekanisme konfigurasi yang sudah ada") but worth user awareness.
5. **Discovery config template still absent** (J-A4 R3) — out of M4 scope, unchanged.
6. Temp-file durability: fsync of file done; directory fsync not performed (crash-window is a zero-length temp file only — target is either fully present or absent).

## 15. Diff summary

```
 pyproject.toml          |  5 +++   (+ package-data section)
 cli/main.py             | 93 +++++++++++++++++++++++++++++++ (provisioning + wiring)
 core/context_package.py |  2 ++   (M3 — pre-existing, unchanged by M4)
 tests/test_cli_init.py  | new     (T1–T7)
 docs/hbh-phase-j-a4-config-yaml-implementation.md | new (this report)
```
Tracked-file totals vs HEAD: 3 files changed, 100 insertions(+) — of which M4 = `pyproject.toml` + `cli/main.py`.

## 16. Status M4

**PARTIAL** — implementation complete and all artifact/runtime validations passed (wheel ✓, sdist ✓, sdist→wheel ✓, T1–T6 alternative PASS, T7 path-wiring PASS), with two environment-blocked items per §11 criteria: **pytest unavailable** (suite written but not officially run) and **T7 full policy parse blocked by missing PyYAML**. Nothing is BLOCKED at the mechanism level: no-overwrite guarantee proven (atomic `os.link` + fast path + tests), resource access consistent from checkout and wheel, scope respected (zero out-of-scope changes), no user-config risk introduced.

## 17. Rekomendasi tahap berikutnya

1. Run `pytest tests/test_cli_init.py` + full suite in an env with `PyYAML`/`pytest` (dev extras) to clear PARTIAL → COMPLETE.
2. User decision on **M5** (`requires-python >=3.14` — currently blocking normal pip installs on Python ≤3.13) — do not start without explicit approval.
3. Separate scope candidate: discovery-config template (J-A4 R3).

---

*End of Phase J-A4-I implementation report. Uncommitted per spec. STOP after J-A4-I.*

---

# Final Integration Verification & Closure (Phase J-A4-V)

**Mode:** READ-ONLY verification; only this report file updated. Date: 2026-12-13.

## FV-1. Pre-flight
- Remote `origin` → `MOERIIHQ/HBH` ✓ · branch `arena/acaf6318-hbh` ✓ · backups both OK ✓ · M1 (`package-dir`) ✓ · M2 (namespace, no `__init__.py`) ✓ · M3 (future import) ✓ · M4 (`package-data` + `_provision_default_policy`) ✓ · reports J-A1…J-A4-I present ✓ · PR #1 OPEN, untouched ✓.
- **HEAD deviation investigated (not forced):** expected `29038da`, actual `13c3fc6`. Delta = exactly the 3 commits created by the user's explicit "open a pull request" request (`950ae97` M3, `a02446b` M4, `13c3fc6` docs) — no unexpected content; working tree clean (the spec's "M3/M4 uncommitted" note is outdated). State accepted as-is.

## FV-2. Pytest
`python3 -m pytest --version` → `No module named pytest` → **BLOCKED** (installation forbidden by spec). **No pytest PASS claimed.**

## FV-3. YAML resource verification — PASS (tested)
- Wheel rebuilt from working copy (temp copy; `build_meta` needs no metadata adjustment): contains `hbh/config/default_policy.yaml`, **byte-identical to repo** (sha256 `2a09dffe3f17ed09`, 368 B).
- Resource readable via `importlib.resources.files("hbh").joinpath("config", "default_policy.yaml")` from extracted wheel.

## FV-4. Policy parsing — PASS (full parse, no stub)
- Real **PyYAML 6.0.4** installed via `pip install --target /tmp/…/deps` — **temp target only, main environment untouched** (documented per §6 allowance; main env still raises `ModuleNotFoundError: yaml` afterward).
- `load_policy(<provisioned path>)` → **`Policy` object formed**: `version: 1`, `hard_reject = [repo_inaccessible, license_missing, estimated_size_kb]`, `human_gate = [credential_write_required, touches_auth_code, touches_crypto_code, force_push]`, zero config errors. **No YAML stub used for this claim.**

## FV-5. Isolated wheel testing — PASS
From wheel extraction (provenance asserted: module path under `/tmp/…/whl`, **not** the checkout): `import hbh` ✓ → resource ✓ → `hbh init` with temp `HBH_HOME` rc=0 → `Policy: default written to …` ✓ → materialized file exists under temp home ✓ → full `load_policy` parse ✓. Wheel never installed to the main environment (extraction + `PYTHONPATH` only).

## FV-6. User configuration preservation — PASS
All on temporary HOMEs; `~/.hbh` never touched.
| Test | Result |
|---|---|
| T1 target missing | **PASS** — created, bytes == resource |
| T2 target exists | **PASS** — custom bytes identical after init, message "preserved" |
| T3 repeated init | **PASS** — rc 0/0, unchanged, no leftovers |
| T4 concurrency (8 threads) | **PASS** — exactly 1 `created` + 7 `exists`, target valid, no temps |
| T5 resource missing | **PASS** — rc=1, stderr `ERROR: default policy provisioning failed: …`, no success claim, no file created |

## FV-7. Filesystem edge cases
- **T6 target is a DIRECTORY — FINDING (not fixed, per §9):** `os.path.exists()` fast-path reports `"exists"` → init rc=0 prints "existing configuration preserved", while `load_policy()` correctly rejects (`Policy file not found`, its `is_file()` check). No data loss (directory untouched; no overwrite possible), but **init's success message is misleading in this squatting scenario**. Root cause: `exists()` vs `is_file()` in `_provision_default_policy`. **Requires separate approval to change** (likely fix: fast-path `os.path.isfile(target)` + treat non-file existing path as an explicit provisioning error).
- **T7 target unwritable (simulated `os.link` → EACCES, no chmod, no user files touched):** **PASS** — `ProvisioningError` with path + OS reason, temp cleaned, no target created, exit path returns 1.

## FV-8. Regression checks — all PASS
M1 `package-dir` intact ✓ · M2 no `discovery/github/__init__.py` (repo & wheel) ✓ · M3 diff vs `29038da` **identical to baseline** (`+from __future__ import annotations` + blank) ✓ · M4 YAML in **wheel ✓ and sdist ✓** (sdist rebuilt this phase) ✓ · `requires-python >=3.14` unchanged ✓ · `PyYAML>=5.0` unchanged ✓ · `core/policy.py`/`core/config.py`/`config/` untouched since `29038da` ✓ · zero source changes during this verification phase ✓.

## FV-9. Error-handling assessment (read-only audit of `_provision_default_policy`)
| Aspect | Assessment |
|---|---|
| `exists()` vs `is_file()` | **Weakness (FV-7 T6)** — directory/symlink-squat treated as valid existing config in the fast-path |
| Race condition | Closed: TOCTOU on fast-path neutralized by atomic `os.link` → `FileExistsError` → "exists" (T4: 1 winner/7 exists) |
| Atomic publication | ✓ temp-in-same-dir + hard-link; target never partially visible; `os.replace` correctly avoided |
| Temp cleanup | ✓ `finally` unlink verified on success, race, and failure (T4/T6/T7) |
| Permission errors | ✓ wrapped as `ProvisioningError` with path + errno (T7) |
| Hard-link support | Absent → fails loudly, no unsafe fallback (by design) |
| Resource read errors | ✓ "resource unavailable" + no empty file (T5) |
| Propagation / exit code | ✓ stderr `ERROR: default policy provisioning failed: …`, return 1 **before** any success output; success = 0 with explicit Policy status line |

One finding only (T6) — reported for separate approval, not remediated in this phase.

## FV-10. Outstanding limitations
1. **pytest suite never run** (blocked; tests written in J-A4-I, equivalent assertions executed manually across J-A4-I/J-A4-V).
2. **T6 directory-squat reporting weakness** — awaiting separate approval.
3. Discovery-config template still absent (J-A4 R3, out of M4 scope).
4. `gh pr edit` title update still blocked by GitHub Projects-classic API deprecation (cosmetic).

## FV-11. Final M4 status: **PARTIAL**
All §11 COMPLETE-level evidence achieved: wheel+sdist verified, **full YAML parse + Policy object formed (real PyYAML)**, isolated-wheel init works, user config preserved (T1–T5), edge cases exercised (T6 finding documented, T7 pass), M1–M3 regression-free, zero source changes during verification. **PARTIAL** solely because the official pytest run remains environment-blocked (explicitly not claimed as pass) plus the T6 finding pending separate approval.

**STOP after Phase J-A4-V. M5 not started. No commits/pushes/PR changes made in this phase.**

---

# Phase J-A4-F — Target Validation Correction

**Mode:** Controlled implementation + verification · Date: 2026-12-13 · Scope: M4 T6 correction only.

## F1. Temuan awal T6 (dari J-A4-V)
Fast-path `os.path.exists(target)` classified a **directory** squatting `config.policy_path` as "existing configuration": `hbh init` returned 0 and printed "existing configuration preserved", while `load_policy()` subsequently failed (`is_file()` → "Policy file not found") — a **false success**.

## F2. Root cause
`_provision_default_policy` used a bare `os.path.exists()` check (follows symlinks, True for directories) and its `FileExistsError` handler unconditionally returned `"exists"` — neither path validated that the occupant is a regular file.

## F3. Correction plan
1. Add `_classify_policy_target()` → `"file" | "dir" | "other" | "absent"` (`isdir` → dir incl. symlink-to-dir; `isfile` → file incl. symlink-to-file, consistent with `load_policy`'s `is_file()`; `lexists` → other, catching **broken symlinks** that `exists()` misses but `os.link` would hit with EEXIST; else absent).
2. Fast-path: `file` → `"exists"` (preserve, zero writes); `dir`/`other` → explicit `ProvisioningError`.
3. `FileExistsError` handler **re-classifies** instead of blind `"exists"`: file → preserve; dir/other/absent → explicit error (no false success under race).
4. Untouched: resource read, mkstemp-in-target-dir, write/flush/fsync, `os.link` atomic publication (no `os.replace`), `finally` cleanup, error propagation, `_cmd_init` exit codes, all other functions.

## F4. File yang diubah
- `cli/main.py` (+58/−6 lines vs origin/`13c3fc6`: two helpers + fast-path + race handler + docstring)
- `tests/test_cli_init.py` (+208 lines: T6-A, T6-B, T6-C, T6-D×2)
- `docs/hbh-phase-j-a4-config-yaml-implementation.md` (this section)

Forbidden files verified **byte-identical to `13c3fc6`**: `pyproject.toml`, `core/config.py`, `core/policy.py`, `core/context_package.py`, `config/default_policy.yaml`; `discovery/github/` still namespace (no `__init__.py`).

## F5. Implementasi perbaikan (final behavior)
| Target state | Behavior |
|---|---|
| regular file (or symlink→file) | `"exists"`, bytes untouched (§5A) |
| directory (or symlink→dir) | `ProvisioningError("policy target path is a directory, not a file: …")` — dir never deleted/modified; init → exit 1; no success text (§5B) |
| absent | unchanged verified protocol: resource → mkstemp(same dir) → write/flush/fsync → `os.link` (§5C) |
| race: file appears | `FileExistsError` → re-classify → `"exists"`, preserve (§5D) |
| race: dir/other appears | re-classify → explicit error, no false success (§5D) |
| broken symlink / fifo / device | `lexists` → `"other"` → explicit error ("exists but is not a regular file") — never read as absent (§5E) |

**Symlink policy (documented, not silent):** symlink→file preserved (matches loader semantics); symlink→dir errors; broken symlink errors (name occupied; publication would EEXIST anyway).

## F6. Test T6-A … T6-D (added to `tests/test_cli_init.py`)
- **T6-A** directory target: provisioning raises "directory"; `_cmd_init` rc=1; stderr contains "provisioning failed"+reason; stdout empty (no misleading success); dir intact; no temp leftovers.
- **T6-B** regular file: `"exists"` + byte-identical.
- **T6-C** broken symlink: explicit "not a regular file" error; symlink preserved (readlink unchanged); no temps; `pytest.skip` guard if platform lacks symlinks.
- **T6-D** race ×2: directory appears after check → error, dir intact, temp cleaned; file appears after check → `"exists"`, concurrent bytes preserved, no temps.

## F7. Hasil regresi T1–T7 (harness, real PyYAML 6.0.4 in temp pip-target, temp HOMEs, no stubs)
**12/12 PASS:** T1 ✓ T2 ✓ T3 ✓ T4 (8 threads: 1 created/7 exists) ✓ T5 (rc=1, no file) ✓ T6-old filesystem ✓ **T7 full `load_policy` parse → Policy v1** ✓ T6-A ✓ T6-B ✓ T6-C ✓ T6-D1 ✓ T6-D2 ✓. `~/.hbh` untouched.

## F8. Hasil pytest
`No module named pytest` → **BLOCKED** (installation prohibited). **No pytest PASS claimed**; equivalent assertions executed manually above; suite file updated for future runs.

## F9. Hasil wheel dan sdist (rebuilt from working copy, temp copy)
- Wheel: contains `hbh/config/default_policy.yaml` ✓; M2 check (no `github/__init__.py`) ✓.
- Sdist: contains `config/default_policy.yaml` ✓.
- **Isolated wheel runtime** (extraction + `PYTHONPATH`, not checkout, real PyYAML): import ✓ → resource == repo bytes ✓ → init rc=0 → `Policy v1` parsed ✓ → **T6-A from wheel code: error + init rc=1** ✓.

## F10. Environment anomaly (investigated, not forced) & limitations
1. **Workspace was re-cloned mid-session** (reflog: `clone` → checkout): local HEAD = `f11e509` (spec expected `13c3fc6`); all 6 prior commits missing locally but **intact on `origin/arena/acaf6318-hbh` = `13c3fc6`**; PR #1 OPEN with 6 commits, head `13c3fc6`. No reset/checkout performed.
2. **Content integrity proven:** per-blob `git hash-object` comparison of all 14 files vs `13c3fc6` → 13 byte-identical; the 1 difference = this report (has the newer J-A4-V section, expected). Working tree = `13c3fc6` + J-A4-V section + this J-A4-F delta.
3. **⚠️ Phase I-A backup artifacts LOST:** `/home/user/hbh-backup/` (bundle + source archive + checksums) does not exist in the re-cloned environment — checksum re-verification impossible. Recovery source: the GitHub remote holds all history through `13c3fc6`; re-creating the Phase I-A backup would need separate approval.
4. pytest still blocked; final full diff vs `13c3fc6` is measured against `origin/…` (local HEAD unreliable).

## F11. Diff akhir (J-A4-F delta vs `origin/13c3fc6`)
```
 cli/main.py          | +58/−6   (T6 correction: classify + race re-check)
 tests/test_cli_init.py | +208    (T6-A, T6-B, T6-C, T6-D×2; T1–T7 untouched)
 docs/hbh-phase-j-a4-config-yaml-implementation.md | +J-A4-F section (+ J-A4-V section from previous phase)
```
Forbidden files: 0 changes. `os.replace`: 0 calls (docstring mention only). `os.link` publication: intact. `requires-python >=3.14` / `PyYAML>=5.0`: intact.

## F12. Status M4: **PARTIAL**
T6 fixed per contract (no false success, no user-config overwrite, atomic `os.link` publication preserved, race tests pass, all regressions pass, packaging correct, zero out-of-scope changes). **PARTIAL** solely because the official pytest run remains environment-blocked (not claimed as pass), with the environment re-clone/backup loss documented as outstanding limitations (F10).

**STOP after Phase J-A4-F. No commits, no pushes, no PR changes, M5 not started. Awaiting explicit approval for the next step.**

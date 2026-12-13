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

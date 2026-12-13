# HBH Phase J-A4-C — M4 Final Closure & Acceptance

- **Repository:** `MOERIIHQ/HBH` · **Branch:** `arena/acaf6318-hbh`
- **Mode:** READ-ONLY final audit (no source changes; no test changes; no commit/push/merge/PR changes)
- **Date:** 2026-12-13

---

## 1. Ringkasan M4

M4 (Config YAML Packaging, Option C Hybrid) delivers: (a) `config/default_policy.yaml` shipped as package data (`hbh/config/default_policy.yaml`) in wheel **and** sdist; (b) `hbh init` provisions it atomically into `$HBH_HOME/config/default_policy.yaml` with a never-overwrite guarantee; (c) `core/policy.py` fail-closed contract untouched; (d) T6 correction: non-file targets (directories, broken symlinks, other occupiers) are rejected explicitly instead of being reported as preserved configuration.

## 2. Audit implementasi (12 titik — source-level, read-only)

| # | Point | Result |
|---|---|---|
| 1 | YAML masuk wheel | PASS — evidence J-A4-V2 §6 (built this session): `hbh/config/default_policy.yaml` present |
| 2 | YAML masuk sdist | PASS — evidence J-A4-V2 §6: present in `hbh-0.1.0.tar.gz` |
| 3 | Resource via `importlib.resources` | PASS — `cli/main.py:15,32` `resource_files("hbh").joinpath(...).read_bytes()` |
| 4 | Provisioning saat `hbh init` | PASS — `cli/main.py:189` called in `_cmd_init` after `ensure_home()` |
| 5 | File pengguna tidak tertimpa | PASS — fast-path `"exists"` (`:104`) + `os.link` EEXIST path (`:138`); tests T2/T3/T6-B |
| 6 | Publikasi atomik `os.link` | PASS — `cli/main.py:132`; **`os.replace` calls = 0** (docstring mention only) |
| 7 | Temporary file dibersihkan | PASS — `finally: os.unlink(tmp)` (`:145-149`); tests T3/T4/T6/T6-D |
| 8 | Error diteruskan ke CLI | PASS — `except ProvisioningError` → stderr `ERROR: …`, **return 1** (`:190-192`) |
| 9 | Target direktori ditolak | PASS — `:61` "is a directory, not a file"; test T6-A |
| 10 | Broken symlink ditangani eksplisit | PASS — `:65` "exists but is not a regular file" via `lexists`; test T6-C |
| 11 | Race tidak menyebabkan overwrite | PASS — `FileExistsError` → re-classify (`:133+`); tests T4, T6-D×2 |
| 12 | `load_policy()` membentuk objek Policy | PASS — evidence J-A4-V2 §7: `Policy`, version 1, hard_reject 3 keys, real PyYAML 6.0.4 |

Forbidden files unchanged vs origin: `config/default_policy.yaml`, `core/config.py`, `core/policy.py` ✓.

## 3. Packaging verification
Evidence: **J-A4-V2 §6** (temp env Python 3.14.0, setuptools 84.2.1): wheel 59,065 B contains YAML + M2 check (no `github/__init__.py`); sdist 112,815 B contains YAML. Earlier builds (J-A4-I, J-A4-V, J-A4-F) consistent.

## 4. Resource provisioning
Evidence: J-A4-I §10, J-A4-V FV-5, J-A4-V2 §7 — from wheel extraction (provenance-asserted, not checkout): resource byte-identical to repo (sha256 `2a09dffe…`), init materializes file, no temp leftovers, user-file preservation verified.

## 5. Policy parsing
Evidence: J-A4-V FV-4 & J-A4-V2 §7 — **full parse with real PyYAML 6.0.4** (no stub): `load_policy()` → `Policy` object (`version=1`, `hard_reject=[repo_inaccessible, license_missing, estimated_size_kb]`, `human_gate=[credential_write_required, touches_auth_code, touches_crypto_code, force_push]`), zero config errors.

## 6. User configuration protection
Evidence: T1–T7 + T6-A..D (official pytest, J-A4-V2 §5): created-only-when-absent; byte-identical preservation; idempotent; 8-thread concurrency (1 created/7 exists); `~/.hbh` never created/modified in any phase; temp HOMEs everywhere.

## 7. T6 correction
J-A4-F (commit `276ffb3`): `_classify_policy_target()` (file/dir/other/absent) applied at fast-path **and** after race; directory → error + init rc 1 + no success text; broken symlink → explicit error; tests T6-A/B/C/D added and passing (12/12 `test_cli_init.py`).

## 8. Focused tests (official pytest, J-A4-V2 §5)
- `tests/test_cli_init.py` → **12/12** (T1–T7 + T6-A..D)
- `tests/test_config.py` → **12/12**
- `tests/test_context_package.py` → **3/3** (M3 under Python 3.14)

## 9. Full suite results (documented separately per §7)
- **Lulus: 702 tests** · **Gagal: 3 tests** · 0 skipped, 0 errors (4.21s)
- Failure 1 (`test_enabled_source_selected`): **default database path/environment** — needs pre-existing default `~/.hbh`; passes with `HBH_HOME=<temp>` (proven in J-A4-V2 §4)
- Failures 2–3: **two path tests assuming a lowercase `hbh` checkout directory** (`Path(__file__).resolve().parent.parent.parent / "hbh" / …`) — fails on case-sensitive FS with checkout named `HBH`
- All three categorized **environmental, not caused by M1–M4** (J-A4-V2 §4 evidence)
- **Full suite is NOT claimed as PASS.** External-resource test (`test_github_evidence_integration.py`) excluded by project `addopts` — not claimed as pass.
- Not fixed in this phase; recommended as a **separate future phase** (test-path/fixture modernization).

## 10. M1–M3 regression
- **M1:** `[tool.setuptools.package-dir] hbh = "."` intact; wheel imports at `hbh/__init__.py` ✓
- **M2:** `discovery/github/` still **namespace package without `__init__.py`** (repo & wheel) ✓
- **M3:** `core/context_package.py` **identical to origin** — only the approved +2-line future import ✓ (3/3 tests pass on 3.14)
- No M4-attributed regressions in any audit ✓

## 11. Backup verification (Phase I-C)
- **⚠️ Artifacts LOST (2nd environment wipe):** `/home/user/hbh-backup/` (bundle, archive, manifest, SHA256SUMS) no longer exists — cannot be re-verified now.
- When created (Phase I-C, report committed in PR #1), all checks passed: bundle restored (clone + explicit ref fetch + fsck clean + full 8-commit chain), archive extraction verified (14/14 changed files, 6/6 key hashes match), `sha256sum -c` 3/3 OK.
- **Redundancy: was LOCAL ONLY (same physical device `vda`) — never independent; no independent-redundancy claim is made.** The wipe empirically confirms the limitation.
- **I-C report was created AFTER the I-C archive and was therefore NOT inside it.**
- A replacement final-checkpoint backup is created in §11 of this phase (distinct names, see §15/checkpoint).

## 12. Known limitations
1. Full-suite 3 failures (environmental; separate fix phase recommended) — **project quality limitation**, not M4.
2. `test_github_evidence_integration.py` excluded by config (external resource) — unexecuted, unclaimed.
3. Local git is shallow again (boundary `f11e509`) — remote/PR hold the authority; bundle creation must `--unshallow` first (I-C lesson).
4. I-C backup artifacts lost twice — outside-workspace paths do not survive environment refreshes; redundancy remains single-device.
5. Temporary Python 3.14 test env had no `ssl` module (offline installs) — env detail only, main env untouched.
6. `gh pr edit` blocked by GitHub Projects-classic deprecation (PR title cosmetic, unchanged).

## 13. Final acceptance decision

# ✅ COMPLETE WITH DOCUMENTED LIMITATIONS

All §8 criteria met: packaging correct ✓ · resource provisioning correct ✓ · policy parsing successful ✓ · user configuration protected ✓ · T6 fixed ✓ · focused tests all pass ✓ · no M1–M3 regressions ✓ · full-suite limitations categorized (environmental, not M1–M4) ✓ · no unverified source changes (working tree clean; all changes committed, pushed, in PR #1 with CI-visible diff) ✓.

Per §8 note: the 3 proven-unrelated test failures **do not cancel M4 acceptance** and are recorded as project quality limitations (§9, §12).

## 14. Outstanding work
- Separate phase: fix 3 environmental test failures (default-home fixture + lowercase-`hbh` path assumptions) — needs approval; out of M4.
- Separate phase: restore/refresh backup redundancy (single-device limitation; offsite copy needs explicit approval).
- Optional: PR title update via web UI (gh CLI blocked).
- **M5 (`requires-python >=3.14`) NOT started** — awaiting explicit approval.

## 15. Repository state
- Branch `arena/acaf6318-hbh`; **local HEAD = origin = `5968f61`** (8 commits; `13c3fc6` is an ancestor — spec's `f11e509`/`13c3fc6` reference points predate the PR push of this session)
- Working tree **clean** at audit start; PR **#1 OPEN**, 8 commits, +2,818/−0, 16 files
- This report + checkpoint doc added as untracked files (per-phase documentation; no commit in this phase)

*End of Phase J-A4-C closure report. STOP — project enters BREAK/PAUSED.*

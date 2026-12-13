# HBH — Laporan Phase J: Packaging Audit & Repair Planning

> **Mode:** READ-ONLY PACKAGING AUDIT. Tidak ada perubahan file, install, commit, push, merge, reset, atau modifikasi backup.
> **Tanggal:** 2026-12-13 (UTC). **Repository:** `MOERIIHQ/HBH`. **Branch:** `arena/acaf6318-hbh`. **HEAD:** `e39352d`.
> **Referensi:** `f11e509ac951412cdd36e3789e3253416a3fbac4` (basis branch).

## 1. Executive Summary

| Item | Status | Ringkas |
|------|--------|---------|
| J0 — Initial State | **VERIFIED** | Branch, HEAD, upstream, PR #1, backup, & working tree konsisten dengan laporan Phase I-B. |
| J1.A — Package Mapping | **FINDING** | `package_dir={"hbh": "."}` **wajib** (root adalah package `hbh`); belum ada → build gagal. |
| J1.B — Package Discovery | **FINDING** | `discovery/github/` dideklarasikan di `packages` tapi **tanpa `__init__.py`** (namespace-dependen). |
| J1.C — Build Backend | **VERIFIED (sebagian)** | `setuptools.build_meta` valid; kekurangan `package_dir` & `package_data`. |
| J1.D — Python Compatibility | **FINDING** | `requires-python >=3.14` **tidak dibenarkan oleh kode**; bukti menunjukkan floor **3.9** (file `context_package.py`). |
| J1.E — Import Architecture | **FINDING** | `config/` (YAML) tidak dipaketkan & direferensikan via path CWD-relative → gagal saat ter-install. |
| J2 — Validation Strategy | **DISUSUN** (belum dijalankan) | Rencana build/wheel/editable/import/CLI/pytest; tidak dieksekusi (read-only). |
| J3 — Correction Plan | **DISUSUN** | 5 koreksi wajib + 4 opsional, masing-masing dengan alasan & rollback. |

**Kesimpulan:** Packaging **belum siap** untuk di-install/di-build secara andal. `requires-python >=3.14` adalah kesalahan/placeholder (kode tidak menggunakan fitur 3.10–3.14 apa pun). Koreksi wajib: `package_dir`, `__init__.py` github, `__future__` di `context_package.py`, pemaketan data `config/`, dan penyesuaian `requires-python` ke nilai berbasis bukti (≥3.9).

---

## 2. Initial Repository State (J0) — VERIFIED

| Periksa | Hasil | Bukti |
|---------|-------|-------|
| Repo identity / remote | `origin = https://github.com/MOERIIHQ/HBH.git` | `git remote -v` |
| Current branch | `arena/acaf6318-hbh` | `git rev-parse --abbrev-ref HEAD` |
| HEAD | `e39352d` ("docs: add HBH Phase H/I/I-A…") | `git rev-parse HEAD` / `git log -1` |
| Upstream tracking | `origin/arena/acaf6318-hbh` | `git rev-parse --abbrev-ref @{u}` |
| Working tree | Hanya untracked `docs/hbh-phase-i-b-backup-redundancy.md` (laporan I-B) | `git status --short` |
| Open PR | PR #1 (laporan H/I/I-A), state OPEN | `gh pr list` |
| Backup artifacts | 4 file utuh (bundle 166766 B, archive 147218 B, +2 `.sha256`) | `stat /home/user/hbh-backup/*` |
| Source vs HEAD diff | **kosong** (tidak ada modifikasi source tak terduga) | `git diff HEAD --stat` |

**Kesimpulan J0:** Keadaan saat ini sesuai laporan Phase I-B. Tidak ada konflik atau perubahan tak terduga.

---

## 3. Packaging Architecture (J1.A — Package Mapping)

**Fakta terverifikasi:**
- Repository root berisi `__init__.py` → root **adalah** package `hbh`.
- Subpackage: `cli/`, `core/`, `discovery/`, `discovery/github/` (semua punya `__init__.py` **kecuali** `discovery/github/`).
- `pyproject.toml` mendeklarasikan `packages = ["hbh","hbh.cli","hbh.core","hbh.discovery","hbh.discovery.github"]` **tanpa `package_dir`**.

**Analisis:** Tanpa `package_dir`, setuptools akan mencari direktori `hbh/` (subdir) yang **tidak ada** (package berada di root). Hasil: build gagal ("package hbh not found") atau menghasilkan distribusi kosong. Pemetaan yang benar untuk struktur ini adalah `package_dir = {"hbh": "."}`.

**Verdict:** `package_dir={"hbh": "."}` **appropriate & mandatory** untuk struktur aktual. (Tidak diimplementasikan di sini — audit saja.)

---

## 4. Package Discovery Analysis (J1.B)

**Fakta:**
- `discovery/github/` berisi `adapter.py`, `http_client.py`, `metadata_adapter.py` — **tanpa `__init__.py`**.
- `discovery/github/adapter.py:29` → `from hbh.discovery.github.http_client import …`
- `discovery/profiler.py:30` → `from hbh.discovery.github.metadata_adapter import …`
- Tests → `from hbh.discovery.github.adapter import …`
- Semua package tetangga (`cli`, `core`, `discovery`) **memiliki** `__init__.py` (regular package).

**Regular vs Namespace:**
- Python 3.3+ akan memperlakukan `discovery/github/` sebagai **namespace package** (tanpa `__init__.py`), sehingga import berfungsi di *source checkout*.
- Namun setuptools dengan `packages=[…,"hbh.discovery.github"]` eksplisit mengharapkan **regular package** (`__init__.py`). Tanpa itu, setuptools (versi lama/behavior tertentu) error; versi baru mungkin memasukkannya sebagai namespace secara implisit — **rapuh & tidak deterministik**.
- **Rekomendasi:** jadikan **regular package** dengan menambah `discovery/github/__init__.py` (konsisten dengan seluruh codebase). Bukan "hanya karena hilang", melainkan karena (a) dideklarasikan sebagai regular package di `packages`, (b) semua peer package regular, (c) menjamin build deterministik. Opsi namespace package (menghapus dari `packages` + konfigurasi namespace) mungkin tetapi tidak disarankan untuk konsistensi.

---

## 5. Python Compatibility Analysis (J1.D)

**Fakta hasil pemindaian (repo-wide):**
- `from __future__ import annotations` ada di **semua** file berannotasi kecuali `core/context_package.py`. Efek: semua `X | Y` dan `dict[str,…]` dijadikan *string* (lazy) → aman di Python ≥3.7.
- **Tidak ada** pemakaian: `match`/`case` (3.10), `tomllib` (3.11), `typing.Self` (3.11), `ExceptionGroup` (3.11), `asyncio.TaskGroup` (3.11), `StrEnum` (3.11), `LiteralString`/`Never` (3.11 tipe), `dataclass(kw_only)` (3.10), `isinstance(x, X | Y)` (3.10), `async`/`await`/`asyncio`, `importlib.metadata`, `zoneinfo`.
- `core/context_package.py` (TANPA `__future__`) menggunakan `files: list[str]` dan `constraints: dict[str, object]` sebagai anotasi yang **dievaluasi saat definisi kelas** → membutuhkan **Python ≥3.9** (subscripted builtins). Inilah satu-satunya bukti floor versi Python dalam kode.

**Penilaian `requires-python`:**
- Diklarasikan `>=3.14`. **Tidak ada fitur 3.10/3.11/3.12/3.13/3.14** di seluruh kode → `>=3.14` **tidak dibenarkan oleh bukti** (kemungkinan placeholder/salah ketik).
- Floor berbasis bukti: **3.9** (karena `context_package.py`). Jika `from __future__ import annotations` ditambahkan ke file tersebut, floor turun ke **3.7** (dibatasi `dataclasses`).
- **Tidak** merendahkan ke 3.11 hanya karena interpreter tersedia (3.11.2). Rekomendasi berbasis bukti: `>=3.9` (atau `>=3.7` setelah perbaikan `context_package.py`).
- **Keterbatasan:** environment saat ini (3.11.2) dapat memvalidasi floor ≥3.9, tetapi **tidak dapat** memvalidasi 3.14 (interpreter 3.14 tidak tersedia) — dan memang 3.14 tidak diperlukan.

---

## 6. Build Configuration Analysis (J1.C)

`pyproject.toml` (terverifikasi):
```
[build-system] requires=["setuptools>=40.8.0"]; build-backend="setuptools.build_meta"
[project] name="hbh"; version="0.1.0"; requires-python=">=3.14"
          dependencies=["PyYAML>=5.0"]
          optional dev=["pytest>=7.0"]
[project.scripts] hbh = "hbh.cli.main:run"
[tool.pytest.ini_options] testpaths=["tests"]; addopts="-v --ignore=tests/test_github_evidence_integration.py"
[tool.setuptools] packages=["hbh","hbh.cli","hbh.core","hbh.discovery","hbh.discovery.github"]
```

| Aspek | Status | Catatan |
|-------|--------|--------|
| build-backend | OK | `setuptools.build_meta` valid |
| metadata name/version | OK | — |
| dependencies | OK | `PyYAML>=5.0` mendukung Python lama |
| entry point `hbh` | OK | `hbh.cli.main:run` sesuai `__main__.py` |
| `packages` eksplisit | OK (tapi butuh `package_dir`) | lihat §3 |
| **`package_dir`** | **HILANG** | wajib (§3) |
| **`package_data` / MANIFEST** | **HILANG** | `config/*.yaml` tidak akan terikut (§7) |
| `requires-python` | **SALAH** | `>=3.14` tidak dibenarkan (§5) |
| license/authors/readme | tidak ada | opsional (§9 O4) |

---

## 7. Import Architecture Analysis (J1.E)

**Jalur import publik yang diharapkan:**
- `import hbh` (root, ada `__init__.py`).
- `hbh.cli.main:run` (entry point & `python -m hbh`).
- `hbh.core.*`, `hbh.discovery.*`, `hbh.discovery.github.*`.
- `discovery/__init__.py` me-re-export kontrak (models, config, engine, registry, runtime) — baik.

**Konflik potensial dari struktur root-level:**
- Root repo **adalah** package `hbh`. `config/`, `docs/`, `tests/` berada sejajar. `config` **bukan** package (tanpa `__init__.py`) dan **tidak** diimpor sebagai `hbh.config` — kode memuat YAML via *path filesystem*, bukan import.
- `core/config.py:22` → `_DEFAULT_POLICY_PATH = os.path.join("config","default_policy.yaml")`, lalu `_as_absolute_under_home` menjadikannya `~/.hbh/config/default_policy.yaml`. File sumber `config/default_policy.yaml` adalah *template*; `ensure_home()` membuat direktori `~/.hbh/config/` **tetapi tidak menyalin** template → setelah `hbh init`, `load_policy(config.policy_path)` gagal karena file tidak ada.
- `config/` **tidak dipaketkan** (`config` tak ada di `packages`, tak ada `package_data`/MANIFEST) → saat ter-install (wheel), YAML sama sekali tidak terikut → bahkan dengan perbaikan kode, package tak bisa menemukan policy.
- `_DEFAULT_DISCOVERY_CONFIG_PATH` menunjuk ke `config/discovery_config.yaml` yang **tidak ada** di repo (hanya `default_policy.yaml`) → path default merujuk file absen (kemungkinan opsional/toleran di `load_discovery_config`).
- Risiko circular import: `discovery/__init__` mengimpor models→config→engine→registry→runtime; engine mengimpor github adapter. Tidak dijalankan (read-only); akan divalidasi di J2.

**Verdict:** Arsitektur import secara logis benar, tetapi **pemaketan data `config/` adalah cacat kritis** untuk instalasi.

---

## 8. Validation Strategy (J2 — direncanakan, TIDAK dijalankan)

> Semua langkah di bawah direncanakan untuk fase implementasi. **Tidak ada** yang dijalankan selama audit (larangan install/modifikasi env).

1. **Build backend:** `python -m build --sdist --wheel` di venv dengan Python target (≥3.9).
2. **Wheel content:** pastikan berisi `hbh/`, `hbh/cli/`, `hbh/core/`, `hbh/discovery/`, `hbh/discovery/github/` **dan** `config/*.yaml` (package-data).
3. **Metadata:** `python -m wheel unpack` / inspeksi `*.dist-info/METADATA` → `Requires-Python` sesuai (≥3.9), `Entry-points` berisi `hbh = hbh.cli.main:run`.
4. **Editable install:** `pip install -e .` (venv) → `python -c "import hbh, hbh.cli.main, hbh.discovery.github.adapter"`.
5. **CLI test:** `hbh --help`, `python -m hbh status`, `hbh policy show` (setelah `hbh init` menyalin template).
6. **Pytest:** `pytest` (per `addopts`, `test_github_evidence_integration.py` diabaikan).
7. **Tes yang butuh target Python:** seluruh tes import/CLI butuh interpreter ≥ floor yang dipilih (≥3.9). Environment 3.11.2 **cukup** memvalidasi floor ≥3.9; **tidak dapat** memvalidasi 3.14 (tidak tersedia & tidak diperlukan).
8. **Rollback validasi:** bandingkan dengan bundle `hbh-full-history-f11e509.bundle` & archive `hbh-source-f11e509.tar.gz` (sudah terverifikasi di Phase I-A).

---

## 9. Prioritized Correction Plan (J3)

Setiap item: (file) · (kondisi saat ini) · (masalah) · (koreksi) · (alasan) · (hasil) · (validasi) · (risiko regresi) · (rollback).

### MANDATORY (wajib)

**M1 — `package_dir` (pyproject.toml)**
- Kondisi: `packages=[…]` tanpa `package_dir`.
- Masalah: setuptools cari subdir `hbh/` → build gagal / distribusi kosong.
- Koreksi: tambah `[tool.setuptools] package_dir = {"hbh": "."}`.
- Alasan: root adalah package `hbh`.
- Hasil: setuptools memetakan `hbh` → `.`.
- Validasi: `python -m build` sukses; wheel berisi `hbh/__init__.py`.
- Risiko: rendah. Rollback: hapus baris `package_dir`.

**M2 — `discovery/github/__init__.py` (new file)**
- Kondisi: direktori ada, tanpa `__init__.py`; dideklarasikan di `packages`.
- Masalah: build bergantung behavior namespace package (rapuh).
- Koreksi: buat `discovery/github/__init__.py` (docstring/dunder).
- Alasan: konsisten dengan peer package regular; build deterministik.
- Hasil: `hbh.discovery.github` regular package.
- Validasi: import `hbh.discovery.github.adapter` sukses pasca-install.
- Risiko: rendah. Rollback: hapus file.

**M3 — `from __future__ import annotations` di `core/context_package.py`**
- Kondisi: file tanpa `__future__`; anotasi `list[str]`/`dict[str,object]` dievaluasi → butuh 3.9.
- Masalah: floor Python naik ke 3.9; inkonsisten dgn sisa kode.
- Koreksi: tambah `from __future__ import annotations` di baris atas (atau ganti ke `List`/`Dict` dari `typing`).
- Alasan: menyamakan dengan seluruh codebase; menurunkan floor ke 3.7.
- Hasil: anotasi lazim (string) → aman ≥3.7.
- Validasi: import modul di 3.7+; `pytest` lolos.
- Risiko: sangat rendah. Rollback: revert baris.

**M4 — Pemaketan data `config/` (pyproject.toml)**
- Kondisi: `config/` tak di-packages, tak ada `package_data`/MANIFEST; YAML tak terikut wheel.
- Masalah: instalasi tak bisa temukan `default_policy.yaml`.
- Koreksi (pilihan A): tambah `[tool.setuptools.package-data] hbh = ["config/*.yaml"]` **dan** pindahkan YAML ke dalam package (mis. `hbh/config/` sebagai package data) **atau** (pilihan B) muat via `importlib.resources` dari package `hbh`.
- Alasan: data konfigurasi wajib terkirim dalam distribusi.
- Hasil: `default_policy.yaml` ada di wheel; `load_policy` bisa temukan.
- Validasi: `wheel unpack` → `config/*.yaml` terdapat; `hbh policy show` sukses pasca-`init`.
- Risiko: sedang (perlu selaraskan path loading di `core/config.py`). Rollback: revert `package_data`.

**M5 — `requires-python` (pyproject.toml)**
- Kondisi: `requires-python = ">=3.14"`.
- Masalah: tak dibenarkan kode (floor bukti = 3.9).
- Koreksi: set ke `">=3.9"` (atau `">=3.7"` bila M3 diterapkan). **Bukan** 3.11 (bukan sekadar menyesuaikan interpreter tersedia).
- Alasan: berbasis bukti pemindaian fitur.
- Hasil: metadata akurat; `pip install` tak menolak di 3.9–3.13.
- Validasi: `Requires-Python` di METADATA; install di venv 3.11.2 (tersedia) lolos.
- Risiko: rendah. Rollback: revert nilai.

**M6 — `hbh init` salin template policy (core/config.py — perubahan kode)**
- Kondisi: `ensure_home()` buat `~/.hbh/config/` tapi tak salin `default_policy.yaml`.
- Masalah: `load_policy` gagal pasca-init (file tak ada).
- Koreksi: saat `init`, salin template `default_policy.yaml` (dari package data M4) ke `~/.hbh/config/`.
- Alasan: menutup celah runtime.
- Hasil: `hbh status`/`policy show` berfungsi setelah init.
- Validasi: `hbh init && hbh policy show` sukses.
- Risiko: rendah. Rollback: revert logika copy.

### OPTIONAL (opsional)

**O1 — Biarkan `discovery/github` namespace package** (hapus dari `packages`, konfigurasi namespace). Tidak disarankan; hanya bila sengaja menghindari `__init__.py`.

**O2 — Gunakan `[tool.setuptools.packages.find]`** (auto-discovery) sebagai pengganti daftar eksplisit. Modern & less error-prone, tapi eksplisit saat ini sudah memadai.

**O3 — Tambah `MANIFEST.in`** (`include config/*.yaml`) sebagai alternatif/pendamping `package-data` untuk sdist.

**O4 — Lengkapi metadata**: `license`, `authors`, `readme` (README.md belum ada — lihat risiko), `keywords`. Meningkatkan kualitas PyPI.

**O5 — `python_requires`** (alias usang) — tidak perlu; `requires-python` cukup.

---

## 10. Risks and Rollback Strategy

| ID | Risiko | Severity | Mitigasi / Rollback |
|----|--------|----------|----------------------|
| R1 | Build gagal tanpa `package_dir` | Tinggi | M1; rollback hapus `package_dir`. |
| R2 | Wheel tak berisi `config/*.yaml` → runtime gagal | Tinggi | M4+M6; rollback revert `package_data` & copy-logic. |
| R3 | `requires-python` salah menolak install di 3.9–3.13 | Sedang | M5; rollback revert nilai. |
| R4 | `context_package.py` butuh 3.9 (inkonsisten) | Rendah | M3; rollback revert baris. |
| R5 | `discovery/github` build rapuh (namespace) | Sedang | M2; rollback hapus `__init__.py`. |
| R6 | `README.md` tidak ada (metadata O4 butuh) | Rendah | Buat README di fase terpisah. |
| R7 | Regresi import circular saat re-export `discovery/__init__` | Rendah | Validasi J2; rollback revert perubahan terkait. |
| R8 | Backup tunggal (Phase I-B PARTIAL) | Tinggi | Jangan ubah backup; gunakan bundle/archive untuk restore jika perlu. |

**Rollback umum:** semua koreksi bersifat text-edit terlokalisasi di `pyproject.toml` & penambahan file; dapat dikembalikan via `git checkout`/`git revert` pada branch ini, atau dipulihkan dari `hbh-full-history-f11e509.bundle`.

---

## 11. Readiness Assessment

| Dimensi | Status | Alasan |
|---------|--------|--------|
| Packaging Repair | **NOT READY** | M1–M5 outstanding. |
| Python Compatibility | **NOT VERIFIED** | `requires-python` mismatch (3.14 vs bukti 3.9); env 3.11.2 tak bisa validasi 3.14. |
| Build / Installation | **NOT VERIFIED** | belum bisa build andal tanpa M1/M4. |
| Import / CLI | **NOT VERIFIED** | butuh editable install (J2) yang belum dijalankan. |
| Git Synchronization | **PARTIAL** | branch ter-push, PR #1 OPEN; laporan Phase J ini masih untracked (belum di-commit per batas J). |

**Rekomendasi urutan implementasi (fase berikutnya, setelah persetujuan):** M1 → M2 → M3 → M5 → M4 → M6, lalu jalankan J2 (build+install+pytest). Jangan mulai implementasi tanpa persetujuan eksplisit.

---

*Laporan dibuat secara read-only. Seluruh temuan didasarkan pada bukti pemindaian aktual (file, `grep` fitur versi Python, `git`, `gh`, struktur direktori). Tidak ada file yang diubah, di-install, di-commit, di-push, atau backup yang dimodifikasi. Tidak ada hasil terminal yang dibuat-buat.*

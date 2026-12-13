# HBH — Laporan Phase J-A1: Package Mapping Implementation (M1)

> **Mode:** Controlled implementation — **M1 only**. Tidak mengubah M2/M3/M4/M5/M6, tidak mengubah source/Python/`requires-python`/dependencies, tidak commit/push, tidak install.
> **Tanggal:** 2026-12-13 (UTC). **Repository:** `MOERIIHQ/HBH`. **Branch:** `arena/acaf6318-hbh`. **Working HEAD:** `e39352d`.

## 1. Kondisi Sebelum Perubahan (Pre-flight)

| Periksa | Hasil |
|---------|-------|
| Remote | `origin = https://github.com/MOERIIHQ/HBH.git` ✅ |
| Branch aktif | `arena/acaf6318-hbh` ✅ |
| HEAD | `e39352d` (sesuai expected) ✅ |
| Working tree | Hanya untracked `docs/hbh-phase-i-b-backup-redundancy.md`, `docs/hbh-phase-j-packaging-audit.md` (laporan fase sebelumnya) — tidak ada perubahan source tak terduga ✅ |
| Source vs HEAD diff | kosong ✅ |
| Backup Phase I-A | 4 file utuh (`/home/user/hbh-backup/`) ✅ |
| `[tool.setuptools]` | hanya `packages = [...]`; **tanpa `package_dir`** ✅ (sesuai asumsi Phase J) |

## 2. File yang Diubah

**Satu file:** `pyproject.toml` (hanya bagian `[tool.setuptools]`).

## 3. Diff Aktual

```diff
 [tool.setuptools]
 # `hbh` IS the repository root package (contains __init__.py at top).
 # subpackages are cli/, core/, discovery/ under it.
 packages = ["hbh", "hbh.cli", "hbh.core", "hbh.discovery", "hbh.discovery.github"]
+
+# package_dir maps the `hbh` package to the repository root (".").
+[tool.setuptools.package-dir]
+hbh = "."
```

(Perhatian teknis: upaya pertama menggunakan sintaks inline `package_dir = {"hbh": "."}` — ini **bukan TOML valid** karena tabel inline TOML menggunakan `=` bukan `:`. Telah dikoreksi ke bentuk subtabel `[tool.setuptools.package-dir]` yang idiomatik & valid. Diff final di atas adalah hasil yang benar.)

## 4. Alasan Teknis Perubahan

Repository root **adalah** package `hbh` (mengandung `__init__.py` di akar). Tanpa `package_dir`, setuptools mencari subdirektori `hbh/` yang tidak ada → build gagal / distribusi kosong. Menambah `[tool.setuptools.package-dir]` dengan `hbh = "."` memetakan package `hbh` ke direktori root ("."), sesuai struktur proyek aktual. Ini adalah koreksi M1 dari Phase J (mandatory).

**Yang tidak diubah (sesuai batas):** build backend, `requires-python` (`>=3.14`), `dependencies`, tidak ada `__init__.py` ditambah, tidak ada source diubah, `config/` tidak dimasukkan sebagai package.

## 5. Hasil Validasi TOML

`python3 -c "import tomllib; tomllib.load(open('pyproject.toml','rb'))"` → **TOML OK**.
Parsed: `tool.setuptools.package-dir = {'hbh': '.'}`; `packages` tetap; `requires-python = >=3.14` (tidak diubah).

## 6. Hasil Build Wheel dan Sdist

| Langkah | Perintah | Hasil |
|---------|----------|-------|
| Wheel di repo (pip, 3.11.2) | `pip wheel . --no-build-isolation --no-deps -w …` | **GAGAL**: `ERROR: Package 'hbh' requires a different Python: 3.11.2 not in '>=3.14'` |
| Wheel di copy terisolasi (requires-python diturunkan **hanya di copy**) | `pip wheel /tmp/hbh-test --no-build-isolation --no-deps` | **BERHASIL** (`hbh-0.1.0-py3-none-any.whl`, 56944 B) |
| Sdist (`python -m build --sdist`) | — | **BLOCKED**: modul `build` tidak tersedia; tidak diinstal (sesuai larangan) |

**Interpretasi:** Kegagalan build pada repo asli **bukan** disebabkan M1, melainkan oleh constraint `requires-python = ">=3.14"` (temuan M5 dari Phase J) yang dienforced pip bahkan saat build. Oleh karena itu dilakukan validasi terkendali pada *copy* terisolasi dengan `requires-python` diturunkan sementara **hanya di copy** (repo asli tetap `>=3.14`). Build sukses → membuktikan `package_dir` M1 benar.

## 7. Hasil Inspeksi Isi Artefak (wheel dari copy terisolasi)

| Pemeriksaan | Hasil |
|-------------|-------|
| `hbh/__init__.py` ada | ✅ **True** (root package dipetakan dengan benar ke ".") |
| `__init__.py` subpackage | `hbh/cli/__init__.py`, `hbh/core/__init__.py`, `hbh/discovery/__init__.py` ✅ |
| Entri `hbh/` ada | ✅ (30 entri total) |
| METADATA Name | `hbh` |
| METADATA Requires-Python | `>=3.7` (hanya di copy; repo asli tetap `>=3.14`) |

Catatan: `hbh/discovery/github/__init__.py` **tidak** ada di wheel — ini adalah gap **M2** (terpisah, di luar cakupan J-A1), bukan akibat M1.

## 8. Status Setiap Pengujian

| Pengujian | Status | Keterangan |
|-----------|--------|------------|
| Pre-flight (HEAD/branch/remote/backup) | ✅ PASS | SESUAI expected |
| TOML syntax (`tomllib`) | ✅ PASS | setelah koreksi `:` → subtabel |
| Diff terbatas M1 | ✅ PASS | hanya `package_dir` ditambah |
| Wheel build (repo asli, 3.11.2) | ⛔ BLOCKED oleh M5 | `requires-python >=3.14` blokir pip |
| Wheel build (copy terisolasi) | ✅ PASS | membuktikan M1 benar |
| Wheel inspection | ✅ PASS | `hbh/__init__.py` terpetakan ke root |
| Sdist build | ⛔ BLOCKED | `build` frontend tidak tersedia (tidak diinstal) |
| Tidak ada source hilang/berubah | ✅ PASS | `git diff HEAD` hanya `pyproject.toml` |

## 9. Risiko dan Keterbatasan

- **R1 (keterbatasan env):** Build wheel/sdist penuh tidak dapat dijalankan di environment ini karena (a) `requires-python >=3.14` menolak build pada Python 3.11.2, dan (b) frontend `build` tidak terinstal. Validasi M1 dibuktikan via copy terisolasi.
- **R2:** `hbh/discovery/github/` masih tanpa `__init__.py` (M2) → tidak masuk wheel; belum diperbaiki di sini (di luar cakupan).
- **R3:** `requires-python >=3.14` tetap tidak realistis (temuan M5) — akan diselesaikan di tahap M5, bukan J-A1.
- **R4:** Backup tunggal (Phase I-B PARTIAL) tidak disentuh; rollback ke `hbh-full-history-f11e509.bundle` tersedia jika diperlukan.

## 10. Rekomendasi Tahap Berikutnya

1. **M5** (prioritas): koreksi `requires-python` ke nilai berbasis bukti (`>=3.9`, atau `>=3.7` setelah M3) agar build dapat berjalan di environment nyata.
2. **M2**: tambah `discovery/github/__init__.py` agar package tersebut masuk distribusi.
3. **M3 / M4 / M6**: sesuai rencana Phase J.
4. Setelah M1–M5, jalankan validasi penuh (`python -m build` wheel+sdist, editable install, import/CLI/pytest).
5. J-A1 **belum di-commit** (batas fase); laporan ini juga belum di-commit. Commit/Push dilakukan atas persetujuan pengguna.

---

## Kesimpulan Status Phase J-A1

**M1: COMPLETE (diterapkan & divalidasi).** `package_dir = {"hbh": "."}` ditambahkan ke `pyproject.toml`, TOML valid, dan pemetaan root package terbukti benar melalui build wheel terkendali. Build penuh di repo asli terblokir semata-mata oleh constraint `requires-python` (M5, di luar cakupan) dan sdist terblokir oleh ketiadaan tooling `build` (tidak diinstal per larangan). Tidak ada perubahan di luar M1; backup tidak dimodifikasi.

*Laporan dibuat tanpa commit. Tidak ada source/Python/requires-python/dependencies yang diubah. Tidak ada install, push, merge, reset, atau modifikasi backup.*

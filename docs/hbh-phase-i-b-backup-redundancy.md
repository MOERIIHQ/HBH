# HBH — Laporan Phase I-B: Backup Redundancy & Preservation Verification

> **Fase:** Preservation / Redundansi (read-only + salinan hanya bila media kedua independen tersedia).
> **Tanggal:** 2026-12-13 (UTC). **Repository:** `MOERIIHQ/HBH`. **Target:** `f11e509ac951412cdd36e3789e3253416a3fbac4`.
> **Backup utama:** `/home/user/hbh-backup/` (di LUAR repository).

## 1. Executive Summary

| Item | Hasil |
|------|-------|
| B1 — Verifikasi backup utama | ✅ **VERIFIED** (ukuran & SHA-256 cocok dengan laporan Phase I-A; `sha256sum -c` OK; `git bundle verify` OK; archive terbaca) |
| B2 — Penemuan media kedua | ⚠️ **HANYA SATU PERANGKAT FISIK** (`/dev/vda` / `/dev/root`). Tidak ada drive eksternal, partisi terpisah, atau cloud terotorisasi. |
| B3 — Pembuatan salinan kedua | ⏸️ **TIDAK DILAKUKAN** (tidak ada media kedua independen; tidak memaksakan penyalinan) |
| B4 — Verifikasi salinan | N/A (tidak ada salinan baru) |
| B5 — Penilaian preservasi | **SINGLE COPY** pada satu perangkat fisik → risiko kegagalan perangkat **TINGGI** |
| Status Phase I-B | **PARTIAL** (backup utama terverifikasi; redundansi **BELUM** tercapai karena tidak ada media kedua) |

**Kesimpulan utama:** Backup utama utuh dan terverifikasi. Namun seluruh salinan (primer) berada pada satu-satunya perangkat penyimpanan fisik (`/dev/vda`). Menyalin ke direktori lain pada filesystem yang sama **tidak** menyediakan redundansi terhadap kegagalan perangkat, sehingga tidak dilakukan. Redundansi yang sesungguhnya (media kedua / offsite) **belum terpenuhi**.

---

## 2. Existing Backup Verification (B1)

Lokasi: `/home/user/hbh-backup/`

| File | Ukuran (byte) | SHA-256 | Konsistensi dgn Phase I-A |
|------|---------------|---------|----------------------------|
| `hbh-full-history-f11e509.bundle` | 166.766 | `94754de470a196877c1c49a075343983ae1b2911e5cd61d51dad0a1cf68d853f` | ✅ sama persis |
| `hbh-source-f11e509.tar.gz` | 147.218 | `93f9b70f33a41f000743ec9b6d40a5601ed34fb0d33951dec60105a9c2dbd490` | ✅ sama persis |
| `hbh-full-history-f11e509.bundle.sha256` | 98 | — | ✅ ada |
| `hbh-source-f11e509.tar.gz.sha256` | 92 | — | ✅ ada |

**Bukti perintah:**
- `ls -la /home/user/hbh-backup/` → keempat file ada.
- `stat -c '%n %s' …` → bundle 166766, archive 147218 (cocok laporan I-A).
- `sha256sum …` → nilai di atas.
- `sha256sum -c hbh-full-history-f11e509.bundle.sha256` → `hbh-full-history-f11e509.bundle: OK` (exit 0).
- `sha256sum -c hbh-source-f11e509.tar.gz.sha256` → `hbh-source-f11e509.tar.gz: OK` (exit 0).
- `git bundle verify` → `f11e509… refs/heads/master`, *"records a complete history"* (exit 0).
- `tar -tzf hbh-source-f11e509.tar.gz >/dev/null` → `ARCHIVE READABLE OK`.

**Kesimpulan B1:** Backup utama **tidak berubah dan terverifikasi utuh**. Tidak ada perbedaan checksum → tidak ada penyalinan/penimpaan yang dilakukan.

---

## 3. Storage Discovery (B2)

| Sumber informasi | Temuan |
|------------------|--------|
| `df -h -x tmpfs -x devtmpfs` | Hanya `/dev/root` (21G, 4% used) |
| `findmnt -D` | `/` ← `/dev/vda` (ext4, 20.3G). Sisanya `tmpfs`/`devtmpfs` (bukan media persisten independen) |
| `lsblk -a` | **Satu** disk: `vda` 21.8G, mountpoint `/`. Tidak ada disk kedua |
| Direktori kandidat (`/mnt`,`/media`,`/tmp`,`/srv`,`/opt`,`/home/user`) | Semua **bagian dari root fs** (`/dev/vda` → `/`); bukan perangkat/partisi terpisah |
| Cloud terotorisasi | Tidak tersedia/diotorisasi; unggah dilarang tanpa persetujuan eksplisit |

**Klasifikasi (sesuai instruksi):**
- Direktori berbeda pada filesystem sama → **bukan** backup independen.
- Tidak ada partisi berbeda pada perangkat fisik berbeda.
- Tidak ada perangkat penyimpanan fisik berbeda.
- Tidak ada penyimpanan cloud independen yang diotorisasi.

**Kesimpulan B2:** **Tidak ada media penyimpanan kedua yang independen.** Seluruh ruang penyimpanan berujung pada satu perangkat fisik `vda`.

---

## 4. Secondary Backup Creation (B3)

**Keputusan: TIDAK DILAKUKAN.**

Alasan (sesuai batas operasional):
- Media kedua yang layak **tidak tersedia** (B2).
- Menyalin ke `/tmp`, `/mnt`, `/home`, dll. tetap berada pada `/dev/vda` yang sama → tidak memenuhi definisi redundansi terhadap kegagalan perangkat.
- Instruksi: *"Jika tidak ada media kedua yang tersedia, jangan memaksakan penyalinan."* dan *"Jangan menganggap direktori berbeda otomatis merupakan backup independen."*

Backup utama **tidak dipindahkan, tidak dihapus, tidak ditimpa**.

---

## 5. Checksum Comparison (B4)

Tidak ada salinan kedua yang dibuat → perbandingan checksum lintas-lokasi **N/A**.

Untuk catatan: checksum backup utama sudah divalidasi silang dengan laporan Phase I-A (B1) dan dinyatakan **identik**.

---

## 6. Preservation Assessment (B5)

| Tingkat perlindungan | Terpenuhi? | Keterangan |
|----------------------|-----------|------------|
| SINGLE COPY | ✅ | Backup ada di `/home/user/hbh-backup/` (1 salinan) |
| MULTIPLE COPIES, SAME DEVICE | ⚠️ bisa (tp tdk dilakukan) | Salinan tambahan akan tetap di `/dev/vda` → tetap rentan kegagalan perangkat |
| MULTIPLE DEVICES | ❌ | Tidak ada perangkat kedua |
| OFFSITE BACKUP | ❌ | Tidak ada media terpisah / cloud |

**Penilaian risiko:** **TINGGI** terhadap kegagalan perangkat tunggal (`/dev/vda`). Jika disk `vda` rusak/hilang, seluruh recovery artifact (bundle + archive) ikut hilang dan tidak ada fallback independen.

Tidak diklaim bahwa backup "aman dari kegagalan perangkat" karena seluruh salinan masih pada perangkat fisik yang sama.

---

## 7. Remaining Risks

| ID | Risiko | Severity | Mitigasi yang disarankan |
|----|--------|----------|---------------------------|
| R-B1 | Seluruh backup pada satu perangkat (`/dev/vda`) | **TINGGI** | Sediakan media kedua (drive eksternal / cloud terotorisasi) lalu salin bundle+archive+`.sha256` |
| R-B2 | Tidak ada offsite copy | TINGGI | Unggah ke cloud terotorisasi **setelah** persetujuan eksplisit, atau gunakan repo Git terpisah (private) sebagai mirror |
| R-B3 | Laporan fase sebelumnya sudah di-commit & di-PR (PR #1) | Rendah | Konfirmasi merge PR #1; laporan ini (I-B) masih untracked (lihat §8) |
| R-B4 | Bundle/archive bukan di GitHub | Rendah | GitHub menyimpan *source*, bukan *backup artifact*; pertimbangkan mirror artifact ke GitHub Release/repo terpisah bila diizinkan |

---

## 8. Final Assessment

**Kriteria keberhasilan Phase I-B:**

| # | Kriteria | Status |
|---|----------|--------|
| 1 | Backup utama berhasil diverifikasi | ✅ |
| 2 | Media kedua berhasil diidentifikasi | ❌ (tidak ada media kedua independen) |
| 3 | Salinan kedua berhasil dibuat | ❌ (tidak dilakukan — tidak ada medium layak) |
| 4 | Checksum kedua salinan cocok | N/A |
| 5 | Kedua lokasi dicatat | ⚠️ hanya satu lokasi (primer) |
| 6 | Tidak ada file sumber dihapus/ditimpa | ✅ |

**Status: PARTIAL.** Backup utama terverifikasi utuh, tetapi **redundansi belum tercapai** karena lingkungan hanya memiliki satu perangkat penyimpanan fisik (`/dev/vda`). Sesuai instruksi, tidak ada klaim redundansi berhasil dan tidak ada penyalinan dipaksakan.

**Konfirmasi batas operasional:**
- ✅ Tidak mengubah source code / konfigurasi / `pyproject.toml` / `.gitignore`.
- ✅ Tidak melakukan commit atau push (laporan ini **tidak di-commit**; dibiarkan untracked sesuai larangan B8).
- ✅ Tidak menghapus branch, tidak reset/rebase/merge/checkout.
- ✅ Tidak menghapus/memindahkan/menimpa backup utama.
- ✅ Tidak mengunggah ke cloud (tanpa persetujuan).
- ✅ Tidak memformat/mengubah partisi.
- ✅ Tidak menghapus file pengguna.

**Rekomendasi untuk mencapai COMPLETE (membutuhkan tindakan di luar Phase I-B / persetujuan):**
1. Sediakan media kedua yang **independen secara fisik** (drive eksternal USB/SSD, atau partisi disk berbeda, atau cloud terotorisasi).
2. Setelah tersedia & dinilai aman: buat direktori HBH di media tersebut, salin **byte-for-byte** keempat file, verifikasi ukuran + SHA-256 agar cocok dengan primer, lalu jalankan `git bundle verify` & `tar -tzf` pada salinan.
3. Jika menggunakan cloud/GitHub: **minta persetujuan eksplisit terlebih dahulu** (dilarang unggah tanpa izin).
4. Laporan I-B ini dapat di-commit & digabung ke PR #1 atas persetujuan pengguna (saat ini sengaja tidak di-commit).

---

## Ringkasan Artefak (primer, terverifikasi)

```
/home/user/hbh-backup/                      <- perangkat fisik: /dev/vda (/dev/root)
├── hbh-full-history-f11e509.bundle          166766 B  sha256:94754de470a196877c1c49a075343983ae1b2911e5cd61d51dad0a1cf68d853f
├── hbh-full-history-f11e509.bundle.sha256      98 B
├── hbh-source-f11e509.tar.gz               147218 B  sha256:93f9b70f33a41f000743ec9b6d40a5601ed34fb0d33951dec60105a9c2dbd490
└── hbh-source-f11e509.tar.gz.sha256           92 B
```

*Laporan dibuat tanpa mencantumkan token/credential. Semua temuan didasarkan pada bukti perintah aktual (ukuran, SHA-256, exit code, hasil `sha256sum -c`, `git bundle verify`, `tar -tzf`, `lsblk`/`findmnt`/`df`).*

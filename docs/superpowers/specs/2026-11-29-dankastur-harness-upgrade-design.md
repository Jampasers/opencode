# Rancangan Upgrade Harness Rekayasa AI DANKASTUR

## Tujuan

Tingkatkan repo OpenCode portable Windows ini dari organisasi berbasis prompt dan konfigurasi menjadi harness rekayasa yang lebih aman dan teruji, dengan mempertahankan perubahan lokal dan setup pengguna yang sudah berfungsi. Pengguna memilih pendekatan upgrade penuh bertahap, mengikuti urutan fase yang diminta. Rancangan ini tidak mengizinkan menimpa pekerjaan, commit, push, deployment, pemanggilan model langsung, atau tindakan destruktif.

## Kondisi dan bukti saat ini

- Checkout utama: branch `main`, HEAD `63272b99b61828f6f1dea10b49e1ecf49959e743`; working tree tidak bersih. Ada 14 path terlacak yang berubah dan sejumlah file baru berupa skrip, tes, fixture task, manifest skill, dokumen rancangan/rencana, serta konten `.worktrees/`. Semua harus dipertahankan; periksa diff sebelum mengedit.
- Worktree kedua `.worktrees/harness-focused-upgrade` berada di branch `harness-focused-upgrade`, masih pada commit baseline yang sama, dan tampak bersih. Jangan hapus atau menyentuhnya, dan jangan berasumsi tidak ada pekerjaan bernilai di sana.
- Perubahan lokal yang ada sudah mengimplementasikan sebagian kebijakan keamanan, ledger orkestrasi, fixture/runner task deterministik, profil/setup skill, batas proses CBM, dan CI Linux. Validasi yang ada lulus: 42 tes Python, 7 tes plugin, validator skill dan runner, serta `opencode debug config` menggunakan OpenCode 1.19.5 terpasang. Tidak ada pemanggilan provider langsung.
- Repo berisi 25 agent dan 394 direktori skill yang memiliki `SKILL.md` (bukan 397 seperti audit lama). Pertahankan roster dan setup skill `full` sebagai default.
- Source resmi OpenCode v1.19.5 pada tag commit `810c0eba1a7348036f8bdf61e6632d0c36c6876c` sudah diperiksa. Aturan permission dievaluasi berurutan; aturan cocok terakhir menang; `deny` menghentikan proses, termasuk dalam auto mode; aturan agent ditambahkan setelah aturan global/default; subagent mewarisi aturan `deny` dan `external_directory` dari parent. Pola Bash hanya pencocokan wildcard string, bukan parser shell. `external_directory` mengendalikan akses eksternal melalui tool file yang menghormati permission, bukan akses OS atau akses filesystem lewat Bash/plugin/MCP. `opencode debug config` membuktikan konfigurasi hasil resolusi valid, tetapi tidak menguji keputusan otorisasi per perintah.
- Generasi indeks graph `2026-11-28T18:51:17Z`, mode fast, bersifat indikatif terbaik dan sudah tertinggal dari sebagian perubahan lokal. `scripts/`, `docs/`, dan `evals/` tidak diindeks; gunakan pembacaan serta pencarian source untuk area tersebut. Cakupan `skills` dipaginasi/terpotong. Jangan membuat klaim negatif menyeluruh dari graph ini.
- Tes permission saat ini adalah tes kontrak statis, bukan tes perilaku matcher. Jangan melabelinya ulang. Dokumentasi OpenCode yang terindeks di Context7 hanya sampai 1.18.35; klaim versi tepat harus didukung source/runtime v1.19.5.

## Sasaran

1. Audit dan tingkatkan kebijakan permission berdasarkan semantik OpenCode 1.19.5; uji hal yang memang dapat diuji, dokumentasikan keterbatasan parsing shell.
2. Lengkapi dan verifikasi state task persisten, lease kepemilikan, aturan dependensi, serta bukti integrasi tanpa mengesankan lock kooperatif sebagai pencegah edit sewenang-wenang.
3. Sediakan evaluasi task deterministik dan terisolasi dengan hasil jujur PASS/FAIL/INCONCLUSIVE, penanganan proses aman, resolusi executable lintas platform, dan tanpa metrik rekaan.
4. Pastikan instalasi profil skill dan sinkronisasi live-ke-repo bersifat aditif, dapat dry-run, melacak kepemilikan, mencegah traversal, serta kompatibel dengan skill pengguna.
5. Perkuat penanganan proses anak CBM dan validasi perilaku plugin pada platform yang didukung.
6. Validasi referensi agent/skill dan konsistensi role/mode tanpa menghapus atau menggandakan role yang ada.
7. Tambahkan CI Linux dan Windows yang relevan; hapus atau ganti pengujian Playwright contoh yang tidak relevan, bukan mempertahankan badge hijau yang menyesatkan.
8. Selaraskan dokumentasi dan tata kelola versi dengan perilaku yang terbukti serta keterbatasan aktual.

## Bukan sasaran dan batasan

- Jangan menulis ulang organisasi 25 agent atau mengubah massal 394 skill demi konsistensi kosmetik.
- Jangan menambah dependensi tanpa kebutuhan yang terbukti; pertahankan Python stdlib, runtime/tes Node yang tersedia, OpenCode 1.19.5, model dan dependensi yang dipin kecuali ditemukan isu kompatibilitas/keamanan yang terverifikasi dan memerlukan keputusan pengguna.
- Jangan mengubah model default, memanggil model/provider langsung, deploy, publish, commit, push, menghapus branch/worktree, mereset riwayat, atau menjalankan operasi destruktif terhadap data/infrastruktur.
- Jangan menyebut prompt permission, filter glob, direktori sementara, timeout proses, lease ledger, atau konvensi worktree sebagai sandbox OS.
- Tidak ada otomatisasi yang membersihkan worktree/file pengguna tanpa dry-run yang ditinjau dan konfirmasi eksplisit.
- Quick Mode tetap tanpa seremoni; gunakan ledger hanya untuk pekerjaan yang memang memerlukan koordinasi multi-langkah.
- Jangan mengedit bagian hasil generate atau state setup global terkelola sebelum kepemilikan dan mekanisme regenerasinya diverifikasi.

## Alternatif

1. **Upgrade penuh bertahap (dipilih pengguna):** pertahankan perubahan lokal, audit implementasi yang ada, lalu lengkapi persyaratan sesuai urutan fase dan lakukan tes/gate di antara fase. Mencakup seluruh kebutuhan dengan perubahan yang mudah ditinjau dan dibatalkan.
2. **Subset keamanan P0 lebih dahulu:** selesaikan hardening/verifikasi keamanan dan tunda jalur lain. Risiko perubahan awal lebih rendah, tetapi tidak memenuhi cakupan upgrade penuh yang dipilih.
3. **Tulis ulang penuh:** ganti agent, skill, setup, dan runtime. Ditolak karena membuang perilaku yang berfungsi, memperbesar risiko regresi, dan bertentangan dengan syarat preservasi.

## Keputusan rancangan

### Fase 0 — discovery dan batas awal yang aman

Sebelum mengedit implementasi, catat status/branch/commit/diff terkini; tinjau file saat ini dan worktree alternatif; periksa inventaris agent, skill, CI, config, skrip, plugin, dan tes; verifikasi perilaku versi OpenCode yang dipin dari source/runtime; buat rencana fase dan catat hasil tes baseline. Jangan pernah menjalankan perintah mutasi pada worktree alternatif atau menimpa konten pengguna yang sudah ada. Cari referensi agent/skill dengan cakupan repo eksplisit, tidak termasuk `.worktrees` dan artefak/cache yang dihasilkan.

### Fase 1 — keamanan

Pertahankan kemudahan penggunaan pengembangan normal dalam repo. Audit seluruh permission efektif global dan per-agent, termasuk urutan aturan, pola path yang diekspansi, permission agent default, auto mode, dan pewarisan subagent. Secara eksplisit tolak force-push dan operasi penghancur riwayat Git meskipun dalam auto mode. Wajibkan persetujuan untuk penghapusan file destruktif, deployment production, operasi database destruktif, penghapusan infrastruktur, publish paket, dan tindakan irreversible lain; ingat bahwa `ask` dapat disetujui otomatis saat auto mode aktif. Tambahkan tes langsung terhadap matcher/runtime pinned jika tersedia antarmuka pengujian non-destruktif yang didukung; jika tidak, nyatakan tes sebagai tes kontrak statis dan cantumkan sintaks perintah yang tidak diuji. Uji string perintah langsung yang dipilih dan dokumentasikan terpisah bahwa glob tidak dapat memahami alias, wrapper, chaining, isi script, atau sintaks shell setara. Jelaskan bahwa deny path eksplisit tidak mencegah akses lewat shell/plugin/MCP. Jangan klaim sandbox.

### Fase 2 — orkestrasi

Pertahankan SQLite stdlib saat ini kecuali audit menemukan masalah kebenaran yang konkret. Validasi record/state task; wajibkan satu owner, scope relatif terbatas, dependensi valid, alasan blocker, dan bukti penerimaan sebelum DONE. Uji transaksi bersamaan serta kedaluwarsa/pemulihan lease. Nyatakan dengan jelas bahwa claim ledger hanya mengoordinasikan agent yang patuh dan tidak dapat mencegah edit langsung. Implementasikan manajemen worktree hanya jika benar-benar terhubung ke alur kerja task; wajibkan branch/baseline khusus task, pemeriksaan konflik, tes sebelum integrasi, dry-run cleanup, serta konfirmasi eksplisit sebelum menghapus worktree. Pertahankan `.worktrees/harness-focused-upgrade` tanpa disentuh. Prompt coordinator dan dokumentasi memakai empat mode operasi serta kontrak handoff/bukti yang sama; reviewer tetap independen dan hanya-baca.

### Fase 3 — evaluasi

Pisahkan validasi kontrak harness, smoke CLI, fixture deterministik, regresi, orkestrasi, keamanan, dan judge opsional. Mulai dari fixture deterministik representatif yang kecil (EVAL-001 yang ada adalah tes kontrak fixture, bukan bukti keberhasilan agent) dan grader stdlib dengan hasil PASS/FAIL/INCONCLUSIVE. Wajibkan baseline source yang dipin, validasi path aman, batas waktu/output proses, cleanup hanya atas path temporer yang dibuat sendiri, environment tersaring, opt-in eksplisit untuk invocation langsung dan command grader, serta tidak menyimpan secret/output provider mentah. Laporkan metrik hanya jika tersedia; definisikan Pass@k dan metrik lain hanya saat ada trial terukur dan comparable. Bandingkan model hanya dengan prompt, fixture, kondisi, dan penilaian deterministik yang sebanding; pertahankan model default sampai ada bukti.

### Fase 4 — skill dan plugin

Pertahankan `full` sebagai profil default dan instalasi bersifat aditif. Validasi identitas/path/dependensi manifest, siklus, keanggotaan profil, dan marker kepemilikan. Sediakan laporan dry-run untuk create/update/skip/delete; jangan hapus skill yang tidak dikelola. Lindungi sync dari traversal symlink, path tujuan tidak aman, file exclude/generated/cache/secret, nama duplikat, serta konflik live-vs-repo; pertahankan file yang hanya ada di repo. Untuk CBM, pertahankan timeout/stdout terbatas, penghentian proses anak yang aman, output tervalidasi, fallback kosong yang graceful, serta diagnostik minim risiko; uji hasil fake child termasuk error spawn/stdin, close/exit, JSON rusak, output berlebih, timeout, dan hook sesi. Hindari shell execution jika path executable tervalidasi dan spawn langsung memungkinkan; verifikasi resolusi perintah Windows.

### Fase 5 — konsistensi dan CI

Validasi setiap file/frontmatter agent, referensi dari instruksi agent/skenario/skill orkestrasi, dan referensi manifest terhadap nama/path yang benar. Hindari penggantian teks massal pada isi skill jika `@mention` mungkin hanya contoh, bukan routing runtime; klasifikasikan kandidat dan perbaiki hanya kontrak routing yang terkonfirmasi usang. Pertahankan roster 25 agent dan model turunan. CI Linux menjalankan validator deterministik, tes unit/plugin, serta validasi fixture saja. CI Windows menguji setup/sync dry-run pada PowerShell 5.1, path, resolusi npm `.cmd`, locking, dan cleanup aman tanpa secret production atau pemanggilan model langsung. Hapus workflow/contoh `playwright.dev` generik jika tidak ada UI repo; ganti hanya jika ada permukaan browser harness yang nyata.

### Fase 6 — dokumentasi dan tata kelola

Perbarui README dan dokumen yang sudah ada terlebih dahulu; tambahkan halaman hanya jika dibutuhkan untuk menjelaskan perilaku yang benar-benar diimplementasikan. Tandai setiap kapabilitas sebagai implemented, partial, planned, atau unsupported. Catat versi yang didukung beserta sumber kebenarannya; pin dan verifikasi sebelum upgrade, tanpa auto-upgrade hanya demi kebaruan. Pertahankan matriks evaluasi model sebagai prosedur sampai data terukur tersedia; jangan memberi peringkat model dari nama atau klaim vendor.

## Verifikasi dan gate

Untuk setiap fase, jalankan tes terfokus sebelum lanjut, lalu seluruh suite Python, tes plugin Node, validator, validasi fixture, pemeriksaan config/runtime jika sesuai, dan `git diff --check`. Tambahkan runner Windows nyata di CI; laporkan hasil Windows lokal terpisah dari CI. Jangan jalankan pemanggilan model langsung. Tinjau semua path yang dimodifikasi/baru dan pastikan perubahan awal tetap utuh. Laporkan tes yang tidak dijalankan dan blocker tanpa mengganti bukti perilaku dengan assertion statis.

## Keputusan tersisa untuk implementer

- Apakah test harness dapat menjalankan evaluator permission OpenCode 1.19.5 secara tepat tanpa efek samping; bila tidak, pertahankan batas tes kontrak statis.
- Apakah otomasi worktree bisa diintegrasikan dengan aman tanpa menyentuh worktree task lokal yang sudah ada; bila tidak, dokumentasikan operasi manual dan laporkan sebagai parsial.
- Fixture representatif mana yang dapat ditambahkan tanpa memperbesar repo berlebihan atau memerlukan layanan eksternal; utamakan fixture stdlib kecil.
- Setiap fitur tambahan yang membutuhkan dependensi baru atau perubahan versi pin harus diajukan sebagai keputusan/blocker, bukan diadopsi diam-diam.

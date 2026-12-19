# Rancangan Upgrade Harness Rekayasa AI DANKASTUR

## Kondisi dan bukti saat ini (2026-11-30)

- Checkout utama: branch `main`, HEAD `62cb21fb862c8bdaf120718195c72b8dc40d4ff3`, merge parents `63272b99b61828f6f1dea10b49e1ecf49959e743` dan `8cef658c39ef3dfe92978902f7fe7394f48afa63`; working tree bersih, tidak ada diff staged/unstaged maupun untracked. Baseline audit lama bukan HEAD aktif.
- Worktree lain berada di `C:/Users/mzida/.config/superpowers/worktrees/opencode/agent-ecosystem`, branch `feature/agent-ecosystem`, HEAD `d526f34367d9f93200dc1cb76054ccbd10290b0c`, status locked `initializing`. Jangan menyentuh, membersihkan, atau mengasumsikan isinya aman dibuang.
- Inventaris repo aktif: 25 agent, 394 direktori skill dengan `SKILL.md`, 7 kategori fixture evaluasi, ledger SQLite, manifest/profil skill, process wrapper CBM, CI Linux+Windows, setup/sync PowerShell, dan validator kontrak/reference. Profile default `full`; model tetap `9router-local/guwehj`; pin OpenCode `1.19.5` dan dependency tidak diubah.
- Verifikasi lokal: `python scripts/validate-skills`, `python scripts/skill_profiles.py validate`, `python evals/runner/run.py validate-task --task evals/tasks/EVAL-001.json`, `git diff --check`, dan `powershell -NoProfile -ExecutionPolicy Bypass -File tests/windows-smoke.ps1` lulus. `python evals/runner/run.py validate` gagal: hash baseline byte-sensitive tidak cocok pada seluruh 7 fixture setelah checkout CRLF; byte `README.txt` adalah `b'starter\\r\\n'`, sementara index menyimpan LF. Menormalkan CRLF ke LF menghasilkan hash terdaftar, jadi penyebab hash mismatch sudah terverifikasi sebagai checkout line-ending. Full Python suite lokal terhenti pada `git init` di tes integrasi setelah sekitar 90 detik; tes integrasi yang sama lulus sendiri dalam 4,8 detik, sehingga penyebab suite-order/environment belum ditentukan. Node plugin tests di Windows: 10/16 lulus; tes fake-child gagal sebelum mock dipanggil karena resolver executable default mengikuti platform host.
- CI hosted run untuk HEAD ini: Linux job lulus. Windows job mencapai Python 3.15.2; `test_all_required_fixture_categories_validate` lebih dulu ERROR akibat hash baseline, lalu run berhenti pada `git init` di `test_task_git_integration_scenarios_use_only_temporary_repo` dengan `KeyboardInterrupt`. Workflow tidak mencapai tes plugin maupun fixture CLI. Windows setup/sync smoke lokal lulus. Penyebab berhenti di `git init` belum terbukti; status CI bukan pengganti perbaikan lokal.
- OpenCode runtime `1.19.5`; `opencode debug config` berhasil dan meresolusikan konfigurasi, tetapi bukan uji keputusan izin. Tag upstream `v1.19.5` menunjuk source commit `810c0eba1a7348036f8bdf61e6632d0c36c6876c`. Source `Permission.evaluate` memakai aturan cocok terakhir (`findLast`); `Permission.ask` menolak bila salah satu pola menghasilkan `deny`, sebelum membuat permission request. Karena auto-respond hanya merespons request yang pending, explicit deny tidak dapat auto-approved. Subagent session membawa aturan `deny` dan `external_directory` dari parent session; permission eksplisit subagent bukan salinan penuh semua izin parent-agent. Matcher memakai wildcard string, bukan parser shell.
- Context7 hanya menyediakan dokumentasi sampai OpenCode `1.18.35`; semantik versi tepat diverifikasi dari source bertag v1.19.5 melalui GitHub CLI. Tes matcher di repo tetap static contract tests, bukan behavior tests. Source upstream memiliki unit tests untuk matcher, tetapi package/CLI lokal tidak mengekspos evaluator permission terpisah yang dapat dipakai repo ini tanpa mengintegrasikan test harness upstream.
- Tidak ada pemanggilan model/provider langsung. Git status akhir Phase 0 tetap bersih. Tidak ada file/worktree di luar repo yang diubah; tidak ada commit/push.

## Rancangan yang disetujui

Pertahankan komponen yang sudah bekerja dan tingkatkan secara incremental berdasarkan kegagalan terbukti. Urutkan kerja implementasi: (1) perbaiki reproduksi lintas-platform dan CI Windows yang merah, (2) audit dan hardening permission/security dengan klaim bukti yang akurat, (3) validasi ledger/ownership serta putuskan worktree automation hanya bila terhubung aman, (4) deterministic evaluation, (5) skill install/sync dan CBM plugin, (6) agent consistency, CI, serta dokumentasi/governance. Jangan melakukan rewrite, mengubah model/pin, menjalankan model live, menghapus worktree/branch, atau melakukan tindakan destruktif. Quick Mode tetap ringan. Worktree manager tidak wajib: bila isolasi nyata tidak dapat dibuktikan, pertahankan koordinasi kooperatif dan dokumentasikan batasnya.

**Status dokumentasi:** rancangan ini disetujui secara percakapan untuk dijadikan implementation plan; belum di-commit sesuai larangan eksplisit pengguna.

### Alternatif

1. **Upgrade penuh bertahap (dipilih):** pertahankan implementasi dan perubahan yang ada, mulai dengan memulihkan bukti CI Windows, lalu lengkapi fase lain berdasarkan celah terverifikasi.
2. **Subset keamanan P0:** fokus pada security dan test blockers; kapabilitas lain tetap partial.
3. **Tulis ulang penuh:** ditolak karena membuang perilaku yang berfungsi dan memperbesar risiko regresi.

### Keputusan rancangan

Gunakan implementasi yang ada sebagai baseline, validasi setelah tiap fase, dan laporkan fitur yang belum punya isolasi atau behavior evidence sebagai partial/unsupported. Jangan membuat ulang manifest, task store, fixture runner, installer, atau plugin tanpa bukti bahwa implementasi saat ini gagal memenuhi invariannya.

### Batas kompatibilitas permission v1.19.5

`deny` harus diletakkan setelah rule yang lebih luas yang mungkin cocok, karena last-match wins. Auto mode hanya mengubah penanganan izin yang meminta persetujuan; explicit deny tidak membuat pending request. Parent session deny dan `external_directory` menjadi ceiling untuk subagent melalui aturan session yang ditambahkan; subagent dapat memiliki izin sendiri yang berbeda dari parent-agent, sehingga uji harus menilai ruleset efektif yang benar. Wildcard Bash tidak memahami alias, wrapper, command chaining, isi script, atau efek plugin/MCP. Tidak ada behavior test matcher yang dapat diklaim hanya dari `debug config` atau tes konfigurasi lokal.

### Temuan yang harus menjadi acceptance gate awal

1. Semua 7 fixture harus mempertahankan checkout LF meski `core.autocrlf=true`, dan lolos validasi hash baseline tanpa mengubah byte snapshot atau nilai hash metadata.
2. Tes fake-child CBM harus berjalan konsisten di Windows dan POSIX tanpa bypass atas resolver production yang sedang diuji.
3. Tes integrasi Git task dan CI Windows harus selesai, bukan timeout/hang, sambil tetap menguji repository temporer.
4. Linux/Windows checks, security contract, dan setup/sync smoke tetap terpisah dalam laporan; test static tidak diberi label behavior.
5. Worktree terkunci yang tidak terkait tidak disentuh.

## Tujuan

Tingkatkan repo OpenCode portable Windows ini dari organisasi berbasis prompt dan konfigurasi menjadi harness rekayasa yang lebih aman dan teruji, dengan mempertahankan perubahan lokal dan setup pengguna yang sudah berfungsi. Pengguna memilih pendekatan upgrade penuh bertahap, mengikuti urutan fase yang diminta. Rancangan ini tidak mengizinkan menimpa pekerjaan, commit, push, deployment, pemanggilan model langsung, atau tindakan destruktif.

## Bukti dan batasan tambahan

Dokumen fase di bawah merupakan persyaratan desain untuk dikerjakan setelah implementation plan disetujui. Perintah `python -m unittest discover -s tests -p "test_*.py" -v`, `node --test tests/test_plugin_process.mjs`, dan validator fixture saat ini tidak semuanya lulus di Windows; hasil Phase 0 di atas adalah baseline yang authoritative. Hosted Windows CI untuk HEAD `62cb21f` berhenti pada tes Git task dan tidak mencapai plugin/fixture tests. Jangan menganggap hasil Linux yang hijau membuktikan kompatibilitas Windows.

---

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

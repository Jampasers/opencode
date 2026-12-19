# Dankastur Harness Upgrade Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Tingkatkan harness yang sudah ada secara incremental dan pulihkan bukti lintas-platform tanpa menghilangkan fitur, mengubah model/pin, menjalankan provider live, atau menyentuh worktree lain.

**Architecture:** Pertahankan implementasi Python stdlib, PowerShell 5.1, Node ESM, ledger SQLite, manifest, fixture runner, dan plugin yang ada. Perbaiki terlebih dulu kegagalan yang sudah punya root cause terverifikasi; untuk full-suite Git hang, diagnosis dan kumpulkan bukti sebelum mengubah kode. Jalankan acceptance gate per fase, klaim hanya yang terbukti, dan jangan menambah worktree manager kecuali ledger dapat terhubung aman ke isolasi nyata.

**Tech Stack:** Python stdlib + unittest; PowerShell 5.1; Node.js ESM built-in test runner; Git; OpenCode 1.19.5; GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-11-29-dankastur-harness-upgrade-design.md`

---

## File Map

- `evals/runner/run.py`: hash snapshot baseline fixture dan helper proses terbatas.
- `evals/fixtures/*/baseline/README.txt`, `evals/fixtures/*/task.json`: fixture snapshot dan hash metadata; pertahankan nilai hash jika normalisasi newline membuatnya stabil.
- `tests/test_eval_runner.py`: tes hash baseline lintas line-ending, validasi fixture, dan proses runner.
- `tests/test_orchestration.py`: fixture Git temporer dan tes integrasi ledger; jangan menyamakan kegagalan full-suite dengan kegagalan tes tunggal.
- `tests/test_plugin_process.mjs`, `plugins/cbm-augment-process.mjs`: injection platform/resolver executable pada unit test fake child dan validasi wrapper proses produksi.
- `.github/workflows/harness-validation.yml`: urutan tes Linux/Windows dan environment runner.
- `opencode.jsonc`, `tests/test_harness.py`, `tests/security_command_matrix.json`, `scripts/validate-skills`, `docs/security.md`: kontrak/config permission dan batas bukti.
- `scripts/orchestration.py`, `tests/test_orchestration.py`, `agents/*.md`, `docs/agents.md`: ledger kooperatif, kontrak peran, serta batas isolasi.
- `skills/manifest.json`, `scripts/skill_profiles.py`, `scripts/setup.ps1`, `scripts/sync.ps1`, `tests/windows-smoke.ps1`, `README.md`: setup, profil, sync aditif dan verifikasi Windows.
- `scripts/validate-skills`, tests agent reference, agent/skill docs: validasi inventory dan routing; hanya sentuh jika ada kegagalan konkret.

## Batas Global

- Preservasi semua perubahan pada `main`; worktree utama saat mulai adalah `62cb21fb862c8bdaf120718195c72b8dc40d4ff3` dan working tree pada saat rencana ini dibuat berisi perubahan spec yang belum di-commit.
- Worktree lain `C:/Users/mzida/.config/superpowers/worktrees/opencode/agent-ecosystem` berada pada branch `feature/agent-ecosystem`, HEAD `d526f34367d9f93200dc1cb76054ccbd10290b0c`, status locked `initializing`; jangan sentuh, unlock, hapus, atau jalankan cleanup.
- Pertahankan runtime OpenCode 1.19.5, model default `9router-local/guwehj`, dependencies, 25 agent, 394 skill, dan profile default `full`.
- Jangan membuat commit/push, deployment, publish, model/provider call, perubahan kredensial, operasi destruktif, atau perubahan file di luar workspace.
- Jangan mengklaim test statis sebagai behavior test atau permission/worktree/temp directory sebagai sandbox OS.
- Tidak ada cleanup worktree/file pengguna; jangan tambah otomasi worktree hanya untuk memenuhi daftar fitur.

## Tugas 1: Rencana test baseline dan failure reproduction

**Files:** Tidak mengubah kode. Bukti dicatat di laporan percakapan, bukan artefak/log baru yang memuat path sensitif.

- [ ] Jalankan baseline terisolasi: `python -m unittest tests.test_orchestration.OrchestrationTests.test_task_git_integration_scenarios_use_only_temporary_repo -v`; hasil harus lulus dan hanya membuat repo di `TemporaryDirectory`.
- [ ] Jalankan seluruh suite Python sekali dengan batas waktu tetap 120 detik: `python -m unittest discover -s tests -p "test_*.py" -v`; simpan urutan tes dan stack lengkap tanpa menghentikan proses secara manual.
- [ ] Jika berhenti lagi di tes Git, bandingkan eksekusi tes Git tunggal dengan eksekusi setelah tes sebelumnya dan periksa process state/timeout tepat di subprocess boundary. Jangan mengubah konfigurasi Git global atau menambah retry sebelum penyebabnya terbukti.
- [ ] Rekam baseline run/action ID yang ada: Linux job lulus; Windows Python suite gagal pada fixture hash lalu `git init` test dihentikan. Pengujian plugin dan fixture CLI belum tercapai pada workflow itu.
- [ ] Gate: akar masalah hang Git masih `unknown` hingga ada bukti reproduksi spesifik; jika tidak dapat diproduksi atau dijelaskan, jangan tambahkan perubahan pada ledger/Git test.

## Tugas 2: Pertahankan byte-sensitive fixture hash pada checkout Windows (TDD)

**Files:**
- Create/modify: `.gitattributes`
- Modify: `tests/test_eval_runner.py`
- Verify unchanged: `evals/runner/run.py` dan nilai hash pada `evals/fixtures/*/task.json`
- Normalize tracked fixture bytes once: `evals/fixtures/*/baseline/README.txt`

- [ ] Tambahkan regression test pada temp Git repository yang menetapkan `core.autocrlf=true`, memberi atribut `text eol=lf` pada baseline `.txt`, lalu memverifikasi checkout byte tetap LF. Repositori dan git config harus hanya temporer.
- [ ] Jalankan tes baru secara terarah dan pastikan ia gagal tanpa atribut LF eksplisit.
- [ ] Tambahkan rule `.gitattributes` yang sempit hanya untuk file `.txt` di bawah `evals/fixtures/**/baseline/`; jangan menandai semua baseline sebagai text agar binary snapshot tidak diubah.
- [ ] Pastikan checkout bytes saat ini untuk tujuh `README.txt` adalah LF; ubah hanya line endings yang diperlukan dan jangan ubah isi semantik atau hash metadata.
- [ ] Jalankan `python -m unittest tests.test_eval_runner -v` dan `python evals/runner/run.py validate`; seluruh fixture harus valid dengan hash raw byte yang sekarang terdaftar.
- [ ] Verifikasi `git ls-files --eol` menunjukkan `i/lf`, `w/lf`, dan atribut eol LF untuk tujuh baseline README; jalankan validasi di Linux/Windows CI dan `git diff --check`.
- [ ] Acceptance: hash tetap byte-sensitive (tidak mengubah `baseline_hash()`); Git checkout dengan `core.autocrlf=true` dan `false` menghasilkan baseline identik, tanpa mengubah data biner atau hash metadata.

## Tugas 3: Diagnosis full-suite Git hang, conditional fix only

**Files:**
- Potensial, hanya jika repro membuktikan: `tests/test_orchestration.py`
- Jangan ubah: `scripts/orchestration.py` kecuali trace membuktikan cacat implementasi ledger

- [ ] Buat reproducer terarah atas urutan suite yang memicu hang berdasarkan output Tugas 1; gunakan hanya repo/proses temporer.
- [ ] Ambil waktu, argv, cwd, executable yang benar-benar dipanggil, stdout/stderr sink, exit status, dan child process status dari tes pemicu. Jangan log environment secrets.
- [ ] Bandingkan `git init` pertama setelah suite sebelumnya dengan standalone command dan periksa apakah masalahnya test ordering, cleanup, pipe/file lock, Git process, atau runner.
- [ ] Jika dapat direproduksi, tambahkan regression test paling kecil yang gagal pada urutan bermasalah; jangan tambah timeout/retry yang sekadar menyembunyikan hang.
- [ ] Ubah hanya sumber state/cleanup yang terbukti, lalu jalankan tes terarah, kelas `OrchestrationTests`, dan full suite dua kali.
- [ ] Jika reproduksi tidak konsisten, dokumentasikan `inconclusive` dan jangan membuat patch spekulatif. CI Windows harus tetap mengeluarkan diagnosis/exit code jelas; perubahan workflow untuk timeout hanya boleh menambah batas waktu eksplisit, bukan mengabaikan kegagalan.

## Tugas 4: Konsistensi test plugin fake-child lintas-platform (TDD)

**Files:**
- Modify: `tests/test_plugin_process.mjs`
- Modify `plugins/cbm-augment-process.mjs` hanya bila bentuk injection diperlukan dan merupakan perubahan minimum

- [ ] Tambahkan `platform: process.platform` pada pemanggilan `augment` yang menggunakan fake child, atau injection setara yang tepat pada setiap test fake-child yang bisa mencapai resolver sebelum pemanggilan `spawnProcess`.
- [ ] Jalankan `node --test tests/test_plugin_process.mjs`; cek bahwa `graph context` dan oversized-output tests sekarang mencapai fake spawn di Windows dan semua existing behavior tetap diuji.
- [ ] Jangan ubah `resolveExecutable` production logic sebagai jalan pintas test; tes Windows eksplisit yang memberi `platform: 'win32'` tetap dipertahankan.
- [ ] Jalankan seluruh 16+ tes pada Node lokal dan Linux/Windows CI. Acceptance: fake dependency selalu dipakai, bukan binary CBM sistem; kasus resolver Windows tetap menguji aturan produksi dengan dependency filesystem yang diinjeksikan.

## Tugas 5: Audit security dan permission evidence

**Files:**
- Inspect/modify only when discrepancy: `opencode.jsonc`, `tests/test_harness.py`, `tests/security_command_matrix.json`, `scripts/validate-skills`, `docs/security.md`, `agents/*.md`

- [ ] Baca aturan final konfigurasi dan matrix tes. Periksa urutan yang relevan: last matching rule wins; explicit `deny` tidak jadi pending request sehingga tidak auto-approved; `ask` berisiko auto-respond di auto mode.
- [ ] Cocokkan parent/subagent effective rules terhadap source OpenCode v1.19.5, termasuk aturan `deny`/`external_directory` session yang ditambahkan dan permission eksplisit subagent; jangan menganggap izin parent tersalin seluruhnya.
- [ ] Jalankan `python -m unittest tests.test_harness -v` dan `python scripts/validate-skills`; pertahankan label static-contract-only untuk tes matcher repo.
- [ ] Hanya ubah permission bila ditemukan command/pola konkrit yang unsafe atau bertentangan dengan kebijakan. Untuk setiap perubahan, tambahkan test kontrak langsung untuk urutan/rule dan pertahankan safe command policy.
- [ ] Periksa dokumentasi `docs/security.md` menyatakan glob bukan parser shell, akses shell/plugin/MCP di luar model permission file tool, auto-mode caveat, runtime evidence, dan gap yang belum diuji.
- [ ] Jalankan `cmd /c "opencode --version"`, `cmd /c "opencode debug config"`, `python -m unittest tests.test_harness -v`, validator, `git diff --check`; runtime config validation bukan behavior authorization test.

## Tugas 6: Audit ledger dan klaim worktree (jangan tambah manager spekulatif)

**Files:**
- Inspect: `scripts/orchestration.py`, `tests/test_orchestration.py`, `docs/agents.md`, lima role dokumen terkait
- Modify: hanya tes/kode/doc yang memiliki invariant gagal terukur

- [ ] Jalankan `python -m unittest tests.test_orchestration -v` dan inspeksi tes scope, lease, stale owner, lifecycle, dependency, dan integration; gunakan DB sementara.
- [ ] Verifikasi lease adalah koordinasi kooperatif, scope bukan enforcement filesystem, klaim dilepas di state review, `DONE` perlu evidence, dan stale PID test tidak mengganggu proses lain.
- [ ] Pastikan dokumen tidak menyebut worktree sebagai fitur yang sudah terintegrasi. Saat ini CLI ledger tidak membuat Git worktree; lock ledger tidak mengisolasi editor.
- [ ] Jangan buat `scripts/worktrees.py` kecuali ada kebutuhan alur task yang disetujui, tes membuktikan integrasi ID ledger, dan cleanup dapat menjamin dry-run/konfirmasi tanpa menyentuh worktree existing. Default plan: dokumentasikan keterbatasan dan skip fitur ini.
- [ ] Jalankan seluruh tes ledger dua kali, termasuk `test_task_git_integration_scenarios_use_only_temporary_repo`; tidak ada command yang boleh menyasar working tree utama atau worktree `agent-ecosystem`.

## Tugas 7: Audit fixture runner dan security boundary

**Files:**
- Inspect: `evals/runner/run.py`, `tests/test_eval_runner.py`, tujuh fixture/task, `docs/evaluation.md`
- Modify hanya atas failure: file yang sama

- [ ] Setelah Tugas 2, jalankan seluruh `python -m unittest tests.test_eval_runner -v`, `python evals/runner/run.py validate`, dan `python evals/runner/run.py validate-task --task evals/tasks/EVAL-001.json`.
- [ ] Pastikan fixtures menggunakan baseline commit/path yang dipin sebagaimana kontrak saat ini; grader gagal/inconclusive tidak pernah dihitung sebagai PASS; command graders/live invocation perlu opt-in.
- [ ] Pastikan path absolut/traversal/symlink ditolak, output/report meredaksi data sensitif, temp workspace dibatasi pada lokasi milik runner, timeout/output cap teruji.
- [ ] Tinjau `bounded_process` dan Windows process cleanup dari source/test yang ada. Jangan menambah isolasi OS, metrik, fixture baru atau evaluasi provider live tanpa kebutuhan dan persetujuan terukur.
- [ ] Dokumen membedakan fixture deterministic dari routing contract dan live model evaluation; metrik biaya/token yang tidak tersedia tetap unavailable.

## Tugas 8: Audit skill installer/sync dan CBM process lifecycle

**Files:**
- Inspect: `skills/manifest.json`, `scripts/skill_profiles.py`, `scripts/setup.ps1`, `scripts/sync.ps1`, `tests/windows-smoke.ps1`, `plugins/cbm-augment-process.mjs`, `plugins/cbm-augment.ts`, `tests/test_plugin_process.mjs`
- Modify hanya bagian yang melanggar tes atau safety invariant

- [ ] Jalankan `python scripts/skill_profiles.py validate`, `python -m unittest tests.test_skill_profiles -v`, dan smoke PowerShell 5.1 dalam temp directory.
- [ ] Verifikasi setup/sync dry-run tidak menulis, setup aditif, collision unowned dilewati, konflik dilaporkan, file repo-only tidak dihapus, path destinasi berada di root aman, serta symlink/cache/artifact diabaikan.
- [ ] Jalankan tes plugin sesudah Tugas 4; cek timeout, byte cap, nonzero exit, invalid JSON, stdout/stdin error, settled-once, context shape, serta log tidak membocorkan payload/credential/stderr mentah.
- [ ] Jangan menambah dependensi, mengubah pin, install global packages, atau menjalankan sync live ke repo/config pengguna.

## Tugas 9: Validator/agent/CI/documentation minimal

**Files:**
- Inspect: `scripts/validate-skills`, tests agent-reference, `agents/*.md`, `skills/it-leader-orchestration/SKILL.md`, `.github/workflows/harness-validation.yml`, `README.md`, `AGENTS.md`, `docs/agents.md`, `docs/security.md`, `docs/evaluation.md`
- Modify hanya jika validator/kontrak/CI gagal setelah fase-fase di atas

- [ ] Jalankan validator agent/skill dan tes agent-reference; jangan mass-rewrite 25 agent/394 skill atau menafsirkan contoh `@mention` sebagai routing.
- [ ] Periksa workflow Linux/Windows menjalankan tahap yang ekuivalen dan gagal segera pada test error; workflow tidak menggunakan secret/provider/deploy. Jangan ubah matrix/versi runner kecuali ada bukti incompatibility.
- [ ] Periksa contoh Playwright sebelum menghapus; hanya hapus jika tidak ada permukaan UI repo dan dependensi tidak dibutuhkan komponen lain. Jangan melakukan perubahan kosmetik unrelated.
- [ ] Sinkronkan dokumentasi status `implemented`/`partial`/`planned`/`unsupported` dengan bukti aktual; prioritaskan edit halaman yang sudah ada.

## Tugas 10: Gate final dan pelaporan

**Files:** file implementasi yang telah disetujui dalam tugas terdahulu; tidak membuat laporan file baru kecuali diminta.

- [ ] Jalankan persis: `python scripts/validate-skills`; `python scripts/skill_profiles.py validate`; `python -m unittest discover -s tests -p "test_*.py" -v`; `node --test tests/test_plugin_process.mjs`; `python evals/runner/run.py validate`; `python evals/runner/run.py validate-task --task evals/tasks/EVAL-001.json`; `git diff --check`.
- [ ] Jalankan `cmd /c "opencode --version"`, `cmd /c "opencode debug config"`, dan `powershell -NoProfile -ExecutionPolicy Bypass -File tests/windows-smoke.ps1`. Tidak ada perintah provider/model invocation.
- [ ] Jika Linux runner tersedia lokal/CI, laporkan hasilnya terpisah dari Windows dan jangan menyimpulkan Windows lulus dari Linux.
- [ ] Periksa `git status --short`, diff semua file, file untracked, secrets, path di luar workspace, dan pastikan tidak ada perubahan pada worktree lain. Hindari membaca/menyentuh worktree locked bila status repo sudah dapat diverifikasi lewat `git worktree list`.
- [ ] Laporkan tiap capability: implemented, partial, blocked, atau unsupported; sertakan command/output terukur dan tes yang tidak dijalankan.
- [ ] Jangan commit atau push.

## Gates

- Tugas baru mulai setelah tes/rencana untuk tugas terdahulu lulus atau blocker dicatat jelas.
- Acceptance blocker awal: tujuh fixture valid pada CRLF dan LF; plugin fake-child tests berjalan lintas OS; full Python suite selesai tanpa timeout/hang; setup/sync smoke tetap lulus; perubahan security tidak mengurangi safe workflow.
- Git integration test tunggal lulus pada baseline lokal dalam 4,8 detik, tetapi full suite berhenti ketika mencapai `git init`; akar masalah urutan suite belum diketahui. Jangan laporkan suite lengkap lulus sampai command lengkap lulus.
- Tidak ada permission behavior test repository yang diklaim; tes matcher lokal tetap static contract tests kecuali ada evaluator non-destructive yang benar-benar dipakai.
- Tidak ada worktree management/isolation capability baru yang diklaim tanpa integrasi runtime teruji.
- Tidak ada commit/push, model live, deployment, atau tindakan destruktif.

## Review Diri atas Rencana

- **Cakupan spec:** security di Tugas 5; ledger/worktree di Tugas 6; evaluasi di Tugas 7; skill/setup/sync dan plugin di Tugas 8; consistency/CI/docs di Tugas 9; baseline/test blockers di Tugas 1–4; gate/report di Tugas 10.
- **Akar masalah:** fixture CRLF terbukti lewat `git ls-files --eol` dan hash kanonis menyamai metadata. Git hang belum terjelaskan; plan membatasi diagnosis sebelum patch. Plugin failure terbukti karena fake-child test memakai host `process.platform` sebelum fake spawn.
- **Scope aman:** tidak menghapus file, tidak mengubah model/dependencies, tidak menyentuh worktree lain, tidak menambah fixture/manager spekulatif.
- **No placeholders:** tiap task menyebut file, perintah, kriteria hasil, serta kondisi berhenti.
- **Review concurrency:** satu agent mengubah file dalam urutan; tugas berurutan menggunakan file yang tumpang tindih sehingga tidak diparalelkan.

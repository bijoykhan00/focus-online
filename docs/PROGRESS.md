# Progress — Focus Online ISP platform

## Phase 0 — questions and inventory (in progress, started 2026-12-11)

### Done
- Development and test environment decided: docs/adr/0001-development-and-test-environment.md (Accepted 2026-12-11).
  - Code on the owner's Windows PC (no Docker, no WSL; PHP 8.4 + Composer to be installed).
  - Container tests in CI and in Compose project `focus-isp-dev` on 172.16.2.14, started by the owner.
  - CHR lab on separate ESXi VMs; load tests on a separate temporary test VM.
  - Private GitHub repository; the server pulls with a read-only deploy key.
- CLAUDE.md, docs/PROMPT.md and docs/phase0-answers.md (new section 11) updated to match.
- SNMP capture sanitiser: `tools/snmp_sanitiser.py` (Python 3.8+ standard library), tests in `tools/tests/` (27 passing on Python 3.14.7). Run: `python3 -m unittest discover -s tools/tests -v`. Usage in docs/phase0-answers.md (SNMP section).
- GitHub private repository `bijoykhan00/focus-online`: remote `origin` added; default branch is `master` (the platform); the unrelated website history moved to branch `Focus-Online-Webside` (owner, 2026-12-11).
- Git rule: Claude Code commits locally; only the owner pushes.
- Local PHP 8.4.28 + Composer 2.11.4 installed under `G:\tools` (user Path only); `php -v` without warnings and all 10 required extensions load (output in docs/phase0-answers.md section 11). The owner turned off Windows Smart App Control, which had blocked 7 extension DLLs; Claude Code changes no Windows policy or registry setting.

### Waiting for the owner
- Add a read-only deploy key on the server for `git pull`.
- After cloning on the server and before Step 2: run `python3 -m unittest discover -s tools/tests -v` on the server (Python 3.10) and confirm all 27 tests pass.
- Fill docs/phase0-answers.md. Needed before Phase 1: section 10 (server inventory, domain/HTTPS, backup target) and section 11. Needed before Phase 3: sections 1, 2, 3, 5. Needed before Phases 4–5: sections 4, 6, 7, 8, 9.
- Capture each OLT, run the sanitiser, review the reports, commit `fixtures/snmp/`.

### Open questions
- Sanitiser tested only on Python 3.14.7 (Windows); the server test run above confirms Python 3.10 — VERIFY ON SITE.
- MAC-indexed tables other than BRIDGE-MIB/Q-BRIDGE-MIB FDB (vendor ONU MAC tables) are not rewritten in the OID index; add each one to `MAC_INDEXED_PREFIXES` before capturing it.
- ESXi capacity for CHR and load-test VMs — VERIFY ON SITE.
- Dev ports, dev subnet and the DOCKER-USER egress rule — Phase 1, after the host inventory (VERIFY ON SITE).

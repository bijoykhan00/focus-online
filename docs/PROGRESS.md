# Progress — Focus Online ISP platform

## Phase 0 — questions and inventory (in progress, started 2026-12-11)

### Done
- Development and test environment decided: docs/adr/0001-development-and-test-environment.md (Accepted 2026-12-11).
- SNMP capture sanitiser: `tools/snmp_sanitiser.py` (Python 3.8+ standard library), tests in `tools/tests/` (27 passing on Python 3.14.7). Run: `python3 -m unittest discover -s tools/tests -v`. Usage in docs/phase0-answers.md (SNMP section).
  - Code on the owner's Windows PC (no Docker, no WSL; PHP 8.4 + Composer to be installed).
  - Container tests in CI and in Compose project `focus-isp-dev` on 172.16.2.14, started by the owner.
  - CHR lab on separate ESXi VMs; load tests on a separate temporary test VM.
  - Private GitHub repository; the server pulls with a read-only deploy key.
- CLAUDE.md, docs/PROMPT.md and docs/phase0-answers.md (new section 11) updated to match.

### Waiting for the owner
- Create the GitHub repository, add the remote, push.
- Install PHP 8.4 + Composer on the PC.
- Fill docs/phase0-answers.md. Needed before Phase 1: section 10 (server inventory, domain/HTTPS, backup target) and section 11. Needed before Phase 3: sections 1, 2, 3, 5. Needed before Phases 4–5: sections 4, 6, 7, 8, 9.

- Capture each OLT, run the sanitiser, review the reports, commit `fixtures/snmp/`.

### Open questions
- Sanitiser tested only on Python 3.14.7 (Windows); first run on the capture machine (Ubuntu 22.04 ships 3.10) confirms 3.10 — VERIFY ON SITE.
- MAC-indexed tables other than BRIDGE-MIB/Q-BRIDGE-MIB FDB (vendor ONU MAC tables) are not rewritten in the OID index; add each one to `MAC_INDEXED_PREFIXES` before capturing it.
- ESXi capacity for CHR and load-test VMs — VERIFY ON SITE.
- Dev ports, dev subnet and the DOCKER-USER egress rule — Phase 1, after the host inventory (VERIFY ON SITE).

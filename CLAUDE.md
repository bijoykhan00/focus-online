# Focus Online ISP Platform — project memory

## Source of truth
- Full specification (always follow it): @docs/PROMPT.md
- Owner's answers to the Phase 0 questions: @docs/phase0-answers.md
- Technical reference — read it before any router, OLT, logging, notification or hosting work: `docs/technical-appendix.md` (its section A overrides the command examples in the research report)
- Background research (Bangla, every claim linked to its source): `docs/research/api-mode-notifications-report.md`
- Owner's command outputs (host inventory, router checks): `docs/phase0-outputs/`
- Sanitised OLT SNMP captures: `fixtures/snmp/<olt-name>/` (raw captures in `fixtures/private/` are never opened)

## Current status (update after the owner approves a phase)
- Current phase: 0
- Last approved phase: none

## Environments
- Development (ADR 0001): Claude Code writes code on the owner's Windows PC at `G:\dev\focus-online` (no Docker, no WSL; PHP 8.4 + Composer + Node 24 for scaffold, Pest unit tests, Larastan, Pint, Vite). Tests that need containers run in CI (GitHub Actions) and in the Compose project `focus-isp-dev` on 172.16.2.14, started by the owner, who pastes the output.
- `focus-isp-dev`: own clone and directory, `docker compose -p focus-isp-dev`, prefix `focus-isp-dev-`, own ports (never 80/443/5140), hard limits, synthetic data only, never production credentials, DOCKER-USER egress block to production router/OLT subnets.
- MikroTik CHR lab: separate CHR VMs on ESXi. Load tests: a separate temporary test VM on ESXi. Neither runs on 172.16.2.14.
- Git: private GitHub repo; the server pulls with a read-only deploy key.
- Production: the shared VM 172.16.2.14 (Ubuntu 22.04, upgrade to 24.04 planned; 23 GiB RAM) that already runs LibreNMS, Ollama, Open WebUI and Portainer. Follow the HOSTING section of docs/PROMPT.md exactly.
- Deploy only through git: Claude Code commits locally and never pushes; the owner pushes (`master` is the default branch), then runs `git pull` and `docker compose -p focus-isp ...` on the server from your written instructions. Done by hand by the owner: creating `.env` and the external database volume.
- Keep LF line endings (see .gitattributes). Set executable bits with `git update-index --chmod=+x <script>` (Windows does not keep them). Every runtime script must run in a Linux container or on Ubuntu.

## Rules for every session
- Work only on the current phase. Show a plan first and wait for the owner's OK before writing code.
- No RADIUS: subscribers stay as local PPP secrets on the MikroTik routers; the platform manages them through the RouterOS API.
- You propose; the owner applies every production change. Never ssh/scp/rsync to, or point Docker, DOCKER_HOST or Portainer at, 172.16.2.14 or any production system (routers, OLTs, LibreNMS, Umbrella, databases). Develop against the CHR lab (v6 and v7) and sanitised fixtures; for every production change write a script plus a rollback script for the owner.
- Never run any `docker ... prune` command, `docker compose down -v`, or a Docker daemon restart without the owner's approval; never touch other projects' containers, volumes, networks or files.
- This repo already contains CLAUDE.md, docs/, fixtures/, .claude/, .gitignore and .gitattributes. Scaffold the application without deleting them; merge (never replace) .gitignore and .gitattributes.
- Secrets live only in .env (git-ignored) or encrypted in the database; never in the repo, logs or chat. You cannot read .env: add new keys to .env.example and ask the owner to set them.
- Never ask for, read or paste real customer data (names, phone numbers, NID, addresses, PPPoE passwords) or staff phone numbers. Real data stays in git-ignored files that you do not open; tests use synthetic data.
- Never invent versions, commands, RouterOS fields, log formats, OIDs, API endpoints or legal rules. Cite the docs or captured device output; otherwise tag it (VERIFY IN LAB / VERIFY ON SITE / VERIFY-LEGAL) and add it to the phase's open-questions list.
- Every feature ships with tests. When you say something works, show the command you ran and its output.
- Record decisions as ADRs in docs/adr/ and phase progress in docs/PROGRESS.md. Keep this file under 200 lines.
- The owner writes in Bangla or Banglish. Explain in Bangla (Bengali script) with technical terms in English. Write all code, comments, commit messages and docs in English.

## Commands
(Fill in during Phase 1: start the stack, run tests, run linters, run migrations.)

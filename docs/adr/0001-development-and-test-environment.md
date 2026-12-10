# ADR 0001 — Development and test environment

- Status: Proposed (the owner marks it Accepted)
- Date: 2026-12-11
- Supersedes: the "Development" lines in CLAUDE.md and docs/PROMPT.md that described WSL 2 or an Ubuntu dev VM

## Context

- The repository lives at `G:\dev\focus-online` on the owner's Windows 11 PC. That PC has no Docker and no WSL.
- Checked on the PC (2026-12-11): `node v24.19.0`, `npm 11.17.0`, `git 2.55.0.windows.3`; `php`, `composer` and `docker` not installed; `core.autocrlf=true`; no git remote; branch `master`.
- The owner's workflow: Claude Code writes code on the PC; the owner commits and pushes; the owner ssh's into 172.16.2.14, runs `git pull` and `docker compose` there.
- Testing that needs containers also runs on 172.16.2.14, in a separate Compose project `focus-isp-dev`, with resource limits, started by the owner.
- 172.16.2.14 is the shared production VM (LibreNMS, Ollama, Open WebUI, Portainer). The rules in docs/PROMPT.md (HOSTING) still apply to it.

## Decision

### Where each activity runs

| Activity | Where | Who runs it |
|---|---|---|
| Writing code and docs | Owner's PC, `G:\dev\focus-online` | Claude Code |
| Laravel scaffold, Composer, Pest unit tests, Larastan, Pint | Owner's PC (PHP 8.4 + Composer for Windows, installed by the owner) | Claude Code, output shown in chat |
| Vite build, TypeScript type-check, frontend unit tests | Owner's PC (Node 24) | Claude Code, output shown in chat |
| Feature/integration tests that need PostgreSQL/TimescaleDB or Valkey | CI on GitHub Actions with service containers (set up in Phase 1) and `focus-isp-dev` on 172.16.2.14 | CI / owner |
| MikroTik CHR v6 and v7 integration tests | `focus-isp-dev` containers on 172.16.2.14 talking to CHR VMs on ESXi | Owner |
| MikroTik CHR lab | Separate small CHR VMs on the ESXi host (7.24.7, 7.25.2, 7.15.2, 6.49.x), never on 172.16.2.14 | Owner creates; Claude Code writes the setup steps |
| Load tests (k6 with 25k–100k seeded clients, router polling at scale) | A separate temporary test VM on ESXi, never 172.16.2.14 | Owner |
| Production | Compose project `focus-isp` on 172.16.2.14 | Owner |

Source code is shared only through git: a private GitHub repository. The server pulls with a read-only deploy key. How images reach the server (CI-built images vs building on the server) is decided in a Phase 1 ADR.

### Guardrails for `focus-isp-dev` on the shared host

1. Separate git clone in its own directory, apart from the production clone. The owner chooses both paths and records them in docs/phase0-answers.md, section 11.
2. Always run `docker compose -p focus-isp-dev ...`. Container names start with `focus-isp-dev-`. The project has its own networks, its own external database volume, its own `.env` and its own APP_KEY. Never use `--remove-orphans`.
3. It never publishes 80, 443 or 5140. It uses its own ports, bound to 172.16.2.14 and never 0.0.0.0. Phase 1 chooses them from the `ss -tulpn` inventory.
4. Every service has hard limits (memory, cpus, pids, `memswap_limit`) and json-file log rotation. The Phase 1 memory budget counts these limits next to LibreNMS, Ollama, Open WebUI and production `focus-isp`. The owner may stop the dev project at any time.
5. Synthetic data only. The dev project never receives production router or OLT credentials, real customer data or real staff phone numbers.
6. Egress block. Containers leave the host with the source address 172.16.2.14, which is the address the production routers will allow for API-SSL. A DOCKER-USER rule therefore drops traffic from the dev network's subnet to the production router and OLT management subnets. Phase 1 delivers this rule as a script plus a rollback script; the owner applies it.
7. The rules in CLAUDE.md stay: Claude Code never uses ssh, scp or rsync to reach 172.16.2.14, and never points Docker, DOCKER_HOST or Portainer at it. No `prune`, no `docker compose down -v`, no daemon restart without the owner's approval.

### Feedback loop for test results

- Commands run on the PC: Claude Code shows the command and its output.
- Commands run on the server or in CI: the owner pastes the output, or Claude Code reads CI results with `gh` if it is installed. Claude Code quotes that output when it states that something works.
- Claude Code writes every server command as exact, copy-ready instructions.

### Windows specifics

- `.gitattributes` (`* text=auto eol=lf`) keeps LF in the repository. With `core.autocrlf=true` the Windows working tree may show CRLF; the server checkout gets LF.
- Windows does not keep the executable bit. Set it in git with `git update-index --chmod=+x <script>`.
- Every runtime script still targets Linux containers or Ubuntu.

## Consequences

- Positive: no Docker or WSL needed on the PC; unit tests and static analysis still run locally; CHR and load tests do not compete with LibreNMS and Ollama for RAM and CPU.
- Negative: tests that need PostgreSQL, Valkey or CHR have a slower loop (push, pull, run, paste). CI with service containers reduces this.
- Risk: the dev stack shares the production host. Hard limits, separate names and ports, synthetic data and the egress block contain it.
- Extra infrastructure: CHR VMs and a temporary load-test VM on ESXi; capacity is VERIFY ON SITE (Phase 0, section 11).

## Open questions

- ESXi free CPU, RAM and disk for 4 CHR VMs and 1 load-test VM — VERIFY ON SITE.
- Dev ports, dev network subnet and the exact DOCKER-USER rule — Phase 1, after the host inventory (VERIFY ON SITE).
- Reachability: 172.16.2.14 to the CHR VMs on 8729/tcp, CHR VMs to the dev syslog port on 172.16.2.14/udp — VERIFY ON SITE.

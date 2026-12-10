# Technical appendix — Focus Online ISP platform (verified Dec 2026)

> Reference material for the coding agent and the owner.
> - Re-check every command in the MikroTik CHR lab, and every OID by snmpwalk on the real device, before using it.
> - Never apply anything here to a production router or OLT without the owner's explicit approval.
> - Sections B, C, E and F summarise the December 2026 research report in `docs/research/api-mode-notifications-report.md` (Bangla). Every claim there links to its source, and its last table lists all open lab/site/legal checks (L1–L18, S1–S12, G1–G4; S7 is already fixed in this kit). Section A of this appendix overrides the command examples in that report.
> - Numbers in square brackets in sections D and G point to the earlier research's source list at the end of this file.

## A. RouterOS commands (API mode, no RADIUS; test on CHR first; the owner runs them in production)

```text
# 1. Unique identity (v6 and v7)
/system identity set name=CTG-NAS-01

# 2a. API user on v7 7.25+ (available-from and tls-version are documented for 7.25)
/user group add name=focus-api policy=api,read,write,test
/user add name=focus-api group=focus-api address=172.16.2.14/32 password=<UNIQUE_PASSWORD_FOR_THIS_ROUTER>
/ip service set api-ssl available-from=172.16.2.14/32 certificate=<CERT_NAME> tls-version=only-1.2

# 2b. API user on v7 older than 7.25 (e.g. 7.24.x, 7.15.2) — use address= until lab check L11 passes;
#     enforce TLS 1.2+ in the platform's client instead of tls-version
/user group add name=focus-api policy=api,read,write,test
/user add name=focus-api group=focus-api address=172.16.2.14/32 password=<UNIQUE_PASSWORD_FOR_THIS_ROUTER>
/ip service set api-ssl address=172.16.2.14/32 certificate=<CERT_NAME>

# 2c. API user on v6 (6.49.x) — policy names and the "!" rule: VERIFY IN LAB
/user group add name=focus-api policy=api,read,write,test,!local,!telnet,!ssh,!ftp,!reboot,!policy,!winbox,!password,!web,!sniff,!sensitive,!romon
/user add name=focus-api group=focus-api address=172.16.2.14/32 password=<UNIQUE_PASSWORD_FOR_THIS_ROUTER>
/ip service set api-ssl address=172.16.2.14/32 certificate=<CERT_NAME>

# 3. Disable the plain API — only after 24 hours of evidence that nothing else uses it
#    (API logins in the router's logs, plus the Umbrella vendor's written answer)
/ip service set api disabled=yes

# 4. Send a copy of PPP logs to the platform (the existing Umbrella logging stays untouched) — VERIFY IN LAB on every version in use
#    v7
/system logging action add name=focusisp target=remote remote=172.16.2.14 remote-port=5140 src-address=<ROUTER_MGMT_IP> remote-log-format=syslog syslog-time-format=iso8601
/system logging add topics=account action=focusisp
/system logging add topics=pppoe,!account,!debug action=focusisp
#    v6
/system logging action add name=focusisp target=remote remote=172.16.2.14 remote-port=5140 src-address=<ROUTER_MGMT_IP> bsd-syslog=yes
/system logging add topics=account action=focusisp
/system logging add topics=pppoe,!account,!debug action=focusisp

# 5. Hardening (use address= on v6 and older v7, available-from= on 7.25+)
/ip service set telnet disabled=yes
/ip service set ftp disabled=yes
/ip service set www disabled=yes
/ip service set www-ssl disabled=yes                    # only if WebFig/REST over HTTPS is not used
/ip service set winbox address=<MGMT_SUBNET>
/ip service set ssh address=<MGMT_SUBNET>
/tool mac-server mac-winbox set allowed-interface-list=<MGMT_INTERFACE_LIST>   # VERIFY IN LAB
/ip firewall service-port set sip disabled=yes

# 6. SNMP — first look at what exists: /snmp print  and  /snmp community print
/snmp community add name=<SNMP_COMMUNITY> addresses=172.16.2.14/32 read-access=yes write-access=no
/snmp set enabled=yes contact="NOC Focus Online" location="<POP name>" trap-community=<SNMP_COMMUNITY> trap-version=2 trap-target=<EXISTING_TARGETS>,172.16.2.14
#    then restrict or disable the default "public" community (exact command: VERIFY IN LAB)
```

Notes:
- Replace every `<...>` placeholder with a real value. Use a different API password on each router. Port 5140/udp must be free on 172.16.2.14 (514 is LibreNMS's).
- `sensitive` (needed to read PPP passwords?) is check L8. If `write` alone can set passwords: add `sensitive` only while importing existing passwords (v7: `policy=api,read,write,test,sensitive`; v6: `sensitive` instead of `!sensitive`), then remove it. If it cannot: keep `sensitive` with the compensating controls listed in docs/PROMPT.md (MIKROTIK, API user and access).
- API-SSL needs a certificate on the router (the platform's own CA, pinned in the client; the CA key stays outside the repo). Without one, API-SSL accepts only anonymous Diffie-Hellman ciphers. The exact certificate commands: VERIFY IN LAB.
- Before restricting the API to 172.16.2.14, confirm which source IP the router sees from the platform's containers (expected 172.16.2.14). `/user active print` shows only current connections — some Bangladeshi log servers poll PPPoE sessions through the API, so follow the 24-hour evidence rule.
- Lock-out risk: before restricting `winbox`/`ssh`/MAC-WinBox, turn on Safe Mode and make sure the IP you are connected from is inside `<MGMT_SUBNET>`.
- `trap-target` replaces the whole list: include any targets that already exist. Create our community before pointing `trap-community` at it. After changing the SNMP community, update the same device in LibreNMS.
- Logging: production still runs 7.15.2; remote log lines carry the hostname only since 7.17, so the platform identifies the router by source IP (`src-address`, VERIFY IN LAB on v6). The second rule's `!account` stops the logout line arriving twice (check L14). The `account` topic also logs admin WinBox/SSH logins.

## B. RouterOS API-mode facts (both = v6 and v7)
- Ports 8728 (plain) and 8729 (API-SSL). Since 6.43 login is one `/login =name= =password=` sentence; the old MD5 challenge was removed in 6.45 (community reports).
- v7.25 `/ip service` has `available-from` (replaces the deprecated `address`), `tls-version` and `max-sessions` (default 20, range 1–1000). v6 equivalents: unknown (L11).
- API: `set`/`remove` take no queries — `print =.proplist=.id ?name=...` first. No regex (`~`) in API queries; no `where` in print. Errors come as `!trap` with message and category. `.id` changes after remove/add.
- Writable `/ppp/secret` fields (7.24): name, password, service, profile, caller-id, local-address, remote-address, routes, ipv6-routes, remote-ipv6-prefix, limit-bytes-in, limit-bytes-out, disabled. For PPPoE, `caller-id` is the client MAC in capitals.
- Read-only on v7 (7.24): last-logged-out, last-caller-id, last-disconnect-reason (peer-request, hung-up, idle-timeout, session-timeout, reset, reboot, port-error, nas-error, nas-request). v6: last-logged-out is confirmed (6.45+, `print detail` / `get`); last-caller-id and last-disconnect-reason are unknown — read them if present (L6).
- No MikroTik document says editing a secret changes a live session; practice is set the secret, then `/ppp active remove` (L1). A profile rate-limit change leaves running dynamic queues at the old speed (L2).
- Direction: profile `rate-limit` rx = subscriber upload, tx = subscriber download; `/ppp active` `bytes` = router transmit first (subscriber download), receive second. Interface and queue order: L4.
- The interface `<pppoe-USER>` is created on connect and removed on disconnect; a dynamic simple queue exists only when the profile has a `rate-limit` (inferred), so dual-speed queue-tree profiles may have none. Counters are expected to restart each session (L4). Duplicates become `<pppoe-USER-1>`, `-2`. Use `only-one=yes` (profile) and `one-session-per-host` (PPPoE server). Whether `/ppp active` fills `bytes` for PPPoE is L3.
- The logout line most likely reads `<user> logged out, <session-seconds> <bytes-in> <bytes-out> <packets-in> <packets-out> from <MAC>`, with bytes-in = subscriber upload and bytes-out = subscriber download (the second value was about 40 times the first in the forum sample) — the reverse order of `/ppp active` `bytes` (L5).
- 7.25 docs: each `/interface pppoe-server` entry has read-only `interface` and `vid`; PPPoE server over VLAN ranges since 7.17. v6: one PPPoE server per VLAN with a unique service-name (L7).
- Policies (7.25): api, read, write ("does not include read"), test (ping, traceroute, fetch), sensitive ("see and change sensitive information"), rest-api; `add` without a policy denies it. The default `read` group includes sensitive, api and rest-api. The PPP secret password is a sensitive parameter; since 7.21 CLI `print` hides sensitive values unless `show-sensitive`.
- Logging: topic `account` = logins and logouts; a rule matches only entries that carry all its topics. Real logout line: `pppoe,ppp,info,account USER logged out, 322041 286644464 11502515047 1597986 9492153 from <MAC>` — field order undocumented (L5). v7 remote syslog: UDP/TCP/TLS; formats default (no time/host), syslog (RFC 3164) or cef.
- Regressions: 7.20 disconnected clients with several PPPoE servers (fixed 7.21); one disputed 7.21.x report of secret passwords not saved (fixed for that user in 7.22.2); 7.17 improved stability with many simple queues; remote log lines carry the hostname only since 7.17.

## C. Team notification facts
- Telegram: any bot can post to groups/supergroups; text 1–4,096 characters; HTML mode needs only `<`, `>`, `&` escaped; about 1 message/second per chat and 20 messages/minute per group; callback data 1–64 bytes; updates by webhook (ports 443, 80, 88, 8443) or long polling, not both; privacy mode on by default; Bot API 10.3 (24 Aug 2026) was the latest version read.
- WhatsApp Groups API: only for Official Business Accounts; at most 8 members; join by invite link; no buttons; billed per message. Unofficial clients (whatsapp-web.js, Baileys) violate WhatsApp's terms and risk a ban.
- Facebook Messenger: no current way for a Page/bot to post into group chats. Viber: bots are commercial-only since 5 Feb 2024 and message individual subscribers only.
- Slack webhook about 1 message/second; Google Chat webhooks need a paid Workspace; Microsoft Teams Office 365 Connector webhooks were switched off on 18–22 May 2026.
- Bangladesh SMS: only BTRC-listed providers (BTRC cancelled 22 A2P providers' certificates); masking (registered brand sender ID, ≤ 11 characters) for transactional/operational messages, usually 24/7 and outside DND filtering according to provider sources (S8, G4); non-masking for promotions, usually 9 AM–9 PM; Grameenphone, Robi and Teletalk block unregistered sender IDs since 8 Sep 2025; 160 GSM-7 or 70 Unicode characters per SMS; no inbound replies.
- Privacy: Personal Data Protection Act 2026 (Act No. 63 of 2026), passed 9 Apr 2026; a law firm reports its core duties as in force from 6 Nov 2025, with penalties (up to Tk 25 lakh, Tk 50 lakh for significant data fiduciaries) starting on a later government date. The official text was not read (G2, G3).

## D. OLT OIDs (from MIB copies and community sources; verify each one with snmpwalk before use)

| Vendor | Object | OID | Scaling / notes |
|---|---|---|---|
| Huawei | ONT RX (ONT side) hwGponOntOpticalDdmRxPower | 1.3.6.1.4.1.2011.6.128.1.1.2.51.1.4 | 0.01 dBm; 2147483647 = invalid/offline[40][41] |
| Huawei | ONT TX power | …2.51.1.3 | 0.01 dBm (inferred)[42] |
| Huawei | OLT RX from ONT | …2.51.1.6 | Offset not verified (claimed (raw−10000)/100) — VERIFY[43] |
| Huawei | ONT serial hwGponDeviceOntSn | 1.3.6.1.4.1.2011.6.128.1.1.2.43.1.3 | 8-byte hex[42][43] |
| Huawei | Run status | …2.46.1.15 | 1 = online, 2 = offline (community)[44] |
| Huawei | Ranging (distance) | …2.46.1.20 | metres (not verified)[45] |
| Huawei | Last down cause | …2.46.1.24 | 1 LOS … 10 re-register; codes above 10 not verified[45] |
| Huawei | Last up / down time | …2.46.1.22 / …2.46.1.23 | not verified[46] |
| BDCOM | ONU MAC (onuID) | 1.3.6.1.4.1.3320.101.10.1.1.3 | index = ONU ifIndex[47] |
| BDCOM | ONU RX power | 1.3.6.1.4.1.3320.101.10.5.1.5 | 0.1 dBm; -65535 = unreachable[48][49] |
| BDCOM | ONU TX power | …10.5.1.6 | 0.1 dBm[48] |
| BDCOM | ONU status | …10.1.1.26 | 0 auth, 1 registered, 2 deregistered, 3 auto_config, 4 lost, 5 standby[50] |
| BDCOM | ONU distance | …10.1.1.27 | probably metres[47] |
| BDCOM | ifDescr | 1.3.6.1.2.1.2.2.1.2 | "EPON0/4:43" format; join on ifIndex[49] |
| VSOL V1600D | ONU RX power | 1.3.6.1.4.1.37950.1.1.5.12.2.1.8.1.7.<pon>.<onu> | string "0.03 mW (-14.60 dBm)": parse it[10][51] |
| VSOL GPON (V1600G) | ONU tree | 1.3.6.1.4.1.37950.1.1.6… | different tree from EPON; columns not verified[10][52] |

Abbreviated OIDs ("…") continue the full OID of the same vendor shown above them. For example, Huawei "…2.46.1.15" = 1.3.6.1.4.1.2011.6.128.1.1.2.46.1.15, and BDCOM "…10.1.1.26" = 1.3.6.1.4.1.3320.101.10.1.1.26.

Source basis:
- Observium MIB browser and NOC Project copies of HUAWEI-XPON-MIB and NMS-EPON-ONU.
- LibreNMS PR #14853 (VSOL) and PR #19846 (BDCOM dBm; merge status not verified).[53]
- Community threads from LibreNMS, ixnfo and local.com.ua.

## E. Hosting facts (shared VM 172.16.2.14)
- `docker compose up` applies `deploy.resources.limits` (memory, cpus, pids) without swarm; `reservations.memory` is only a soft limit; `reservations.cpus` is ignored; different values in `mem_limit` and `limits.memory` are rejected. Without a swap limit a container may also use swap equal to its memory limit (`memswap_limit` caps it). Check with `docker stats --no-stream`.
- Project name order: `-p`, then `COMPOSE_PROJECT_NAME`, then top-level `name:`, then the directory name. A wrong project name makes other containers "orphans", and `--remove-orphans` deletes them. LibreNMS's compose uses ports 8000, 514 and 162.
- `docker system prune` removes every stopped container and unused network on the host; `docker volume prune -a` removes all unused named volumes; `docker compose down -v` removes the project's named volumes but never `external` ones. Docker-published ports bypass ufw/firewalld (rules go in DOCKER-USER). The json-file log driver has no size limit by default.
- `"live-restore": true` (applied with `systemctl reload docker`) keeps containers running through daemon restarts and patch upgrades, not host reboots or major upgrades.
- Ubuntu 22.04 standard support ends May 2027 (ESM to May 2032); LTS upgrades go one step (22.04 → 24.04); the upgrade disables third-party repos such as Docker's; Docker Engine supports Ubuntu 26.10, 26.04, 24.04 and 22.04; 24.04's needrestart may restart services (check that docker.service is excluded, S12).
- Ollama defaults: keep-alive 5 min, up to 3 models loaded on CPU, 1 parallel request on non-Apple backends, 4,096-token context; `OLLAMA_KV_CACHE_TYPE=q8_0` roughly halves K/V cache memory (needs flash attention); current Ollama reads the cgroup v2 `memory.max`; `llama3.1:8b-instruct-q4_K_M` is a 4.9 GB download.
- Open WebUI: `ENABLE_SIGNUP` defaults to true; current source turns sign-up off after the first admin, but the setting lives in its database — check the Admin Panel.
- PostgreSQL: the 25%-of-RAM `shared_buffers` advice is for dedicated servers; `work_mem` is used per sort/hash operation; the container's default `/dev/shm` is 64 MB (set `shm_size`). The `timescale/timescaledb` image tunes itself on the first start from the cgroup memory limit (`TS_TUNE_MEMORY`, `TS_TUNE_NUM_CPUS`); whether `timescaledb-ha:pg18` does the same is unverified (L17).

## F. Umbrella log server and BTRC facts
- "Umbrella" could not be identified from any public source (it is not Cisco Umbrella). Comparable Bangladeshi log servers (InfinityLog, AjerX, Maestro, ABC Syslog) offer web search and CSV/ZIP exports; none documents a query API or read-only database access. Some poll PPPoE sessions over the router API (AjerX uses API-SSL).
- Per-connection logs are large: one vendor sizes about 1 TB per 1,000 users per year.
- With CGNAT, RFC 6302 asks for source port and exact timestamps, so NTP on routers, Umbrella and the platform is mandatory.
- Retention, public record: 2017 BTRC directive — IP logs at least 1 year; 2020 ISP Licensing Guideline clause 25.4 — daily logs at least 3 months, 6 months for specific records on LEA/Commission request; Aug 2023 BTRC draft — 6 months live + 6 months storage (adoption unknown); 2025 licensing policy and ordinance — nothing on retention, interception only with judicial or quasi-judicial authorisation. The FTSP draft clause 19.4.1 (1 year) comes from the earlier research and could not be reconfirmed — VERIFY-LEGAL. Design choice: 400 days.

## G. Facts from the earlier research
- Laravel 13: released 17 Mar 2026, supports PHP 8.3–8.5, security fixes to 17 Mar 2028 (Laravel release notes).[22] Laravel 14 will require PHP 8.4 (Laravel News).[12]
- Laravel AI SDK: text providers include OpenAI, Anthropic and Gemini;[37] supports tools, structured output and embeddings (Laravel 13 AI SDK docs).[36][54]
- Inertia v3: released 26 Mar 2026 (Inertia docs).[4] Minimum Node v24 (Laravel News).[3]
- TimescaleDB on PG18 via `timescale/timescaledb-ha:pg18` (TigerData docs).[14]
- Redis 8 licensing: the official redis.io licenses page lists "Redis Open Source | >= 8.0.0 | RSALv2 or SSPLv1 or AGPLv3" (AGPLv3 was added on 1 May 2025); Valkey is BSD-3.
- RouterOS: 7.25.2 stable (20 Nov 2026) and 7.24.7 long-term (19 Nov 2026), per a third-party release tracker (alagas.net) — confirm on mikrotik.com before upgrading.[9] The 6.49.19 changelog is dated 2026-Jan-13;[59] the MikroTik changelog index lists v6 up to 6.49.23 (VERIFY).[60]
- MikroTik API docs: ports 8728/8729; login changed in 6.43;[26][29] API-SSL without a certificate uses anonymous DH;[26] REST is available from 7.1beta4 over www-ssl (v7 only).[27]
- LibreNMS docs: docs.librenms.org/API says "All API endpoints accept the standard Authorization: Bearer header… For backwards compatibility, API v0 (/api/v0) also supports: X-Auth-Token"; the API alert transport supports GET/POST/PUT with templated options, headers and body.[19][32][20]

## Caveats
- Version numbers dated after mid-2026 come mostly from vendor forums, release pages and secondary write-ups. Re-check them before scaffolding.
- RouterOS v6 documentation is no longer readable (the old wiki redirects to the v7 manual), so every v6 claim rests on forum posts and must be proven on CHR v6.
- The OLT OIDs come from MIB mirrors and community code, not vendor-signed MIB files. Huawei OLT-RX scaling and BDCOM distance units in particular must be confirmed by snmpwalk.
- Unverified legal points: current BTRC retention for our licence, the PDPA 2026 official text, and the SMS category for staff alerts (G1–G4 in the research report).

## Sources of the earlier research (for the [n] marks in sections D and G)
Entries not cited in this file (for example the RADIUS-era sources 1, 5, 6, 30, 31 and 39) are kept only so the earlier research stays traceable; RADIUS is not used.
1. help.mikrotik.com — RADIUS: https://help.mikrotik.com/docs/spaces/ROS/pages/328097/RADIUS
2. LibreNMS API docs: https://docs.librenms.org/API/
3. Laravel News — Inertia v3 beta: https://laravel-news.com/the-inertia-v3-beta-is-here
4. Inertia v3 docs: https://inertiajs.com/docs/v3/getting-started
5. FreeRADIUS security: https://www.freeradius.org/security/
6. mikrotikdocs.fyi — RADIUS client: https://mikrotikdocs.fyi/authentication-authorization-accounting/radius-client/
7. BTRC document (PDF): https://objectstorage.ap-dcc-gazipur-1.oraclecloud15.com/n/axvjbnqprylg/b/V2Ministry/o/office-btrc/2024/12/ed7fe810835b43a8ac5243cfd782bfce.pdf
8. mikrotikdojo — RouterOS 7.24.6: https://mikrotikdojo.com/en/firmware/routeros-7-24-6-long-term-mlag-ipsec-security-fixes/
9. alagas.net — RouterOS releases: https://www.alagas.net/mikrotik/routeros/
10. LibreNMS PR #14853 (VSOL): https://github.com/librenms/librenms/pull/14853
11. spectivis — Laravel versions: https://spectivis.com/blog/laravel-versions
12. Laravel News — releases: https://laravel-news.com/laravel-releases
13. Wikipedia — Tailwind CSS: https://en.wikipedia.org/wiki/Tailwind_CSS
14. TigerData — install TimescaleDB: https://www.tigerdata.com/docs/get-started/choose-your-path/install-timescaledb
15. GitHub — home-ops PR #2095: https://github.com/Aviator-Coding/home-ops/pull/2095
16. layerbase — Redis vs Valkey: https://layerbase.com/blog/redis-vs-valkey
17. getvoroa — Valkey vs Redis: https://getvoroa.com/blog/valkey-vs-redis/
18. MikroTik forum — v6.49.18: https://forum.mikrotik.com/t/v6-49-18-long-term-is-released/181750
19. LibreNMS — API alert transport: https://docs.librenms.org/Alerting/Transports/Api/
20. LibreNMS source — Api.php transport: https://github.com/librenms/librenms/blob/master/LibreNMS/Alert/Transport/Api.php
21. Keep docs — LibreNMS provider: https://docs.keephq.dev/providers/documentation/libre_nms-provider
22. Laravel release notes: https://laravel.com/framework/docs/releases
23. Chainguard — TimescaleDB image: https://images.chainguard.dev/directory/image/commercial-timescaledb/overview
24. tacnode — Valkey vs Redis: https://tacnode.io/post/valkey-vs-redis
25. dev.to — Valkey vs Redis in 2026: https://dev.to/pavel-hostim/valkey-vs-redis-in-2026-what-is-different-and-what-breaks-when-you-switch-75i
26. help.mikrotik.com — API: https://help.mikrotik.com/docs/spaces/ROS/pages/47579160/API
27. help.mikrotik.com — REST API: https://help.mikrotik.com/docs/exportword?pageId=47579162
28. GitHub — socialwifi/RouterOS-api: https://github.com/socialwifi/RouterOS-api
29. MikroTik forum — API on RouterOS v7: https://forum.mikrotik.com/t/api-on-routeros-v7/143441
30. LWN — BlastRADIUS: https://lwn.net/Articles/992933/
31. bluecrow bookstack — FreeRADIUS: https://bookstack.bluecrow.net/books/linux/page/freeradius/export/html
32. LibreNMS community — API alert transport: https://community.librenms.org/t/api-alert-transport/10529
33. Yaana — CGNAT subscriber identification: https://www.yaanatech.com/insights/cgnat-subscriber-identification/
34. GitHub — nafiur/laravel-bkash: https://github.com/nafiur/laravel-bkash
35. arman.bd — bKash sandbox API: https://arman.bd/bkash-sandbox-api/
36. Laravel 13 AI SDK docs: https://laravel.com/docs/13.x/ai-sdk
37. Laravel blog — introducing the AI SDK: https://laravel.com/blog/introducing-the-laravel-ai-sdk
38. MikroTik forum — topic 208119: https://forum.mikrotik.com/viewtopic.php?t=208119
39. Netgate forum — FreeRADIUS BlastRADIUS warning: https://forum.netgate.com/topic/195376/freeradius-blastradius-warning-in-system-logs-how-to-mitigate
40. Observium — HUAWEI-XPON-MIB: https://mibs.observium.org/mib/HUAWEI-XPON-MIB/
41. Scribd — Huawei OLT: https://www.scribd.com/document/835638506/Huawei-OLT
42. NOC Project — huawei_xpon_mib.py: https://github.com/nocproject/noc/blob/master/cmibs/huawei_xpon_mib.py
43. GitHub — Huawei OLT ONT SNMP MIBs: https://github.com/Jeremias0618/Huawei-OLT-ONT-SNMP-MIBs
44. gponsolution — Huawei OLT/ONT SNMP: https://gponsolution.com/snmp-mib-huawei-olt-ont.html
45. ixnfo — Huawei OLT/ONU OIDs: https://ixnfo.com/en/oid-and-mib-for-huawei-olt-and-onu.html
46. local.com.ua — Huawei MA5683T OIDs: https://local.com.ua/forum/topic/89222-huawei-ma5683t-oid-%D0%B8-mib/page/5/
47. Observium — NMS-EPON-ONU object: https://mibs.observium.org/object/NMS-EPON-ONU/onuMcstMode
48. nag.wiki — BDCOM: https://nag.wiki/pages/viewpage.action?pageId=38764878
49. bdcom.mega.dp.ua: https://bdcom.mega.dp.ua/
50. Observium — NMS-EPON-ONU tables: https://mibs.observium.org/mib/NMS-EPON-ONU/tables
51. GitHub — olt-monitor-router: https://github.com/johirxofficial/olt-monitor-router
52. nowacrm — Syrotech OLT guide: https://nowacrm.in/blog/syrotech-olt-configuration-monitoring-guide
53. LibreNMS PR #19846 (BDCOM): https://github.com/librenms/librenms/pull/19846
54. Laravel — AI SDK: https://laravel.com/framework/docs/ai-sdk
55. Docker docs — install on Ubuntu: https://docs.docker.com/engine/install/ubuntu/
56. linuxcapable — Docker on Ubuntu: https://linuxcapable.com/how-to-install-docker-on-ubuntu-linux/
57. servermall — Docker on Ubuntu 24.04/26.04: https://cloud.servermall.com/blog/how-to-install-and-configure-docker-on-ubuntu-24-0426-04-lts/
58. RouterOS 6.49.18 changelog (mirror): https://mikrotik-software.de/download.mikrotik.com/routeros/6.49.18/CHANGELOG
59. RouterOS 6.49.19 changelog: https://download.mikrotik.com/routeros/6.49.19/CHANGELOG
60. MikroTik changelogs: https://mikrotik.com/download/changelogs

# Phase 0 answers — Focus Online

> নির্দেশনা (owner-এর জন্য):
> - Claude Code চালু করার আগে যতটা পারেন পূরণ করুন। কোনো উত্তর না জানলে "জানি না" লিখুন — Claude Code পরে জিজ্ঞেস করবে।
> - এখানে কোনো password, API key, bot token, SNMP community বা অন্য secret লিখবেন না। ওগুলো শুধু server-এর `.env` ফাইলে বা software-এর settings-এ যাবে।
> - কোনো আসল গ্রাহকের নাম, ফোন নম্বর, ঠিকানা বা NID, আর staff-দের ফোন নম্বর এখানে দেবেন না।
> - লম্বা command output এই ফাইলে না দিয়ে `docs/phase0-outputs/` folder-এ আলাদা `.txt` ফাইলে রাখুন (আগে দেখে নিন কোনো password নেই)।
>
> Note for the agent: the owner may answer in Bangla or English.

## 1. "P.D | B.D" tile on the client profile
- Meaning:

## 2. PPP profiles and speeds
- Meaning of "Local_" vs "FOCUS_" profiles (BDIX/local speed vs internet speed?):
- How BDIX/cache speed is enforced today (queue tree, simple queue, PCQ, address-list, other):
- Current profiles with their rate-limits: save `/ppp profile print detail` from one router as `docs/phase0-outputs/ppp-profiles.txt` (check that it contains no passwords).

## 3. Routers

| Name / identity | Mgmt IP | RouterOS version | Hardware | Already uses RADIUS? (yes/no) | Approx. PPPoE clients | Client ID prefix (e.g. BE, MB) | PPPoE server interfaces / VLANs and their service-names |
|---|---|---|---|---|---|---|---|
| | | | | | | | |
| | | | | | | | |

- Management subnet(s) allowed to use WinBox/SSH:
- Can 172.16.2.14 reach every router on TCP 8729? Can every router reach 172.16.2.14 on UDP 5140?
- Where is NAT/CGNAT done (on each router or on a separate router)?
- Public IP pools / static-IP customers:
- IPv6 plan (none / dual-stack later):

## 4. OLTs

| Name | Vendor / model | Firmware | EPON / GPON | Mgmt IP | SNMP v2c / v3 | CLI (Telnet / SSH) | PON ports | Approx. ONUs |
|---|---|---|---|---|---|---|---|---|
| | | | | | | | | |
| | | | | | | | | |

- What is "DBC" / "TEST DBC"?
- SNMP captures: follow the commands at the end of this file (raw files stay private; only sanitised copies are shared).

## 5. Umbrella log server
- Confirmed: the routers already send their logs to it.
- Vendor / product name (check the login page footer, the "About" page, or the HTTP headers):
- On one router, run these read-only commands and save the output as `docs/phase0-outputs/router-<name>.txt`:
  `/system logging action print detail` · `/system logging print` · `/ip traffic-flow print` · `/ip traffic-flow target print` · `/ip firewall nat print where log=yes` · `/user active print` · `/system ntp client print`
- Which tools use the router's API? `/user active print` shows only who is connected right now. Before we turn off the plain API, we need 24 hours of evidence (API logins in the router's logs) plus a written answer from the Umbrella vendor on whether their system uses the router's API.
- On the Umbrella server (if you have a shell): `sudo ss -tulpn` (which ports it listens on).
- What it stores (PPP login/logout, NAT/connection logs, NetFlow):
- Search / CSV export / API / database access options:
- How long it keeps logs:

## 6. Team alerts
- Messenger the team uses (Telegram recommended; WhatsApp only with an Official Business Account; Facebook Messenger and Viber groups are not possible):
- Groups needed (one for all, or one per zone/POP):
- Which issues should alert (tick): new/escalated ticket ☐ · corporate/VIP client offline ☐ · weak ONU power ☐ · ONU flapping ☐ · area outage ☐ · payment received but reconnect failed ☐ · router/OLT down ☐ · other:
- Details in group messages: masked (client ID, area, problem, masked mobile, link to the full record) ☐ or full (name, mobile, address too) ☐ — full details send customer data to a foreign platform, so choose "full" only after a lawyer approves it (see the privacy note in docs/PROMPT.md). Full details are always available through the link.
- On-duty schedule (who gets SMS when nobody acknowledges):
- SMS provider and registered masking sender ID (name only, no keys):

## 7. Providers
- Payment: bKash (merchant type / tokenized checkout?), Nagad, Rocket, SSLCommerz — which do you have?
- NID verification access (if any):

## 8. Existing data and structure
- Any billing software or Excel sheets besides the MikroTik comments?
- Client ID scheme per POP (prefix + number):
- POPs / zones / sub-zones:
- Resellers / franchises (how many, how they are billed):
- Employees by role (collectors, support, technicians, ...):
- Comment-parser test: keep a sample of real secret comments in `fixtures/private/comments.txt` (git-ignored, never shared). Claude Code will give you a script that measures the parser's accuracy on it locally; you share only the score.

## 9. Licence and tax
- BTRC licence type:
- Log-retention terms in your licence or the latest BTRC letter (3 months? 1 year?):
- VAT / supplementary duty on bills (confirm with your VAT consultant):
- Invoice and SMS language (Bangla / English):

## 10. Production server (172.16.2.14)
Already known:
- Hostname khanb, Ubuntu 22.04 LTS ("System restart required", 9 updates pending), VMware NIC ens160.
- RAM 23 GiB (about 2.4 GiB used when checked), swap 4 GiB, root disk 244 GB (15.6% used).
- Running: LibreNMS stack (8000, 514/udp, 162/udp, MariaDB, Redis), ollama (127.0.0.1:11434), open-webui (0.0.0.0:3000), portainer (127.0.0.1 and 172.16.2.14:9443).

Run these read-only commands on the server and save the output as `docs/phase0-outputs/server-inventory.txt` (they change nothing):

```bash
nproc; free -h; swapon --show; vmstat 5 5
docker stats --no-stream
df -h / /var/lib/docker; docker system df; lsblk -d -o NAME,ROTA,SIZE,MODEL
sudo ss -tulpn; docker ps -a --format 'table {{.Names}}\t{{.Ports}}\t{{.Status}}'
docker version; docker compose version; docker info; stat -fc %T /sys/fs/cgroup
cat /etc/docker/daemon.json; docker compose ls; docker volume ls
for c in $(docker ps -aq); do docker inspect -f '{{.Name}} {{.HostConfig.RestartPolicy.Name}} {{json .Mounts}}' $c; done
cat /etc/os-release; ls -l /run/reboot-required* 2>/dev/null
sudo ufw status verbose; sudo iptables -S DOCKER-USER
timedatectl
```

- `stat` should print `cgroup2fs` (cgroup v2).
- `ROTA=1` means HDD and `0` means SSD, but on VMware an SSD datastore can still show 1 — confirm the datastore type in ESXi:
- Public domain + HTTPS available for the client portal and payment callbacks (yes/no):
- Backup target (another machine / NAS):

## 11. Development and test environment (see docs/adr/0001-development-and-test-environment.md)
- GitHub private repository (owner/name): bijoykhan00/focus-online (platform code on branch `master`)
- Server directory for the production clone (`focus-isp`):
- Server directory for the dev clone (`focus-isp-dev`):
- `git --version` on 172.16.2.14:
- ESXi version, and free CPU / RAM / datastore space for 4 small CHR VMs (7.24.7, 7.25.2, 7.15.2, 6.49.x) and 1 temporary load-test VM:
- CHR VM management IPs (lab only):
- Can 172.16.2.14 reach each CHR VM on TCP 8729? Can each CHR VM reach 172.16.2.14 on UDP (dev syslog port, chosen in Phase 1)?
- Production router and OLT management subnets (subnets only, used for the dev egress block):
- On this PC after installing PHP 8.4 and Composer, paste the output of `php -v`, `php -m` and `composer -V`:
  - Installed 2026-12-11 under `G:\tools` (user Path only): PHP 8.4.28 NTS x64 from windows.php.net (`php-8.4.28-nts-Win32-vs17-x64.zip`, SHA-256 verified against releases.json) in `G:\tools\php`; Composer 2.11.4 from the official installer (SHA-384 verified against composer.github.io/installer.sig) in `G:\tools\composer`.
  - `php.ini` comes from `php.ini-development` with `extension_dir = "G:\tools\php\ext"`. Enabled: curl, fileinfo, intl, mbstring, openssl, pdo_pgsql, pgsql, sodium, zip. `bcmath` is built into the Windows binary.
  - Output below captured 2026-12-11 with stderr included; there were no startup warnings.

```text
$ php -v
PHP 8.4.28 (cli) (built: Nov 18 2026 00:57:45) (NTS Visual C++ 2022 x64)
Copyright (c) The PHP Group
Built by The PHP Group
Zend Engine v4.4.28, Copyright (c) Zend Technologies

$ php -m
[PHP Modules]
bcmath
calendar
Core
ctype
curl
date
dom
fileinfo
filter
hash
iconv
intl
json
libxml
mbstring
mysqlnd
openssl
pcre
PDO
pdo_pgsql
pgsql
Phar
random
readline
Reflection
session
SimpleXML
sodium
SPL
standard
tokenizer
xml
xmlreader
xmlwriter
zip
zlib

[Zend Modules]

$ composer -V
Composer version 2.11.4 2026-12-09 16:36:26
PHP version 8.4.28 (G:\tools\php\php.exe)
Run the "diagnose" command to get more detailed diagnostics output.
```

---

## SNMP capture commands (owner runs these; read-only)
Run from the repository root on a Linux machine that can reach the OLT (needs the `snmp` package), at a low-traffic hour. Run the block once per OLT: change the first two lines, then run only the lines for that OLT's vendor. The community is typed at a hidden prompt, so it is not saved in any file or in shell history. These commands use SNMP v2c; if an OLT uses v3, tell Claude Code.

Raw captures contain real ONU MACs and serials, so they go to `fixtures/private/` (git-ignored). Claude Code will write a sanitiser that you run to create safe copies in `fixtures/snmp/`.

```bash
OLT_NAME="Oxygen-Olt"     # change: OLT name without spaces
OLT_IP="192.0.2.10"       # change: OLT management IP
read -s -p "SNMP community: " C; echo
D="fixtures/private/snmp/$OLT_NAME"; mkdir -p "$D"

# All vendors
snmpget  -v2c -c "$C" -On "$OLT_IP" 1.3.6.1.2.1.1.1.0   > "$D/sysDescr.txt"
snmpwalk -v2c -c "$C" -On "$OLT_IP" 1.3.6.1.2.1.2.2.1.2 > "$D/ifDescr.txt"

# BDCOM EPON only
snmpwalk -v2c -c "$C" -On "$OLT_IP" 1.3.6.1.4.1.3320.101.10.1.1.3  > "$D/onu-mac.txt"
snmpwalk -v2c -c "$C" -On "$OLT_IP" 1.3.6.1.4.1.3320.101.10.5.1.5  > "$D/onu-rx.txt"
snmpwalk -v2c -c "$C" -On "$OLT_IP" 1.3.6.1.4.1.3320.101.10.5.1.6  > "$D/onu-tx.txt"
snmpwalk -v2c -c "$C" -On "$OLT_IP" 1.3.6.1.4.1.3320.101.10.1.1.26 > "$D/onu-status.txt"
snmpwalk -v2c -c "$C" -On "$OLT_IP" 1.3.6.1.4.1.3320.101.10.1.1.27 > "$D/onu-distance.txt"

# Huawei only
snmpwalk -v2c -c "$C" -On "$OLT_IP" 1.3.6.1.4.1.2011.6.128.1.1.2.51.1.4  > "$D/ont-rx.txt"
snmpwalk -v2c -c "$C" -On "$OLT_IP" 1.3.6.1.4.1.2011.6.128.1.1.2.51.1.3  > "$D/ont-tx.txt"
snmpwalk -v2c -c "$C" -On "$OLT_IP" 1.3.6.1.4.1.2011.6.128.1.1.2.43.1.3  > "$D/ont-serial.txt"
snmpwalk -v2c -c "$C" -On "$OLT_IP" 1.3.6.1.4.1.2011.6.128.1.1.2.46.1.15 > "$D/ont-status.txt"
snmpwalk -v2c -c "$C" -On "$OLT_IP" 1.3.6.1.4.1.2011.6.128.1.1.2.46.1.20 > "$D/ont-distance.txt"
snmpwalk -v2c -c "$C" -On "$OLT_IP" 1.3.6.1.4.1.2011.6.128.1.1.2.46.1.22 > "$D/ont-last-up.txt"
snmpwalk -v2c -c "$C" -On "$OLT_IP" 1.3.6.1.4.1.2011.6.128.1.1.2.46.1.23 > "$D/ont-last-down.txt"
snmpwalk -v2c -c "$C" -On "$OLT_IP" 1.3.6.1.4.1.2011.6.128.1.1.2.46.1.24 > "$D/ont-down-cause.txt"

# VSOL EPON (V1600D) only
snmpwalk -v2c -c "$C" -On "$OLT_IP" 1.3.6.1.4.1.37950.1.1.5.12.2.1.8.1.7 > "$D/onu-rx.txt"

unset C
```

These OIDs come from docs/technical-appendix.md (section D) and are not yet verified; the captures are how we verify them. An empty file or "No Such Object" means that OID does not exist on that OLT — keep the file anyway.

### Sanitise the captures (owner runs this; Python 3.8+, no extra packages)
From the repository root, after capturing every OLT:

```bash
python3 tools/snmp_sanitiser.py                    # every OLT in fixtures/private/snmp/
python3 tools/snmp_sanitiser.py --olt Oxygen-Olt   # or only one OLT
```

- It writes the copies to `fixtures/snmp/<OLT>/` and a `_sanitise-report.txt` in each folder.
- What it changes:
  - MACs and ONU serials get fake values. The vendor part is kept: the MAC's first 3 bytes and the serial's 4-letter vendor ID. Add `--scramble-oui` to replace the MAC vendor part too.
  - IP addresses get fake values in 198.18.0.0/15.
  - Free text (names, descriptions, phone numbers) becomes `REDACTED-<hash>`.
  - Unknown lines are removed.
- Numbers, OIDs, interface names, timestamps and the file layout stay unchanged.
- It refuses to write anything if a real MAC, serial or IP address is still in the output.
- Before committing, open the report and a few output files. The report shows only counts and shapes, such as `'A A 9'`, never values. If something still looks real, do not commit it; tell Claude Code the file name and shape.

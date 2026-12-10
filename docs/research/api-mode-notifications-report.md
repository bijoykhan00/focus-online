> Note added when packaging the kit (Dec 2026): the CLAUDE.md conflict mentioned below (open item S7) is already fixed in this kit — CLAUDE.md now names 172.16.2.14 as the production host.

# RouterOS API গ্রাহক সামলাবে, Telegram সতর্ক করবে

RADIUS ছাড়াই Focus Online-এর ২৫,০০০+ PPPoE গ্রাহক RouterOS API (API-SSL, port 8729) দিয়ে পুরোপুরি পরিচালনা করা যায়: `/ppp secret`-এ গ্রাহক যোগ, package বদল ও বন্ধ; `/ppp active`-এ চলমান session দেখা ও কাটা; প্রতিটি session-এর dynamic `<pppoe-USER>` interface ও queue থেকে traffic counter; আর logout log line থেকে session-এর চূড়ান্ত হিসাব। তবে সবচেয়ে জরুরি নিয়মটি MikroTik কোথাও লিখে দেয়নি: secret বদলালে চলমান session বদলায় না, তাই package বদল বা suspend কার্যকর করতে secret বদলের পর session-টি `remove` করতে হয়। v7 (7.24/7.25-এর নথি অনুযায়ী) প্রতিটি session-এর `interface` ও `vid` দেখায় এবং `last-disconnect-reason` রাখে; v6-এ এগুলোর প্রমাণ নেই, আর পুরনো v6 wiki এখন manual.mikrotik.com-এ redirect হয়, তাই v6-এর প্রতিটি দাবি CHR ল্যাবে প্রমাণ করতে হবে। সতর্কবার্তার জন্য চারটি বড় mobile messenger-এর মধ্যে শুধু Telegram-ই কোনো বিশেষ যোগ্যতা ছাড়া, বিনামূল্যে এবং "Acknowledge" button-সহ group-এ bot-এর পোস্ট দাপ্তরিকভাবে অনুমোদন করে; কিন্তু প্রতি group-এ মিনিটে ২০টি বার্তার সীমা থাকায় বড় outage-এ প্রতিটি গ্রাহকের আলাদা বার্তা নয়, এলাকাভিত্তিক একটি সারাংশ যাবে, আর SMS যাবে BTRC-তালিকাভুক্ত aggregator দিয়ে নিবন্ধিত masking sender ID-তে, যাতে রাতেও পৌঁছায়। "সব তথ্য group-এ" পাঠানোই সবচেয়ে বড় ঝুঁকি: Personal Data Protection Act 2026-এর মূল দায়িত্বগুলো ৬ নভেম্বর ২০২৫ থেকে কার্যকর ধরা হচ্ছে, তাই chat-এ যাবে client ID, এলাকা, সমস্যা ও masked ফোন, আর নাম-ঠিকানা-ফোন-IP-MAC থাকবে login-সুরক্ষিত back-office link-এর পেছনে। "Umbrella" log server-কে কোনো প্রকাশ্য উৎসে শনাক্ত করা যায়নি এবং এর API আছে কি না অজানা, তাই platform router থেকে PPP event-এর নিজস্ব syslog কপি নেবে এবং session টেবিল অন্তত এক বছর রাখবে, কারণ BTRC-র প্রকাশ্য নিয়ম ৩ মাস থেকে ১ বছরের মধ্যে অসামঞ্জস্যপূর্ণ আর সবচেয়ে নতুন খসড়া এক বছর চায়। শেষে, 172.16.2.14 VM-এ নতুন stack নিরাপদে চলবে যদি প্রতিটি container-এ hard memory limit থাকে, Ollama একটি model-এ বাঁধা থাকে, আর কেউ host-জুড়ে `prune` বা `down -v` না চালায়।

> **যাচাই-চিহ্ন:** **`[VERIFY-LAB]`** = CHR ল্যাবে 6.49.x এবং 7.24.x/7.25.x দুই সংস্করণেই পরীক্ষা করে প্রমাণ করতে হবে। **`[VERIFY-SITE]`** = production router, 172.16.2.14 server, Umbrella vendor বা SMS provider-এর কাছে মিলিয়ে দেখতে হবে। **`[VERIFY-LEGAL]`** = BTRC-র মূল নথি, নিজের licence-এর শর্ত বা আইনজীবীর কাছে নিশ্চিত করতে হবে। চিহ্ন ছাড়া প্রস্তাবগুলো (যেমন command-এর ক্রম বা memory বাজেট) গবেষকের বিশ্লেষণ, MikroTik বা অন্য vendor-এর লিখিত প্রতিশ্রুতি নয়। সব শেষে একটি টেবিলে সবগুলো খোলা প্রশ্ন একসঙ্গে রাখা আছে।

## Secret বদলান, তারপর session কাটুন: RADIUS-বিহীন নিয়ন্ত্রণের মূল সূত্র

RADIUS থাকলে router নিজেই প্রতিটি session-এর শুরু-শেষ, byte ও NAS-Port-Id পাঠাত। RADIUS না থাকায় এই "accounting" অংশটি platform-কে তিনটি টুকরো থেকে জোড়া লাগাতে হবে: API polling, `/ppp secret`-এর `last-*` field, আর router-এর log line। MikroTik প্রথম দুটির field নাম document করেছে, কিন্তু log line-এর গঠন কোথাও লেখেনি। এই অংশটি তাই সাজানো হয়েছে সংযোগ ও নিরাপত্তা, provisioning, session ও counter, ইতিহাস এবং VLAN mapping ক্রমে। একটি উৎস-সতর্কতা আগেই জানা দরকার: পুরনো v6 wiki (`wiki.mikrotik.com/PPP_AAA`) এখন HTTP 302 দিয়ে manual.mikrotik.com-এ পাঠায়, যার version selector-এ 7.24, 7.25 ও 7.26 দেখা যায় ([MikroTik 7.25: PPP AAA](https://manual.mikrotik.com/docs/7.25/authentication-authorization-accounting/ppp-aaa))। ফলে v6-এর কোনো প্রাথমিক নথি আর পড়া যায়নি, এবং নিচের প্রতিটি v6 দাবি forum বা changelog-নির্ভর।

### API-SSL, আলাদা user group আর একটি স্থায়ী connection

RouterOS API সাধারণ TCP **8728** এবং API-SSL **8729**-এ চলে; certificate ছাড়া API-SSL কেবল anonymous Diffie-Hellman cipher নেয়, certificate দিলে সাধারণ TLS হয় ([MikroTik 7.25: API](https://manual.mikrotik.com/docs/7.25/developer-guides/api/))। **6.43 থেকে login একটিমাত্র `/login =name= =password=` sentence, যাতে password plain text-এ যায়।** পুরনো MD5 challenge পদ্ধতি community-র রিপোর্ট অনুযায়ী 6.45-এ সরানো হয়েছে, আর MikroTik-কর্মী mrz-এর পরামর্শ ছিল "consider unsecure api as telnet, and api over ssl as ssh"; একই thread-এ PHP library EvilFreelancer/routeros-api-php 6.43-এর আগে-পরে দুই পদ্ধতিই স্বয়ংক্রিয়ভাবে সামলায় বলে উল্লেখ আছে ([MikroTik forum: 6.43 login change](https://forum.mikrotik.com/t/6-43-change-in-login-process-and-api-libraries/121103))। তাই 8728 বন্ধ থাকবে, platform শুধু বাস্তব certificate-সহ 8729 ব্যবহার করবে (platform-এর নিজস্ব CA, client-এ pin করা), আর বাছাই করা library 7.24/7.25-এ API-SSL দিয়ে নতুন login-এ চলে কি না দেখতে হবে `[VERIFY-LAB]`।

7.25-এ `/ip service`-এ আছে `available-from` (পুরনো নাম `address` এখন deprecated), `tls-version=only-1.2` এবং **`max-sessions` (default 20, সীমা 1..1000)**; read-only `local`/`remote` চলমান connection দেখায় ([MikroTik 7.25: /ip/service](https://manual.mikrotik.com/docs/7.25/cli-reference/ip/service/))। আগের technical appendix-এ খোলা থাকা প্রশ্নটির উত্তর তাই মিলেছে: `api-ssl address=<PLATFORM_IP>/32` লাইনটি 7.25-এ deprecated নামে চলবে বলে ধরা যায়, নতুন নাম `available-from` `[VERIFY-LAB]`; 6.49.x-এ `max-sessions` বা `tls-version` আছে কি না কোনো উৎসে মেলেনি `[VERIFY-LAB]`। Platform প্রতিটি router-এ একটি (বা ছোট pool) দীর্ঘস্থায়ী authenticated connection রাখবে এবং `.tag` দিয়ে একই connection-এ একাধিক কমান্ড একসঙ্গে চালাবে; প্রতি কাজের জন্য নতুন connection খুললে 20-এর সীমা ফুরিয়ে যেতে পারে। API connection-এর idle timeout কোথাও document করা নেই `[VERIFY-LAB]`। v7-এ REST API-ও আছে, 7.1beta4 থেকে www-ssl-এর ওপর ([MikroTik: REST API](https://help.mikrotik.com/docs/exportword?pageId=47579162)), কিন্তু v6-এ নেই; দুই সংস্করণের জন্য একটিই driver রাখতে binary API-ই যুক্তিসঙ্গত।

User group-এর ক্ষেত্রে 7.25-এর policy তালিকায় আছে `api`, `read`, `write` (যার বর্ণনা "does not include `read`"), `test` (ping, traceroute, fetch ইত্যাদি), **`sensitive` ("See and change sensitive information.")** ও `rest-api`; আর `add` যে policy উল্লেখ করে না সেগুলো বাতিল করে ([MikroTik 7.25: /user/group](https://manual.mikrotik.com/docs/7.25/cli-reference/user/group))। Default `read` group-এও `sensitive`, `api` ও `rest-api` থাকে, তাই তৈরি group নয়, আলাদা group লাগবে; user-কে উৎস-ঠিকানা দিয়েও বাঁধা যায়, এবং `/user active print` দেখায় এই মুহূর্তে কে কোন পথে (VIA) যুক্ত ([MikroTik 7.25: User](https://manual.mikrotik.com/docs/7.25/authentication-authorization-accounting/user))। PPP secret-এর password router-এ plain text-এ থাকে, কারণ CHAP-এর মতো পদ্ধতিতে আসল password লাগে ([MikroTik forum: PPP secret password](https://forum.mikrotik.com/t/ppp-secert-password/127376)); `/ppp/secret`-এর `password` MikroTik-এর sensitive তালিকায় আছে ([MikroTik 7.25: sensitive parameters](https://manual.mikrotik.com/docs/7.25/getting-started/configuration-management/list-of-menus-with-sensitive-parameters)), এবং 7.21 থেকে CLI `print` sensitive মান default-এ লুকায়, `show-sensitive` দিলে দেখায় ([RouterOS 7.21beta7 changelog](https://download.mikrotik.com/routeros/7.21beta7/CHANGELOG))। API দিয়ে password পড়তে `sensitive` policy বা `show-sensitive` লাগে কি না কোনো নথিতে নেই `[VERIFY-LAB]`। এখান থেকে একটি least-privilege নীতি দাঁড়ায়: MikroTik comment থেকে migration-এর সময় পুরনো password আমদানির জন্য সাময়িকভাবে `sensitive` দিন, তারপর তুলে নিন, কারণ এরপর platform-এর database-ই password-এর একমাত্র উৎস; শুধু `write` দিয়ে password লেখা যায় কি না সেটিও `[VERIFY-LAB]`।

```text
# v7 (7.24/7.25)
/user group add name=focus-api policy=api,read,write,test,sensitive
/user add name=focus-api group=focus-api address=172.16.2.14/32 password=<STRONG_SECRET>
/ip service set api disabled=yes
/ip service set api-ssl available-from=172.16.2.14/32 certificate=<CERT_NAME> tls-version=only-1.2

# v6 (6.49.x): policy-র নাম ও "!" দিয়ে বাতিলের নিয়ম [VERIFY-LAB]
/user group add name=focus-api policy=api,read,write,test,sensitive,!local,!telnet,!ssh,!ftp,!reboot,!policy,!winbox,!password,!web,!sniff,!romon
/ip service set api-ssl address=172.16.2.14/32 certificate=<CERT_NAME>
```

দুটি সতর্কতা এখানে প্রযোজ্য। Docker-এর NAT-এর পর router platform-এর container-কে সাধারণত host-এর IP (172.16.2.14) হিসেবে দেখবে, তবে সেটি নিশ্চিত করে তবেই `address`/`available-from` বাঁধুন `[VERIFY-SITE]`। আর plain API বন্ধ বা উৎস সীমিত করার আগে `/user active print` দিয়ে দেখুন অন্য কোনো tool (Umbrella-সহ) এখন API ব্যবহার করছে কি না, নইলে সেটি নিঃশব্দে ভেঙে যাবে `[VERIFY-SITE]`।

### Package বদল ও suspend: চার ধাপ, মাঝে কয়েক সেকেন্ডের বিচ্ছিন্নতা

7.24-এর CLI reference অনুযায়ী `/ppp secret`-এর লেখার যোগ্য field হলো `name`, `password`, `service`, `profile`, `caller-id`, `local-address`, `remote-address`, `routes`, `ipv6-routes`, `remote-ipv6-prefix`, `limit-bytes-in` ও `limit-bytes-out`, সঙ্গে disabled flag ([MikroTik 7.24: /ppp/secret](https://manual.mikrotik.com/docs/7.24/cli-reference/ppp/secret))। PPP AAA পাতা যোগ করে যে **PPPoE-তে `caller-id` হলো বড় হাতের অক্ষরে গ্রাহকের MAC**, যা দিয়ে একটি account-কে একটি router/ONU-তে বাঁধা যায়; `remote-address` দিয়ে static IP দেওয়া যায়; secret-এর setting profile-কে ছাপিয়ে যায়; local secret database আগে দেখা হয় এবং `use-radius`-এর default `no` ([MikroTik 7.25: PPP AAA](https://manual.mikrotik.com/docs/7.25/authentication-authorization-accounting/ppp-aaa))।

API-তে `set` ও `remove` কোনো query নেয় না; আগে `print`-এ `=.proplist=.id` ও `?name=` query দিয়ে `.id` বের করতে হয়, তারপর সেই `.id` ধরে `set` ([MikroTik 7.25: API](https://manual.mikrotik.com/docs/7.25/developer-guides/api/))। MikroTik-এর কোনো নথি বা কর্মী বলেননি যে secret-এর profile, password বা `disabled` বদলালে চলমান session বদলায়। Community-র প্রচলিত পদ্ধতি হলো secret বদলে `/ppp active remove` করা, যাতে গ্রাহক আবার dial করে নতুন নিয়মে ঢোকে; এক উত্তরে স্পষ্ট লেখা "client must be disconnected" ([MikroTik forum: change PPPoE client profile](https://forum.mikrotik.com/t/change-pppoe-cleint-profile/138166))। তাই কাজের মডেল: **secret-এর পরিবর্তন পরের login-এ কার্যকর হয়, আর `/ppp active remove` সেটিকে এখনই কার্যকর করে** `[VERIFY-LAB]`।

```text
/ppp/secret/print  =.proplist=.id  ?name=AB1001
/ppp/secret/set    =.id=*1A2B  =profile=FOCUS_20M      (অথবা =disabled=yes, অথবা =password=...)
/ppp/active/print  =.proplist=.id  ?name=AB1001
/ppp/active/remove =.id=*8F3C                          (ফেরত আসা প্রতিটি entry-র জন্য)
```

এর তিনটি পরিণতি নকশায় ধরতে হবে। প্রথমত, শুধু `disabled=yes` দিলে বকেয়া গ্রাহকের চলমান session সম্ভবত সংযোগ না কাটা পর্যন্ত চালু থাকবে, তাই suspend মানে disable **এবং** active remove `[VERIFY-LAB]`। দ্বিতীয়ত, profile-এর `rate-limit` থেকে প্রতিটি connect-এ একটি dynamic queue তৈরি হয় এবং disconnect-এ মুছে যায় ([MikroTik forum: dynamic queue](https://forum.mikrotik.com/t/simple-queue-for-pppoe-client-with-dynamic-remote-address/136927)), তাই কোনো profile-এর speed বদলালে সেই profile-এর চলমান সব গ্রাহকের queue পুরনো speed-এ থাকবে বলে ধরে নিন; পুরো profile বদলের পর ধীরে ধীরে (rate-limited) session কাটার একটি job লাগবে `[VERIFY-LAB]`। তৃতীয়ত, PROMPT-এর "৬০ সেকেন্ডে router-এ পরিবর্তন" লক্ষ্য queued job-এ এই চার ধাপে সহজেই পূরণ হয়, কিন্তু প্রতিটি তাৎক্ষণিক package বদলে গ্রাহক কয়েক সেকেন্ডের reconnect দেখবেন; মেয়াদ-শেষের মতো নির্ধারিত বদল রাতের কম-ব্যস্ত সময়ে চালালে এই বিরক্তি কমে।

Profile-এর `rate-limit` লেখার নিয়ম `rx-rate[/tx-rate]`, সঙ্গে ঐচ্ছিক burst, threshold, time, priority ও min-rate। মানগুলো router-এর দৃষ্টিতে, তাই **rx = গ্রাহকের upload, tx = গ্রাহকের download**, আর tx না দিলে rx দুদিকেই খাটে ([MikroTik 7.25: PPP AAA](https://manual.mikrotik.com/docs/7.25/authentication-authorization-accounting/ppp-aaa))। একই username-এ দুটি session হলে দ্বিতীয়টির interface ও queue হয় `<pppoe-USER-1>`, তারপর `-2` ইত্যাদি ([MikroTik forum: multiple PPPoE same name](https://forum.mikrotik.com/t/multiple-pppoe-with-same-name-and-simple-queues-problem/149851)); profile-এ `only-one=yes` এবং PPPoE server-এ `one-session-per-host` (একই MAC আবার dial করলে পুরনো session বন্ধ) এই জট কমায় ([MikroTik 7.25: pppoe-server server](https://manual.mikrotik.com/docs/7.25/cli-reference/interface/pppoe-server/server))।

হাজার হাজার secret সামলাতে আরও কিছু ফাঁদ আছে। প্রতিটি উত্তর `!done`-এ শেষ হয়, আর ব্যর্থতায় `!trap` আসে `=message=` ও `=category=` (0–7) নিয়ে, তাই batch-এ একটি `!trap` মানে শুধু ওই item-এর ব্যর্থতা; API-তে regex (`~`) চলে না, `print`-এ `where` চলে না ([MikroTik 7.25: API](https://manual.mikrotik.com/docs/7.25/developer-guides/api/))। Secret মুছে আবার যোগ করলে `.id` বদলায়, তাই `.id` অল্প সময়ের জন্যই cache করা উচিত। Duplicate নামের `!trap`-এর হুবহু লেখা এবং `comment`-এ newline বা বাংলা অক্ষর রাখলে CLI/WinBox export-এ কী হয়, দুটোই অজানা; তাই database-এ নাম unique রাখুন এবং comment এক লাইনের printable ASCII-তে সীমিত রাখুন `[VERIFY-LAB]`। সংস্করণ-নির্দিষ্ট regression-ও আছে: 7.20-এ একাধিক PPPoE server চালু থাকলে client বিচ্ছিন্ন হওয়ার bug 7.21-এ সারানো হয় ([RouterOS 7.21beta7 changelog](https://download.mikrotik.com/routeros/7.21beta7/CHANGELOG)), আর 7.21.x-এ secret-এর password save না হয়ে user "disabled" দেখানোর একটি বিতর্কিত রিপোর্ট poster-এর ক্ষেত্রে 7.22.2-এ ঠিক হয় ([MikroTik forum: 7.21.x password not saved](https://forum.mikrotik.com/t/mikrotik-routeros-7-21-x-ppp-secret-password-not-saved-users-appear-disabled/270234))। তাই reconciler প্রতিটি `set`-এর পর `print ?name=` দিয়ে ফল পড়ে মিলিয়ে দেখবে। আগের গবেষণা অনুযায়ী ল্যাবের লক্ষ্য 7.24.7 long-term (১৯ নভেম্বর ২০২৬) ও 7.25.2 stable (২০ নভেম্বর ২০২৬) ([alagas.net: RouterOS releases](https://www.alagas.net/mikrotik/routeros/)); v6-এর সর্বশেষ build নিয়ে অনিশ্চয়তা আছে, কারণ 6.49.19-এর changelog ১৩ জানুয়ারি ২০২৬-এর ([6.49.19 CHANGELOG](https://download.mikrotik.com/routeros/6.49.19/CHANGELOG)) অথচ MikroTik-এর changelog তালিকা 6.49.23 পর্যন্ত দেখায় ([MikroTik changelogs](https://mikrotik.com/download/changelogs)) `[VERIFY-SITE]`।

### চলমান session আর traffic counter: প্রতি session-এ শূন্য থেকে শুরু

7.25-এ `/ppp active` দেয় `name`, `service`, `caller-id` (PPPoE-তে গ্রাহকের MAC), `address`, `uptime`, `session-id`, `encoding`, `bytes`, `packets` এবং `limit-bytes-in/out`; লক্ষ করুন, `bytes`-এ **router-এর transmit আগে, receive পরে** ([MikroTik 7.25: PPP AAA](https://manual.mikrotik.com/docs/7.25/authentication-authorization-accounting/ppp-aaa))। `.proplist` না দিলে API "slow" property-সহ সবকিছু ফেরত দেয়; `listen` কমান্ড পরিবর্তন হলে `!re` এবং মুছে গেলে `=.dead=yes` পাঠায় যতক্ষণ না `/cancel` হয়, তবে MikroTik নিজেই লিখেছে এটি সব জায়গায় চলে না ([MikroTik 7.25: API](https://manual.mikrotik.com/docs/7.25/developer-guides/api/))। হাজারো session print করার সময় বা CPU খরচের কোনো MikroTik benchmark পাওয়া যায়নি, তাই সবচেয়ে বড় router-এর মতো ~৪,০০০ synthetic secret ও session দিয়ে CHR-এ মাপতে হবে `[VERIFY-LAB]`। PROMPT-এর "session ডেটা ২ মিনিটের বেশি পুরনো নয়" লক্ষ্যের জন্য প্রতি ৬০–৯০ সেকেন্ডে `/ppp/active/print =.proplist=.id,name,address,caller-id,uptime,session-id` যথেষ্ট; `/ppp/active`-এ `listen` চললে login/logout প্রায় সঙ্গে সঙ্গে পাওয়া যাবে, কিন্তু 6.49.x ও 7.24/7.25-এ এটি সমর্থিত কি না `[VERIFY-LAB]`।

Secret-এ কোনো byte counter নেই। প্রতিটি session-এর dynamic interface (`<pppoe-USER>`) `/interface print stats`-এ RX-BYTE ও TX-BYTE দেখায়, কিন্তু MikroTik-এর পাতা দিক বা reset-এর নিয়ম বলে না ([MikroTik 7.25: interface stats](https://manual.mikrotik.com/docs/7.25/diagnostics-monitoring-and-troubleshooting/interface-stats-and-monitor-traffic))। Dynamic simple queue শুধু তখনই থাকে যখন profile-এ `rate-limit` আছে; `enable-ipv6-accounting` dynamic queue-এর হিসাবের ওপর নির্ভর করে এবং rate-limit বাধ্যতামূলক করে, সেখান থেকেই এটি বোঝা যায় ([MikroTik 7.25: PPP AAA](https://manual.mikrotik.com/docs/7.25/authentication-authorization-accounting/ppp-aaa))। Interface ও queue দুটোই connect-এ তৈরি হয় ও disconnect-এ মুছে যায়, তাই counter কার্যত প্রতি session-এ শূন্য থেকে শুরু হয়। Billing-কে তাই নির্দিষ্ট সময় অন্তর poll করে delta যোগ করতে হবে, `session-id` বদল বা `uptime` কমে যাওয়া দেখে নতুন session চিনতে হবে, আর চূড়ান্ত মোট নিতে হবে logout log line থেকে `[VERIFY-LAB]`। চারটি উৎসে দিকের নিয়ম আলাদা, যা parser-এ সবচেয়ে সহজে ভুল হয়:

| উৎস | Field | গ্রাহকের upload | গ্রাহকের download | ভিত্তি |
|---|---|---|---|---|
| Profile `rate-limit` | `rx/tx` | rx | tx | MikroTik 7.25 নথি |
| `/ppp active` | `bytes` | দ্বিতীয় মান | প্রথম মান | MikroTik 7.25 নথি |
| `<pppoe-USER>` interface | `rx-byte` / `tx-byte` | rx-byte | tx-byte | অনুমান `[VERIFY-LAB]` |
| Dynamic simple queue | `bytes` (`a/b`) | প্রথম মান | দ্বিতীয় মান | অনুমান `[VERIFY-LAB]` |

একক গ্রাহকের জন্য `/interface/print =stats= ?name=<pppoe-AB1001> =.proplist=name,rx-byte,tx-byte` এবং `/queue/simple/print =stats= ?name=<pppoe-AB1001> =.proplist=name,bytes,rate` চলবে বলে ধারণা `[VERIFY-LAB]`। Duplicate session থাকলে নাম `<pppoe-AB1001-1>` হতে পারে, তাই নাম নয়, `session-id` বা `caller-id` দিয়ে মেলাতে হবে। 7.17-এর changelog-এ "queue - improved system stability when too many simple queues are added" ([RouterOS 7.17 changelog](https://download.mikrotik.com/routeros/7.17/CHANGELOG)) মনে করিয়ে দেয় যে হাজারো dynamic queue-এর router-এ (সবচেয়ে বড়টিতে ~৩,৮০০ secret) পুরনো 7.x এড়ানোই ভালো।

### Login-logout ইতিহাস: router শুধু শেষ ঘটনাটি মনে রাখে

7.24-এর CLI reference অনুযায়ী `/ppp secret`-এ তিনটি read-only field আছে: `last-logged-out` (তারিখ), `last-caller-id` এবং `last-disconnect-reason`, যার মান `peer-request`, `hung-up`, `idle-timeout`, `session-timeout`, `reset`, `reboot`, `port-error`, `nas-error` বা `nas-request` ([MikroTik 7.24: /ppp/secret](https://manual.mikrotik.com/docs/7.24/cli-reference/ppp/secret))। v6-এ (6.45.x যুগ) শুধু `last-logged-out` প্রমাণিত; এটি WinBox ও `print detail`-এ দেখা যায় এবং `get` দিয়ে পড়া যায়, কিন্তু সাধারণ `print`-এ আসে না ([MikroTik forum: last logged out](https://forum.mikrotik.com/t/ppp-secrets-last-logged-out-time-in-terminal/135015))। বাকি দুটি v6-এ আছে বলে কোনো প্রমাণ মেলেনি, তাই code-এ এগুলো ঐচ্ছিক ধরতে হবে `[VERIFY-LAB]`। কারণের সংখ্যাগুলো RADIUS-এর Acct-Terminate-Cause ক্রমের সঙ্গে মেলে, তাই admin-এর `remove` সম্ভবত `reset` হিসেবে লেখা হবে; তারিখের format-ও v6 ও v7-এ আলাদা হতে পারে `[VERIFY-LAB]`। কিন্তু এই field-গুলো শুধু **সর্বশেষ** ঘটনা রাখে। "সমস্যার আগে শেষ uptime কত ছিল" বা গত মাসের login-ইতিহাস দেখাতে platform-এর নিজের `sessions` টেবিল লাগবে, যা ভরবে polling ও log থেকে।

Log topic-গুলোর মধ্যে `account` মানে "Logins and logouts of users", পাশাপাশি `ppp` ও `pppoe` আছে; একটি rule তখনই মেলে যখন entry-তে তালিকার **প্রতিটি** topic থাকে, ফলে একটি rule-এ `topics=info,warning,error` কিছুই মেলায় না ([MikroTik 7.25: Log](https://manual.mikrotik.com/docs/7.25/diagnostics-monitoring-and-troubleshooting/log/))। এক forum thread-এ আসল logout line দেখা যায়: `pppoe,ppp,info,account 563253463 logged out, 322041 286644464 11502515047 1597986 9492153 from 94:02:6B:57:58:2F` ([MikroTik forum: mass disconnection](https://forum.mikrotik.com/t/mass-disconnection-of-clients-in-pppoe-server/166954))। সবচেয়ে যুক্তিসঙ্গত পাঠ হলো `<user> logged out, <session-seconds> <bytes-in> <bytes-out> <packets-in> <packets-out> from <MAC>`: 322041 সেকেন্ড প্রায় ৩.৭ দিন, আর দ্বিতীয় byte মান প্রথমটির প্রায় ৪০ গুণ, যা গ্রাহকের download-এর সঙ্গে মেলে। কিন্তু MikroTik কোথাও এই ক্রম লেখেনি `[VERIFY-LAB]`। Login line-টি `<user> logged in, <IP> from <MAC>` ধাঁচের হবে বলে ধারণা, তবে কোনো উৎসে হুবহু পাওয়া যায়নি `[VERIFY-LAB]`; `/ppp aaa`-এর `accounting` (default `yes`, বর্ণনা "Enables RADIUS accounting") বন্ধ থাকলে এই line আসে কি না-ও অজানা `[VERIFY-LAB]`। 7.17-এর "ppp - fixed typos in log message" ([RouterOS 7.17 changelog](https://download.mikrotik.com/routeros/7.17/CHANGELOG)) দেখায় যে লেখা সংস্করণভেদে বদলায়। তাই parser ঢিলেঢালা মিল খুঁজবে (`logged in`/`logged out` এবং topic), আর প্রতিটি RouterOS সংস্করণের জন্য CHR থেকে নেওয়া নমুনা-line দিয়ে contract test থাকবে।

v7-এর remote logging UDP, TCP ও TLS সমর্থন করে; format হতে পারে `default` (সময় ও host নাম **ছাড়া**), `syslog` (BSD RFC 3164; "RFC 5424 is not supported") বা `cef`; TCP/TLS server না পেলে ১,০০০টি entry জমা রাখে; আর default memory log ১,০০০ লাইন রাখে যা reboot-এ হারায় ([MikroTik 7.25: Log](https://manual.mikrotik.com/docs/7.25/diagnostics-monitoring-and-troubleshooting/log/))। Regex filter ও remote-এ hostname 7.17-এ যোগ হয় ([RouterOS 7.17 changelog](https://download.mikrotik.com/routeros/7.17/CHANGELOG)), তাই v6 সম্ভবত কেবল UDP-তে পাঠায় `[VERIFY-LAB]`। Umbrella-র বিদ্যমান action না ছুঁয়ে platform-এর জন্য আলাদা একটি remote action যোগ করা যায় বলে ধরা হয় `[VERIFY-LAB]`; port হবে 514 ছাড়া কোনো ফাঁকা UDP port, কারণ 172.16.2.14-এ LibreNMS-এর syslog-ng 514 দখল করে আছে:

```text
# v7: Umbrella-র action অক্ষত থাকবে
/system logging action add name=focusisp target=remote remote=172.16.2.14 remote-port=<FREE_UDP_PORT> remote-log-format=syslog syslog-time-format=iso8601
/system logging add topics=account action=focusisp
/system logging add topics=pppoe,!account,!debug action=focusisp

# v6 [VERIFY-LAB]
/system logging action add name=focusisp target=remote remote=172.16.2.14 remote-port=<FREE_UDP_PORT> bsd-syslog=yes
/system logging add topics=account action=focusisp
/system logging add topics=pppoe,!account,!debug action=focusisp
```

দ্বিতীয় rule-এ `!account` রাখা হয়েছে যাতে একই logout line দুবার না আসে, কারণ দুটি rule একই entry মেলালে কী হয় তা নথিতে নেই `[VERIFY-LAB]`। `account` topic-এ admin-দের WinBox/SSH login-ও আসবে, যা audit-এর জন্য বাড়তি লাভ। UDP syslog হারাতে পারে, তাই log হবে দ্রুত সংকেত আর পর্যায়ক্রমিক `/ppp active` poll হবে সত্যের উৎস; reconciler দুটি মিলিয়ে session খোলা-বন্ধ ঠিক করবে। এভাবে alert-এর "last uptime" আসবে logout line-এর প্রথম সংখ্যা বা শেষ poll-এর `uptime` থেকে, আর v7-এ কারণ আসবে `last-disconnect-reason` থেকে।

### কোন VLAN-এ কোন গ্রাহক: v7 নিজেই বলে, v6-এ নকশা করে নিতে হয়

RADIUS-এর NAS-Port-Id ছাড়াও v7 session-এর পথ জানায়। 7.25-এ `/interface pppoe-server`-এর প্রতিটি dynamic entry-তে read-only **`interface`** ("Interface the client is connected through") ও **`vid`** ("VLAN ID of the connection") আছে, সঙ্গে `user`, `service`, `remote-address` ও `uptime` ([MikroTik 7.25: /interface/pppoe-server](https://manual.mikrotik.com/docs/7.25/cli-reference/interface/pppoe-server/))। 802.1Q VLAN-এর ওপর PPPoE server 7.17-এ যোগ হয় ([RouterOS 7.17 changelog](https://download.mikrotik.com/routeros/7.17/CHANGELOG)); এর `pppoe-over-vlan-range` (যেমন `100-115,120`) tagged packet-এর উত্তর একই VLAN-এ দেয় এবং QinQ-তেও চলে ([MikroTik 7.25: pppoe-server server](https://manual.mikrotik.com/docs/7.25/cli-reference/interface/pppoe-server/server))। তাই v7-এ `/interface/pppoe-server/print =.proplist=name,user,service,remote-address,interface,vid,uptime`-কে `/ppp/active`-এর সঙ্গে `user`=`name` দিয়ে (duplicate থাকলে `caller-id` দিয়েও) join করলেই প্রতিটি session-এর VLAN ও port মেলে। তিনটি খটকা থাকে: field-গুলো 7.25-এর নথিতে আছে, কিন্তু কোন সংস্করণ থেকে (7.24.7-এ আছে কি না) তা অজানা; নথি `remote-address`-কে "Remote IP address" বললেও PPPoE-তে এটি সম্ভবত MAC; আর `vid` শুধু VLAN-range server-এ ভরে নাকি VLAN interface-এ বসানো server-এও। তিনটিই `[VERIFY-LAB]`।

v6-এ এই field-গুলোর প্রমাণ নেই, তাই নকশাটাই সমাধান: **প্রতিটি VLAN interface-এ আলাদা `/interface pppoe-server server`, প্রত্যেকের অনন্য `service-name`।** তারপর session-এর `service` থেকে server-এর `service-name`, সেখান থেকে server-এর `interface` ধরে mapping `[VERIFY-LAB]`। এই key-টিই PROMPT-এর `router_interfaces` (PPPoE server interface থেকে OLT/PON) টেবিলকে দুই সংস্করণে স্থিতিশীল রাখবে। `on-up`/`on-down` script-এও `interface` variable আছে, তবে তা নাম নয়, একটি ID ফেরত দেয় ([MikroTik 7.25: PPP AAA](https://manual.mikrotik.com/docs/7.25/authentication-authorization-accounting/ppp-aaa))। আর এই বহু-server নকশায় 7.20 এড়াতে হবে, কারণ ঠিক এই পরিস্থিতিতে client বিচ্ছিন্ন হওয়ার bug ছিল, যা 7.21-এ সারানো হয় ([RouterOS 7.21beta7 changelog](https://download.mikrotik.com/routeros/7.21beta7/CHANGELOG))।

Support-এর live diagnosis-এর জন্য `/ping =address=<IP> =count=3` (সবসময় `count` দিন, নইলে `/cancel` পর্যন্ত চলবে) এবং `/interface/monitor-traffic =interface=<pppoe-USER> =once=` ব্যবহার করা যাবে বলে ধারণা `[VERIFY-LAB]`। এর জন্য `test` policy লাগে ([MikroTik 7.25: /user/group](https://manual.mikrotik.com/docs/7.25/cli-reference/user/group)); CLI-তে `monitor-traffic` একটি "continuous stream" ([MikroTik 7.25: interface stats](https://manual.mikrotik.com/docs/7.25/diagnostics-monitoring-and-troubleshooting/interface-stats-and-monitor-traffic)), আর v6 যুগের script-এ monitor কমান্ডের সঙ্গে `once` ব্যবহারের উদাহরণ আছে ([MikroTik forum: v6.45.6](https://forum.mikrotik.com/t/v6-45-6-stable-is-released/133112.md?page=3))।

সব মিলিয়ে v6 ও v7-এর পার্থক্য এক নজরে:

| বিষয় | v6 (6.49.x) | v7 (7.24/7.25) | অবস্থা |
|---|---|---|---|
| API login | 6.43+ পদ্ধতি; MD5 পদ্ধতি 6.45-এ বাদ (community) | একই নতুন পদ্ধতি | v7 `[VERIFY-LAB]` |
| API উৎস-সীমা | `/ip service ... address=` | `available-from` (`address` deprecated) | `[VERIFY-LAB]` |
| একসঙ্গে API session | অজানা | `max-sessions`, default 20 | v6 `[VERIFY-LAB]` |
| REST API ও `rest-api` policy | নেই | আছে (7.1beta4+) | — |
| `last-logged-out` | আছে (`print detail`) | আছে | API-তে `[VERIFY-LAB]` |
| `last-caller-id`, `last-disconnect-reason` | প্রমাণ নেই | আছে (7.24 নথি) | v6 `[VERIFY-LAB]` |
| Session-এর `interface`/`vid` | প্রমাণ নেই | 7.25-এর নথিতে আছে; VLAN-range server 7.17+ | `[VERIFY-LAB]` |
| Remote syslog | সম্ভবত শুধু UDP | UDP/TCP/TLS; syslog/CEF; regex 7.17+ | v6 `[VERIFY-LAB]` |
| Sensitive মান লুকানো | অজানা | CLI `print`-এ 7.21+ default-এ লুকানো | API-তে `[VERIFY-LAB]` |

টেবিলটির বার্তা স্পষ্ট: প্রতিটি v6 router code-এ আলাদা শাখা, কম তথ্য আর অপ্রমাণিত আচরণ যোগ করে। তাই NAS-গুলোকে ধাপে ধাপে 7.24.x long-term-এ তোলা provisioning নকশারই অংশ হওয়া উচিত, আলাদা "পরে দেখা যাবে" কাজ নয়।

## Telegram-ই একমাত্র উন্মুক্ত group-alert পথ, তবে মিনিটে ২০টি বার্তা

চারটি বড় mobile messenger পাশাপাশি রাখলে ছবিটা একতরফা। Telegram-এ bot-কে group বা supergroup-এ যোগ করে `sendMessage` দিয়ে পোস্ট করা দাপ্তরিকভাবে সমর্থিত, এবং সাধারণ পাঠানোয় কোনো ফি-র উল্লেখ নেই; চার্জের কথা আছে শুধু সেকেন্ডে ~৩০টির বেশি paid broadcast-এ ([Telegram Bots FAQ](https://core.telegram.org/bots/faq))। WhatsApp-এর দাপ্তরিক Groups API আছে, কিন্তু কেবল **Official Business Account (OBA)**-ধারী business-এর জন্য: প্রতি group-এ **সর্বোচ্চ ৮ জন**, যোগদান শুধু invite link-এ, আর interactive message (button), edit বা delete সমর্থিত নয়; দাম প্রতি বার্তা হিসেবে ([Meta: Groups API](https://developers.facebook.com/documentation/business-messaging/whatsapp/groups/))। Kapso-র ব্যাখ্যায় বিল হয় প্রতিটি delivered participant-এর জন্য আলাদা, এবং তাদের শিরোনামই বলে API-টি "mostly blocked by OBA" ([Kapso](https://kapso.com/blog/whatsapp-groups-api-state-2026))। whatsapp-web.js বা Baileys-এর মতো অদাপ্তরিক client WhatsApp-এর ভাষায় "violate our Terms of Service", এবং account "temporarily or permanently banned" হতে পারে ([WhatsApp Help Center](https://faq.whatsapp.com/1217634902127718)); alert ব্যবস্থার জন্য এর মানে একদিন নিঃশব্দে সব সতর্কবার্তা বন্ধ হয়ে যাওয়া। Facebook Messenger-এ group-এ পোস্টের একমাত্র পুরনো পথ Chat Extensions এখন "previously deprecated" ([Messenger changelog archive](https://developers.facebook.com/documentation/business-messaging/messenger-platform/changelog/archive)), আর Page কেবল 24-hour window-এর ভেতরে ব্যক্তিকে বার্তা পাঠাতে পারে ([Messenger Platform FAQ](https://developers.facebook.com/docs/messenger-platform/faq))। Viber bot ৫ ফেব্রুয়ারি ২০২৪ থেকে কেবল commercial শর্তে তৈরি করা যায় ([Viber Developers](https://developers.viber.com/docs/api/rest-bot-api/)); এক partner-এর হিসাবে প্রতি bot মাসে EUR 100, আর বার্তা যায় কেবল subscriber-কে 1:1 ([SleekFlow](https://sleekflow.io/en-sg/blog/viber-api))। Desk-ভিত্তিক বিকল্পের মধ্যে Slack webhook সেকেন্ডে ১টি বার্তা দেয় ([Slack rate limits](https://docs.slack.dev/apis/web-api/rate-limits)), Google Chat webhook-এর জন্য paid Business/Enterprise Workspace লাগে ([Google Chat webhooks](https://developers.google.com/workspace/chat/quickstart/webhooks.md)), আর Microsoft Teams-এর পুরনো Office 365 Connector webhook ১৮–২২ মে ২০২৬-এ স্থায়ীভাবে বন্ধ হয়েছে ([MC1181996](https://mc.merill.net/message/MC1181996))।

| চ্যানেল | Group-এ পোস্ট | মূল সীমা | Acknowledge button | রায় |
|---|---|---|---|---|
| Telegram Bot API | হ্যাঁ, যেকোনো bot | group-এ ২০ বার্তা/মিনিট; ৪,০৯৬ অক্ষর | হ্যাঁ (callback) | প্রধান চ্যানেল |
| WhatsApp Groups API | শুধু OBA | ৮ সদস্য; invite link | না | অনুপযুক্ত |
| whatsapp-web.js / Baileys | অদাপ্তরিক | — | — | ToS লঙ্ঘন, ban-ঝুঁকি |
| Facebook Messenger | বর্তমান পথ নেই | 24-hour window | — | বাদ |
| Viber | শুধু 1:1 subscriber | উত্তর ছাড়া ঘণ্টায় ১০০ বার্তা/user | — | বাদ |
| Slack / Google Chat | হ্যাঁ, এক-মুখী webhook | ~১ বার্তা/সেকেন্ড | app ছাড়া নয় | আগে থেকে ব্যবহার থাকলে বিকল্প |

### Telegram নকশা: privacy mode চালু, HTML, topic আর এলাকাভিত্তিক সারাংশ

Bot তৈরি হবে @BotFather-এ। Privacy mode default-এ চালু (admin হিসেবে যোগ করা bot ছাড়া), এবং তখনও bot তাকে উদ্দেশ করা command, তার বার্তার reply ও সব service message পায় ([Telegram Bot Features](https://core.telegram.org/bots/features); [Telegram Bots FAQ](https://core.telegram.org/bots/faq))। এই কাজে bot-কে শুধু পোস্ট করতে আর button-চাপ গ্রহণ করতে হয়, তাই **privacy mode চালু রাখাই ভালো**: staff-এর আলাপ platform-এর server-এ ঢুকবে না, যা data minimisation-এও সাহায্য করে। Group বাঁধতে `t.me/<bot>?startgroup=<one-time-code>` deep link দিলে group-এ `/start@bot <code>` আসে এবং back-office স্বয়ংক্রিয়ভাবে `chat.id` সংরক্ষণ করতে পারে ([Telegram Bot Features](https://core.telegram.org/bots/features))। `chat_id` signed 64-bit integer-এ রাখা নিরাপদ; group supergroup-এ রূপান্তরিত হলে error-এ `migrate_to_chat_id` আসে, আর flood control-এ `retry_after` ([Telegram Bot API](https://core.telegram.org/bots/api))।

`sendMessage`-এর text ১–৪,০৯৬ অক্ষর। HTML mode-এ শুধু `<`, `>` ও `&` escape করতে হয়, অথচ MarkdownV2-তে `-`, `#`, `(`, `)`-সহ অনেক চিহ্ন escape করতে হয়, যা ঠিকানা ও MAC-এ ভরা; তাই **`parse_mode=HTML`** ([Telegram Bot API](https://core.telegram.org/bots/api))। Forum supergroup-এ `message_thread_id` দিয়ে প্রতিটি POP বা severity-র আলাদা topic রাখা যায়। Acknowledge button-এর `callback_data` ১–৬৪ byte (যেমন `ack:<alert_id>`), আর `answerCallbackQuery` না ডাকা পর্যন্ত client progress bar দেখায় ([Telegram Bot API](https://core.telegram.org/bots/api))। Button চাপলে platform যাচাই করবে `from.id` কোন staff-এর, ack লিখবে, এবং বার্তা edit করে "Acknowledged by … at …" দেখাবে; `editMessageText`-এর parameter হুবহু যাচাই হয়নি `[VERIFY-LAB]`। Update পাওয়ার দুটি পথ আছে, একসঙ্গে দুটি নয়: webhook (port 443, 80, 88 বা 8443; `secret_token` header দিয়ে যাচাই) অথবা long polling ([Telegram Bots FAQ](https://core.telegram.org/bots/faq))। 172.16.2.14 একটি private ঠিকানা, তাই Horizon/supervisor-চালিত একটি long-polling worker কোনো inbound port না খুলেই কাজ সারবে। পড়া stored copy-তে সর্বশেষ Bot API 10.3 (২৪ আগস্ট ২০২৬), পরে বদল থাকতে পারে `[VERIFY-SITE]`।

সবচেয়ে কঠিন সীমা গতি। Telegram-এর FAQ বলে একটি chat-এ সেকেন্ডে একটির বেশি নয় এবং **group-এ মিনিটে ২০টির বেশি বার্তা নয়** ([Telegram Bots FAQ](https://core.telegram.org/bots/faq))। PROMPT চায় সমস্যা ধরা পড়ার ১ মিনিটের মধ্যে alert; অথচ একটি OLT পড়ে ৩০০ গ্রাহক বিচ্ছিন্ন হলে আলাদা বার্তায় ১৫ মিনিট লাগবে, আর ততক্ষণ অন্য সব alert আটকে থাকবে। তাই নিয়ম হবে: একই POP/OLT/PON-এ একসঙ্গে অনেক গ্রাহক পড়লে dedup key ধরে **একটি "area outage" বার্তা** (আক্রান্ত সংখ্যা ও link), অবস্থা বদলালে সেই বার্তাই edit; একক গ্রাহকের সমস্যায় আলাদা বার্তা; আর queue-তে প্রতি group-এ মোটামুটি ৩ সেকেন্ডে একটি বার্তার rate limit ও 429-এ `retry_after` মানা। Router বা OLT পড়ে যাওয়ার খবর LibreNMS-ই আগে জানে, এবং তার API alert transport GET/POST/PUT-এ templated body পাঠাতে পারে ([LibreNMS: API transport](https://docs.librenms.org/Alerting/Transports/Api/)); ফলে LibreNMS-এর alert platform-এর endpoint-এ ঢুকিয়ে একই dedup-এর ভেতর দিয়ে Telegram-এ পাঠানো যায়, দুটি আলাদা alert-স্রোত তৈরি না করে। Network বিভ্রাটে Bangladesh-এ Telegram কতটা নির্ভরযোগ্য তা গবেষণা হয়নি, তাই গুরুতর alert-এ SMS fallback রাখতে হবে।

```text
[P1] PPPoE offline - AB1001
Area: Mirpur-10 / POP-MIR / OLT-02 PON 0/3
Problem: offline 12 min; last uptime 3d 04h; reason: hung-up
Phone: 017XXXXX123
Ticket T-4512: https://<backoffice>/t/4512
[ Acknowledge ]  [ Details ]
```

### SMS: BTRC-তালিকাভুক্ত aggregator, masking sender ID, ১৬০ অক্ষর

Bangladesh-এ ব্যবসায়িক SMS BTRC-তালিকাভুক্ত aggregator হয়ে যেতে হয়, এবং সাধারণ A2P চ্যানেলে **উত্তর (inbound reply) সমর্থিত নয়** ([Telerivet](https://www.telerivet.com/blog/bangladesh-sms-compliance-btrc-masking))। একই সূত্র অনুযায়ী masking (নিবন্ধিত brand sender ID) লেনদেন ও "operational messages from an existing service relationship"-এর পথ, যা সাধারণত দিনরাত পাঠানো যায় এবং NDNC filtering-এর বাইরে থাকে; non-masking (সংখ্যার sender) প্রচারের পথ, সাধারণত সকাল ৯টা থেকে রাত ৯টা এবং NDNC-ফিল্টারযুক্ত। Grameenphone, Robi ও Teletalk ৮ সেপ্টেম্বর ২০২৫ থেকে অনিবন্ধিত sender ID-র বার্তা আটকায় এবং dynamic sender ID চলে না; Banglalink ওই পাতায় নেই ([Twilio: Bangladesh SMS guidelines](https://www.twilio.com/en-us/guidelines/bd/sms))। এক vendor-এর গাইড অনুযায়ী masking-এর জন্য trade licence, letterhead-এ আবেদন, e-TIN, স্বাক্ষরকারীর NID ও নমুনা বার্তা লাগে; sender ID সর্বোচ্চ ১১ অক্ষর; আর operator-প্রতি অনুমোদনে মোটামুটি ২–৪ কার্যদিবস ([Cloud SMS BD](https://cloudsmsbd.com/blogs/complete-guide-to-BTRC-brand-masking-sender-ID-approval-in-Bangladesh))। এটি বিপণন-উৎস, তাই নিজের provider-এর কাছে নিশ্চিত করতে হবে `[VERIFY-SITE]`। এক SMS-এ ধরে **১৬০টি GSM-7 (ইংরেজি) বা ৭০টি Unicode (বাংলা) অক্ষর** ([Telerivet](https://www.telerivet.com/blog/bangladesh-sms-compliance-btrc-masking))। Provider বাছাইয়ে সতর্কতা দরকার: BTRC ২২টি A2P provider-এর enlistment সনদ বাতিল করেছে, এবং বাতিল সনদে কাজ চালানো Bangladesh Telecommunication Act 2001 অনুযায়ী অবৈধ ([MEA Tech Watch](https://meatechwatch.com/2026/03/03/btrc-cancels-certificates-of-22-a2p-sms-service-providers-over-noncompliance/)); চুক্তির আগে provider-এর বর্তমান enlistment দেখে নিন `[VERIFY-SITE]`।

স্থানীয় gateway-গুলোর API সরল। উদাহরণ হিসেবে Alpha SMS-এ `https://api.sms.net.bd/sendsms`-এ GET বা POST চলে, parameter `api_key`, `msg`, `to` (880 বা 01X দিয়ে শুরু) ও ঐচ্ছিক `sender_id`; উত্তর JSON, আর ভুলের code-এর মধ্যে আছে 413 (invalid Sender ID), 415 (বার্তা দীর্ঘ), 417 (ব্যালান্স অপর্যাপ্ত) ও 420 (content blocked); balance ও delivery report-এর আলাদা endpoint আছে ([Alpha SMS API](https://sms.bd/api))। Laravel-এ এটি একটি custom Notification channel হবে, যেখানে 417 ও 420 নিজেই একটি monitoring alert তৈরি করবে এবং balance নিয়মিত poll হবে। SMS-এ উত্তর নেই, তাই acknowledge হবে Telegram বা back-office-এ; SMS-এর কাজ "ঘুম ভাঙানো" ও fallback, যা P1 alert-এ সঙ্গে সঙ্গে যাবে আর অন্যগুলোতে যাবে নির্দিষ্ট মিনিটের মধ্যে Telegram-এ ack না এলে। বার্তা ইংরেজি GSM-7-এ এক segment-এ রাখুন, যেমন `FOCUS P1 T4512 AB1001 Mirpur-10 PPPoE down 12m. Ack in Telegram.` (৬৪ অক্ষর)। নিজের কর্মীদের পাঠানো operational SMS কোন শ্রেণিতে পড়ে, তা নিয়ে আলাদা কোনো নিয়ম পাওয়া যায়নি; masking/transactional ধরাই যুক্তিসঙ্গত, তবে provider-এর লিখিত নিশ্চয়তা নিন `[VERIFY-LEGAL]`।

### গোপনীয়তা আইন "সব তথ্য group-এ"-র বিপক্ষে দাঁড়ায়

Bangladesh-এর **Personal Data Protection Act 2026 (Act No. 63 of 2026)** সংসদে পাস হয় ৯ এপ্রিল ২০২৬, ২০২৫ সালের অধ্যাদেশের জায়গায়। এক আইন-প্রতিষ্ঠানের হালনাগাদ (২২ নভেম্বর ২০২৬) অনুযায়ী নীতিমালা, সম্মতি ও নোটিশ, ব্যক্তির অধিকার, নিরাপত্তা, retention, breach notification ও বিদেশে তথ্য পাঠানোর নিয়ম **"deemed in force from 6 November 2025"**; তবে অভিযোগ, জরিমানা ও প্রয়োগের ধারা ৩১–৩৫ সরকারের প্রজ্ঞাপনের তারিখ থেকে চালু হবে, আর জরিমানা Tk 25 লাখ পর্যন্ত (significant data fiduciary-র ক্ষেত্রে Tk 50 লাখ) ([BD Advocacy](https://bdadvocacy.com/legal-updates/personal-data-protection-act-2026-in-force/))। একটি vendor-সারাংশ অনুযায়ী আইনে personal data-র মধ্যে location ও online identifier পড়ে, processor-এর কাজ data controller-এর কাজ বলে গণ্য, record অন্তত ৫ বছর রাখতে হয়, আর প্রয়োজনের বেশি সময় তথ্য রাখা যায় না ([Securiti](https://securiti.ai/bangladesh-personal-data-protection-act-overview/))। সূত্রগুলোর মধ্যে বিরোধও আছে: অধ্যাদেশ-যুগের এক বিশ্লেষণ "confidential" ও "restricted" তথ্য দেশে রাখার এবং turnover-ভিত্তিক জরিমানার কথা বলেছিল ([SCL](https://bd-scl.com/insights/personal-data-protection-ordinance-2025-compliance.html)), যেখানে Act-এর সারাংশে সাধারণ localisation নেই। আইনের সরকারি পাঠ পড়া যায়নি, আর বাস্তবায়ন-বিধি ও adequacy তালিকা তখনও প্রকাশিত হয়নি `[VERIFY-LEGAL]`।

এর সরল অর্থ: গ্রাহকের নাম, ফোন, ঠিকানা, IP ও MAC একটি client ID-র সঙ্গে যুক্ত হলে personal data, আর সেগুলো Telegram বা অন্য বিদেশি platform-এ পোস্ট করা মানে প্রকাশ ও সীমান্ত-পারাপার। নকশার অবস্থান তাই: **"পূর্ণ বিবরণ" থাকবে back-office-এ, এক tap দূরে; chat-এ যাবে কাজ শুরুর ন্যূনতম তথ্য।** এতে acknowledge, audit ও ভূমিকাভিত্তিক অনুমতি একসঙ্গে মেলে।

| তথ্য | Telegram group | Staff SMS | Back-office (login) |
|---|---|---|---|
| Client ID, ticket, সমস্যা, severity | হ্যাঁ | হ্যাঁ | হ্যাঁ |
| শেষ uptime, logout সময় ও কারণ | হ্যাঁ | সংক্ষেপে | হ্যাঁ |
| এলাকা, POP, OLT/PON | হ্যাঁ | এলাকা | হ্যাঁ |
| নাম | প্রথম নাম বা বাদ | না | পূর্ণ |
| ফোন | masked (`017XXXXX123`) | না | পূর্ণ, click-to-call |
| পূর্ণ ঠিকানা, IP, MAC | না | না | পূর্ণ |
| NID, payment তথ্য | কখনো না | কখনো না | ভূমিকাভিত্তিক |

ব্যবস্থাপনা যদি তবু group-এ পূর্ণ বিবরণ চায়, তাহলে ন্যূনতম শর্তগুলো হলো: গ্রাহকের privacy notice ও শর্তে লেখা থাকবে যে সহায়তা-কর্মীরা বিদেশি messaging ও SMS provider ব্যবহার করেন; group-এর সদস্যপদ সীমিত থাকবে এবং কেউ চাকরি ছাড়লে সঙ্গে সঙ্গে বাদ যাবেন; ticket বন্ধ হলে বার্তা থেকে বিবরণ মুছে দেওয়া হবে; bot token ও webhook secret থাকবে শুধু `.env`-এ; আর কোন বার্তা কোন চ্যানেলে কখন গেল তার record back-office-এ থাকবে। আইনজীবীর সম্মতি ছাড়া এই পথ নেওয়া উচিত নয় `[VERIFY-LEGAL]`।

## Umbrella একটি অচেনা বাক্স; session-ইতিহাস platform-কেই রাখতে হবে

ইংরেজি ও বাংলায় খোঁজ করেও "Umbrella" নামের কোনো বাংলাদেশি ISP log server-এর vendor, website বা নথি পাওয়া যায়নি। নামটি Cisco Umbrella-র সঙ্গে মিলে যায়, যা একটি cloud DNS-security সেবা এবং যার log Amazon S3-তে যায় ([Cisco](https://www.cisco.com/c/en/us/support/docs/security/umbrella/224937-guide-to-centralized-umbrella-log.html)); Focus Online-এর MikroTik log নেওয়া on-premises server সেটি নয়, এবং vendor আন্দাজ করাও ঠিক হবে না। তুলনীয় চারটি দেশি পণ্যের কোনোটির পাতায় "Umbrella" নেই, আর কোনোটিই তৃতীয় পক্ষের জন্য query API বা read-only database document করে না। InfinityLog দেয় তারিখ/IP/MAC/user filter, background CSV export ও "append-only storage" ([InfinityLog](https://infinitylog.com.bd/)); AjerX দেয় CSV ও ZIP archive, একটি "purpose-built columnar analytics engine"-এ ([AjerX](https://ajerx.com/logserver-features.html)); ABC Syslog Server log রাখে file system-এ, "not in a database" ([Onezeroart](https://onezeroart.com/blog/how-to-send-mikrotik-logs-to-abc-syslog-server-complete-setup-guide)); আর Maestro-র পাতায় API বা export-এর কথাই নেই ([Maestro](https://maestro.com.bd/))। InfinityLog-এর "role-scoped access with activity tracking" দেখে মনে হয় Umbrella-র "Admin history" পাতাও admin-দের কাজের audit trail; সেক্ষেত্রে platform কখনো Umbrella-য় API বা DB account পেলে তার প্রতিটি lookup সেখানেও চিহ্ন রাখবে।

Umbrella আসলে কী, তা owner নিজেই দ্রুত বের করতে পারেন: web UI-এর login পাতা, footer, About/licence পাতা ও HTTP header (`Server`, `X-Powered-By`) দেখে; server-এ shell থাকলে `ss -tulpn` দিয়ে কোন port খোলা (যেমন 514/udp syslog, 2055/udp NetFlow, 1813/udp RADIUS accounting); আর router-এ `/system logging action print detail`, `/system logging print`, `/ip traffic-flow print` এবং `/ip firewall nat print where log=yes` দিয়ে কী কোথায় যাচ্ছে `[VERIFY-SITE]`। এখান থেকে একটি বাস্তব ঝুঁকিও বেরোয়: কিছু দেশি log server router-এর API-ও poll করে, যেমন AjerX API-SSL দিয়ে PPPoE/Hotspot session টানে ([AjerX](https://ajerx.com/logserver-features.html))। Umbrella-ও তা করলে আগের অংশের `available-from` সীমা তার সংযোগ কেটে দেবে, তাই সীমা বসানোর আগে `/user active print` দেখা জরুরি `[VERIFY-SITE]`।

| কাজ | সম্ভব? | শর্ত |
|---|---|---|
| Router থেকে PPP event-এর নিজস্ব কপি নেওয়া | হ্যাঁ | দ্বিতীয় remote logging action; Umbrella অক্ষত `[VERIFY-LAB]` |
| IP + সময় থেকে গ্রাহক খোঁজা (LEA অনুরোধ) | Umbrella UI/export দিয়ে; API শুধু vendor দিলে | `[VERIFY-SITE]` |
| Umbrella-র database পড়া | vendor-অনুমোদিত read-only user/view হলে | কখনো write নয় |
| Billing-এর session উৎস হিসেবে Umbrella | না | API, format ও retention অজানা |
| Umbrella-র per-connection log VM-এ নকল করা | না | আয়তন অনেক বড় |

শেষ সারিটির কারণ আয়তন। AjerX-এর নিজস্ব হিসাবে per-flow log-এ প্রায় **১ TB প্রতি ১,০০০ গ্রাহক প্রতি বছর** লাগে ([AjerX](https://ajerx.com/logserver-features.html)); একই হারে ২৫,০০০ গ্রাহকে বছরে কয়েক ডজন TB, অথচ 172.16.2.14-এর পুরো disk 244 GB। তাই ভারী NAT/connection log Umbrella-তেই থাকবে, আর platform রাখবে কেবল হালকা session event (client ID, username, IP, MAC, router, interface/VLAN, শুরু-শেষ, byte)। RouterOS-এ আলাদা NAT-event logger নেই বলে ধারণা; per-connection log সাধারণত firewall rule-এ `log=yes` ও `log-prefix` দিয়ে আসে এবং PPPoE server-এ `in:` field-এ `<pppoe-USER>` থাকে, কিন্তু Umbrella ঠিক এটাই পাচ্ছে কি না router-এ দেখে নিতে হবে `[VERIFY-SITE]`। CGNAT থাকলে শুধু IP যথেষ্ট নয়: NAT-এর পেছনে IP ভাগাভাগি হয় বলে RFC 6302 Internet-facing server-দের source port ও নির্ভুল timestamp log করতে বলে ([RFC 6302](https://datatracker.ietf.org/doc/rfc6302)), ফলে LEA-র অনুরোধ আসবে IP, port ও সময় নিয়ে; তাই router, Umbrella ও platform তিনটিতেই NTP সিঙ্ক বাধ্যতামূলক `[VERIFY-SITE]`।

Vendor-কে লিখিতভাবে যা জিজ্ঞেস করতে হবে: "public IP + port + timestamp দিলে username/MAC" অথবা "username + সময়সীমা দিলে session/flow" ফেরত দেওয়ার REST API আছে কি না; তার authentication (token, IP allow-list), rate limit ও pagination; read-only DB user বা SQL view দেওয়া যায় কি না; SFTP-তে নির্ধারিত CSV export; PPP login/logout-এ syslog relay বা webhook; timestamp-এর timezone (Asia/Dhaka নাকি UTC) ও NTP; এবং retention কতদিন ও তা বদলানো যায় কি না `[VERIFY-SITE]`।

### BTRC retention: প্রকাশ্য নিয়ম তিন মাস থেকে এক বছর, নকশা হবে এক বছরের বেশি

প্রকাশ্য রেকর্ড অসম্পূর্ণ ও পরস্পরবিরোধী, এবং ২০২৬ তারিখের কোনো retention-উৎস পাওয়া যায়নি:

| সময় | উৎস | চাহিদা | অবস্থা |
|---|---|---|---|
| এপ্রিল ২০১৭ | BTRC নির্দেশনা ([Prothom Alo সম্পাদকীয়](https://www.prothomalo.com/opinion/editorial/%E0%A6%86%E0%A6%87%E0%A6%AA%E0%A6%BF-%E0%A6%B2%E0%A6%97-%E0%A6%B8%E0%A6%82%E0%A6%B0%E0%A6%95%E0%A7%8D%E0%A6%B7%E0%A6%A3%E0%A7%87%E0%A6%B0-%E0%A6%A8%E0%A6%BF%E0%A6%B0%E0%A7%8D%E0%A6%A6%E0%A7%87%E0%A6%B6%E0%A6%A8%E0%A6%BE)) | "আইপি লগ" কমপক্ষে এক বছর | নির্দেশনা; সম্পাদকীয় আইনি ভিত্তি নিয়ে প্রশ্ন তোলে |
| ২০২০ | ISP Licensing Guideline, clause 25.4 ([Financial Express](https://today.thefinancialexpress.com.bd/print/isps-to-keep-records-of-users-for-one-year-1692638399)) | user history, system failure, SNMP traffic ও bandwidth-এর daily log অন্তত ৩ মাস; LEA/Commission চাইলে নির্দিষ্ট record ৬ মাস | প্রচলিত guideline (২০২৩-এর প্রতিবেদন অনুযায়ী) |
| আগস্ট ২০২৩ | BTRC-র খসড়া সংশোধন ([Financial Express](https://today.thefinancialexpress.com.bd/print/isps-to-keep-records-of-users-for-one-year-1692638399); [Daily Star](https://www.thedailystar.net/node/3400506)) | ৬ মাস "live" + ৬ মাস storage = এক বছর | খসড়া; গৃহীত কি না অজানা |
| সেপ্টেম্বর–ডিসেম্বর ২০২৫ | Licensing Policy ([Daily Star](https://www.thedailystar.net/business/telecom/news/new-telecom-policy-trims-licensing-categories-four-3993966)); Amendment Ordinance ([Financial Express](https://thefinancialexpress.com.bd/trade/sweeping-reforms-coming-in-telecom-regulation-surveillance-regime)) | retention নিয়ে কিছু নেই; interception শুধু বিচারিক/আধা-বিচারিক অনুমোদনে; NTMC-র জায়গায় Centre for Information Support | access-এর নিয়ম বদলায়, log-এর নয় (প্রতিবেদন অনুযায়ী) |
| ২০২৫-পরবর্তী | FTSP guideline draft, clause 19.4.1 (আগের গবেষণা) | অন্তত এক বছর; IP-সহ "Data session logs/info"; সব device-এর MAC | খসড়া `[VERIFY-LEGAL]` |

শেষ সারিটি এই প্রকল্পের আগের গবেষণার technical appendix-এ যাচাইকৃত তথ্য হিসেবে লেখা। Appendix-এর একমাত্র BTRC উৎস এই [BTRC PDF](https://objectstorage.ap-dcc-gazipur-1.oraclecloud15.com/n/axvjbnqprylg/b/V2Ministry/o/office-btrc/2024/12/ed7fe810835b43a8ac5243cfd782bfce.pdf), তবে clause-টি এই নথিরই কি না এবার আবার মেলানো যায়নি `[VERIFY-LEGAL]`। ক্ষেত্র-স্তরের তালিকা (PPPoE ID, MAC, source ও NAT IP, port, timestamp) কেবল vendor-দের বিবরণে আছে ([InfinityLog](https://infinitylog.com.bd/)), কোনো পড়া-যাওয়া নিয়মে নয়। ২০২৫-এর নীতি লাইসেন্সকে চারটি শ্রেণিতে আনে, যার একটি broadband operator-সহ access network ([Daily Star](https://www.thedailystar.net/business/telecom/news/new-telecom-policy-trims-licensing-categories-four-3993966)), কিন্তু এবারের পড়া কোনো সংবাদ-প্রতিবেদনে "FTSP" শব্দটি নেই, তাই Focus Online-এর licence কোন শ্রেণিতে যাবে এবং তার শর্তে কী থাকবে, সেটিও খোলা প্রশ্ন `[VERIFY-LEGAL]`।

সিদ্ধান্তের যুক্তি সরল। এক বছর রাখলে ২০১৭-র নির্দেশনা, ২০২৩-এর খসড়া ও FTSP খসড়া তিনটিই পূরণ হয় এবং ৩ মাসের ন্যূনতম ছাড়িয়ে যায়, আর ভুল দিকে ঝুঁকির দাম (licence-সমস্যা) disk-এর দামের চেয়ে অনেক বেশি। তাই platform-এর `sessions` টেবিল (client ID, username, IP, MAC/caller-id, router, PPPoE interface/VLAN, শুরু-শেষ, byte, উৎস poll বা log) **অন্তত এক বছর, কিছুটা margin-সহ (যেমন ৪০০ দিন)** অনুসন্ধানযোগ্য থাকবে, TimescaleDB-র compression ও retention policy দিয়ে। ভারী NAT log-এর এক বছর নিশ্চিত করা Umbrella-র দায়িত্ব, যা vendor-এর কাছ থেকে লিখিত নিতে হবে `[VERIFY-SITE]`। PDPA-র "প্রয়োজনের বেশি নয়" নীতির সঙ্গে এর বিরোধ নেই, যদি নির্ধারিত মেয়াদ শেষে স্বয়ংক্রিয়ভাবে মুছে ফেলা হয়। আর ২০২৫-এর সংস্কারে তথ্য পাওয়ার পথ বিচারিক অনুমোদনে বাঁধা হওয়ায় Logs & Compliance module-এর প্রতিটি lookup-এ অনুরোধকারী সংস্থা ও আদেশের রেফারেন্স `audit_log`-এ লেখা উচিত। চূড়ান্ত মেয়াদ নিজের licence-এর শর্ত বা BTRC-র সর্বশেষ চিঠির সঙ্গে মিলিয়ে নিতে হবে `[VERIFY-LEGAL]`।

## ২৩ GiB VM-এ জায়গা আছে, যদি প্রতিটি container-এর RAM বাঁধা থাকে

শুরুর আগে প্রকল্পের নিজের নথিতে একটি অসঙ্গতি মেটাতে হবে: `CLAUDE.md` এখনও বলে "Never deploy to the LibreNMS/Ollama VM (172.16.2.14)", অথচ `docs/PROMPT.md` production-কে ঠিক এই shared VM-এ রাখে। Claude Code দুটি নির্দেশই পড়বে, তাই Phase 1-এর আগে owner-কে `CLAUDE.md`-এর লাইনটি হালনাগাদ করতে হবে `[VERIFY-SITE]`।

Docker-এর দিক থেকে মূল তথ্যগুলো নিশ্চিত। Compose v2-এ swarm ছাড়াই সাধারণ `docker compose up` `deploy.resources.limits`-এর `memory`, `cpus` ও `pids` প্রয়োগ করে; `reservations.memory` হয় soft `MemoryReservation`, আর `reservations.cpus` উপেক্ষিত, কারণ source code-এর মন্তব্য অনুযায়ী "Cpu reservation is a swarm option" ([docker/compose create.go](https://github.com/docker/compose/blob/main/pkg/compose/create.go))। একই service-এ `mem_limit` ও `deploy.resources.limits.memory`-তে ভিন্ন মান দিলে Compose file বাতিল করে ([compose-go validate.go](https://github.com/compose-spec/compose-go/blob/main/loader/validate.go))। Memory reservation একটি soft limit, তাই সুরক্ষা দেয় না; `--memory-swap` না দিলে container তার memory limit-এর সমান swap-ও নিতে পারে; আর host-এর memory ফুরালে kernel যেকোনো process মারতে পারে, যেখানে Docker container-এর OOM অগ্রাধিকার বদলায় না ([Docker: Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/))। ফলে প্রতিটি ভারী container-এ hard `limits.memory` থাকলে OOM ঘটনা সেই container-এর cgroup-এর ভেতরেই থাকে, LibreNMS-এর MariaDB-তে গিয়ে পড়ে না। CPU-র ক্ষেত্রে reservation কিছুই করে না, তাই PostgreSQL ও LibreNMS poller-কে অগ্রাধিকার দিতে Ollama-য় hard `cpus` সীমাই কার্যকর হাতিয়ার। সীমা কাজ করছে কি না `docker stats --no-stream`-এর LIMIT কলামে দেখা যায়, যেখানে host-এর ~23 GiB নয়, নির্ধারিত মান দেখাতে হবে ([Docker: container stats](https://docs.docker.com/reference/cli/docker/container/stats/))।

কোনো বাজেট বিশ্বাসযোগ্য হওয়ার আগে owner-কে নিচের শুধু-পড়া inventory চালাতে হবে, কারণ vCPU সংখ্যা, disk-এর ধরন, ফাঁকা port ও Docker/Compose সংস্করণ এখনও অজানা `[VERIFY-SITE]`:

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
```

`stat` থেকে `cgroup2fs` আসা জরুরি, কারণ Ollama ও TimescaleDB দুটোই cgroup v2-এর file পড়ে নিজেদের মাপ ঠিক করে। VMware-এ `lsblk`-এর ROTA কলাম SSD-কেও HDD দেখাতে পারে বলে Broadcom-এর KB শিরোনাম ইঙ্গিত দেয় ([Broadcom KB 414966](https://knowledge.broadcom.com/external/article/414966/vsan-disks-are-ssd-disks-showing-as-hdd.html)), তাই disk-এর ধরন vSphere admin-এর কাছে নিশ্চিত করুন `[VERIFY-SITE]`। Inventory-র পর প্রস্তাবিত শুরুর বাজেট নিচে; মাপার পর এটি সংশোধনযোগ্য:

| Consumer | প্রস্তাবিত hard limit | মন্তব্য |
|---|---|---|
| OS, page cache, Docker | limit নয়; ~3–4 GiB ফাঁকা রাখা | |
| LibreNMS stack | আগে মাপুন | owner-এর অনুমতি ছাড়া বদল নয় |
| Ollama | 8 GiB (`memswap_limit` 8 GiB) | একটি 7–8B Q4 model; অনুমতিসাপেক্ষ |
| Open WebUI | ~1 GiB | অনুমতিসাপেক্ষ |
| Portainer | ছোট | |
| focus-isp PostgreSQL/TimescaleDB | 4 GiB | `shared_buffers` ~1 GiB |
| focus-isp Valkey | 0.5 GiB | `maxmemory` সেট করুন |
| focus-isp nginx, app, horizon, scheduler, reverb, poller | মোট 1.5–2 GiB | worker-এ `pids` limit |

সব hard limit-এর যোগফল ~20 GiB-এর বেশ নিচে রাখতে হবে, যাতে 4 GiB swap-এর ওপর চাপ না পড়ে। না মিললে PROMPT অনুযায়ী বিকল্প তিনটি: Ollama-র সীমা কমানো, VM-এ RAM বাড়ানো, অথবা PostgreSQL বা Ollama অন্য VM-এ সরানো।

### Ollama-কে একটি model-এ বাঁধুন, TimescaleDB-কে প্রথম চালুর আগেই

Ollama-র default-গুলো RAM-ক্ষুধার্ত: model ৫ মিনিট memory-তে থাকে, CPU inference-এ একসঙ্গে **৩টি** model load হতে পারে, non-Apple backend-এ parallel request 1, আর context 4096 token; flash attention চালু থাকলে K/V cache `q8_0` করলে `f16`-এর প্রায় অর্ধেক memory লাগে ([Ollama FAQ](https://docs.ollama.com/faq))। বর্তমান Ollama cgroup v2-এর `memory.max` পড়ে নিজের মোট memory হিসাব করে ([ollama cpu_linux.go](https://github.com/ollama/ollama/blob/main/discover/cpu_linux.go)), তাই Docker limit দিলে সে সেটিকেই মোট ধরে। মাপের ধারণার জন্য, `llama3.1:8b-instruct-q4_K_M`-এর শুধু download-ই 4.9 GB ([ollama.com](https://ollama.com/library/llama3.1:8b-instruct-q4_K_M)); memory-তে KV cache ও buffer যোগ হয়ে আরও বেশি লাগবে, যা `ollama ps`-এর SIZE কলামে মাপতে হবে `[VERIFY-SITE]`। VM-এ GPU নেই ধরে নিয়ে প্রস্তাবটি নিচে; Ollama অন্য project-এর container, তাই এটি owner-এর অনুমোদনসাপেক্ষ:

```yaml
environment:
  OLLAMA_MAX_LOADED_MODELS: "1"
  OLLAMA_NUM_PARALLEL: "1"
  OLLAMA_CONTEXT_LENGTH: "4096"
  OLLAMA_KEEP_ALIVE: "5m"
  OLLAMA_KV_CACHE_TYPE: "q8_0"
mem_limit: 8g
memswap_limit: 8g
cpus: "<nproc দেখে ঠিক করুন>"
```

CPU-only অবস্থায় model cgroup সীমা ছাড়ালে Ollama load-error দেয় নাকি অপেক্ষা করে, তা নথিতে নেই `[VERIFY-SITE]`। Ollama-র 127.0.0.1:11434 binding যেমন আছে তেমনই থাকবে।

PostgreSQL-এর নথি `shared_buffers`-এর জন্য RAM-এর ২৫% সুপারিশ করে *dedicated* server-এর ক্ষেত্রে এবং বলে ৪০%-এর বেশিতে লাভ কম; `work_mem` প্রতিটি sort/hash operation-এ আলাদা খরচ হয়, তাই মোট ব্যবহার এর বহুগুণ হতে পারে ([PostgreSQL: Resource Consumption](https://www.postgresql.org/docs/current/runtime-config-resource.html))। Shared VM-এ হিসাব তাই container-এর সীমা ধরে: 4 GiB-এ `shared_buffers` ~1 GiB, `work_mem` 8–16 MB এবং সীমিত `max_connections`। Container-এর `/dev/shm` default 64 MB, তাই `shm_size: 256mb` বা বেশি দিতে হবে ([Docker Hub: postgres](https://hub.docker.com/_/postgres))। `timescale/timescaledb` image-এর init script প্রথমবার খালি data directory-তে cgroup-এর `memory.max` পড়ে tune করে, সীমা না থাকলে পুরো host-এর জন্য tune করে, আর `TS_TUNE_MEMORY` ও `TS_TUNE_NUM_CPUS` দিয়ে মান বেঁধে দেওয়া যায় ([timescaledb-docker tune script](https://github.com/timescale/timescaledb-docker/blob/main/docker-entrypoint-initdb.d/001_timescaledb_tune.sh))। কিন্তু PROMPT যে image বেছেছে তা `timescale/timescaledb-ha:pg18`, যা অন্য repo থেকে তৈরি, এবং এটিও একইভাবে tune করে কি না যাচাই হয়নি `[VERIFY-LAB]`। নিরাপদ পথ হলো প্রথম `up`-এর আগেই compose-এ memory/CPU limit রাখা এবং memory parameter-গুলো স্পষ্টভাবে (command flag বা `ALTER SYSTEM`) দেওয়া, auto-tune-এর ওপর ভরসা না করে।

### আলাদা project, আলাদা network, আর তিনটি নিষিদ্ধ কমান্ড

Compose project name দিয়েই container, `<project>_default` network ও volume আলাদা রাখে, আর নাম আসে `-p`, তারপর `COMPOSE_PROJECT_NAME`, তারপর top-level `name:`, শেষে directory-র নাম ক্রমে ([Docker: project name](https://docs.docker.com/compose/how-tos/project-name/))। তাই compose file-এ `name: focus-isp` থাকবে, কখনো `-p librenms` নয়; একই project name হলে অন্য stack-এর container "orphan" গণ্য হয় এবং `--remove-orphans` সেগুলো মুছে দেয় ([Docker: compose down](https://docs.docker.com/reference/cli/docker/compose/down/))। PostgreSQL ও Valkey থাকবে `internal: true` network-এ, যার কোনো default gateway নেই ([Docker: Compose networking](https://docs.docker.com/compose/how-tos/networking/))। Publish হবে শুধু nginx-এর 80/443 (খালি কি না `ss -tulpn`-এ দেখে) এবং 514 ছাড়া একটি syslog UDP port, কারণ LibreNMS-এর upstream compose 8000, 514 ও 162 নেয় ([LibreNMS compose example](https://github.com/librenms/docker/blob/master/examples/compose/compose.yml))। Docker-এ publish করা port ufw/firewalld-কে পাশ কাটায়, তাই নিয়ম লাগবে `DOCKER-USER` chain-এ ([Docker: Install on Ubuntu](https://docs.docker.com/engine/install/ubuntu/))। এ কারণেই Open WebUI-র 0.0.0.0:3000 ঝুঁকিপূর্ণ: `ENABLE_SIGNUP`-এর default True ([Open WebUI env](https://docs.openwebui.com/getting-started/env-configuration)); বর্তমান source প্রথম admin তৈরির পর sign-up বন্ধ করে, কিন্তু setting database-এ থেকে যায় ([Open WebUI auths.py](https://github.com/open-webui/open-webui/blob/main/backend/open_webui/routers/auths.py)), তাই Admin Panel-এ sign-up বন্ধ কি না ও অচেনা user আছে কি না দেখতে হবে `[VERIFY-SITE]`।

তিনটি কমান্ড এই host-এ বিপজ্জনক, এবং PROMPT এগুলো owner-এর অনুমতি ছাড়া নিষিদ্ধ করেছে। `docker system prune` host-জুড়ে সব বন্ধ container ও অব্যবহৃত network মোছে ([Docker: system prune](https://docs.docker.com/reference/cli/docker/system/prune/)), ফলে LibreNMS রক্ষণাবেক্ষণে বন্ধ থাকলে তার container-ও যাবে (bind mount-এ থাকা data অবশ্য টিকে থাকে)। `docker volume prune -a` সব অব্যবহৃত *named* volume মোছে ([Docker: volume prune](https://docs.docker.com/reference/cli/docker/volume/prune/)); Open WebUI, Ollama বা Portainer named volume-এ থাকলে container না থাকার মুহূর্তে সেগুলোও যাবে `[VERIFY-SITE]`। `docker compose down -v` project-এর ঘোষিত named volume মোছে, যদিও `external` volume কখনো নয় ([Docker: compose down](https://docs.docker.com/reference/cli/docker/compose/down/)); তাই PostgreSQL data থাকবে bind mount বা `external: true` volume-এ। Default-এ Docker daemon থামলে সব container থামে; `"live-restore": true` ও `systemctl reload docker` daemon restart ও patch upgrade-এ container চালু রাখে, কিন্তু host reboot বা major upgrade-এ নয় ([Docker: Live restore](https://docs.docker.com/engine/daemon/live-restore/))। এটি daemon-এর পরিবর্তন, তাই owner-এর অনুমোদন লাগবে। json-file log-এর `max-size` default-এ সীমাহীন ([Docker: JSON File driver](https://docs.docker.com/engine/logging/drivers/json-file/)); daemon না ছুঁয়েই focus-isp-এর প্রতিটি service-এ `logging` option দিয়ে rotation দেওয়া যায়, আর `restart: unless-stopped` ইচ্ছাকৃতভাবে থামানো worker-কে daemon restart-এর পরও থামিয়ে রাখে ([Docker: restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/))। Backup PROMPT অনুযায়ী এই VM-এর বাইরে যাবে, যা এক বছরের `sessions` টেবিলের জন্য এখন আইনগতভাবেও জরুরি।

### Ubuntu 22.04-এর মেয়াদ মে ২০২৭, তাই আগে 24.04

22.04 LTS-এর standard security maintenance শেষ **মে ২০২৭**-এ, ESM চলবে মে ২০৩২ পর্যন্ত, আর upgrade-এর পথ 22.04 থেকে 24.04 ([Ubuntu release cycle](https://ubuntu.com/about/release-cycle))। এক LTS থেকে শুধু পরের LTS-এ যাওয়া যায়; upgrade-এর সময় third-party repository (Docker-এরটিসহ) বন্ধ হয়ে যায়, এবং reboot-এর আগে upgrade সম্পূর্ণ ধরা হয় না; Ubuntu Pro-র ESM পাঁচটি মেশিন পর্যন্ত বিনামূল্যে ([Ubuntu: Upgrade your release](https://documentation.ubuntu.com/server/how-to/software/upgrade-your-release/))। Docker Engine বর্তমানে Ubuntu 26.10, 26.04, 24.04 ও 22.04 সমর্থন করে ([Docker: Install on Ubuntu](https://docs.docker.com/engine/install/ubuntu/))। 24.04-এ `needrestart` প্রভাবিত service স্বয়ংক্রিয়ভাবে restart করে ([Ubuntu: Automatic updates](https://documentation.ubuntu.com/server/how-to/software/automatic-updates/)); upstream config Docker-কে এর বাইরে রাখে ([needrestart.conf](https://github.com/liske/needrestart/blob/master/ex/needrestart.conf)), কিন্তু Ubuntu-র প্যাকেজ করা file আলাদা হতে পারে, এবং তা না হলে একটি library update পুরো `docker.service` ও সব container restart করে দেবে `[VERIFY-SITE]`।

আমাদের অবস্থান: focus-isp production-এ ওঠার আগেই owner-এর maintenance window-এ (ESXi snapshot এবং LibreNMS-এর MariaDB dump নেওয়ার পর) 24.04-এ upgrade হোক, যাতে নতুন stack দীর্ঘমেয়াদি OS-এ বসে এবং দুটি বড় পরিবর্তন একসঙ্গে না মেশে। Upgrade-এর পর Docker-এর apt source আবার চালু করে suite `jammy` থেকে `noble` করতে হবে, তারপর `docker version`, `docker compose ls` ও `docker ps` দিয়ে যাচাই। Login-এর "System restart required" বার্তার মানে `/run/reboot-required` আছে; reboot এই VM-এর সব stack একসঙ্গে restart করবে, তাই সেটিও ওই একই window-এ।

## ৩৪টি খোলা প্রশ্ন বন্ধ না করে production-এ নয়

ওপরের প্রতিটি চিহ্নিত বিষয় এখানে একসঙ্গে, যাতে Phase 0/1-এর open-questions তালিকায় সরাসরি তোলা যায়। L = CHR ল্যাব, S = সাইট বা vendor, G = আইনি।

| # | যা প্রমাণ করতে হবে | কোথায় |
|---|---|---|
| L1 | Secret-এর profile/password/disabled বদল চলমান session-এ প্রভাব ফেলে না; `/ppp active remove` সঙ্গে সঙ্গে কার্যকর করে | CHR v6 + v7 |
| L2 | Profile-এর `rate-limit` বদলালে চলমান dynamic queue অপরিবর্তিত থাকে | CHR v6 + v7 |
| L3 | `/ppp/active`-এ `listen` চলে; PPPoE-তে `bytes`/`packets` ভরা থাকে | CHR v6 + v7 |
| L4 | `<pppoe-USER>`-এ rx-byte = upload; queue `bytes`-এর ক্রম; প্রতি session-এ counter শূন্য থেকে শুরু | CHR v6 + v7 |
| L5 | Logout line-এর field-ক্রম; login line-এর হুবহু লেখা; `/ppp aaa accounting=no`-তে line আসে কি না | CHR v6 + v7 |
| L6 | API-তে `last-logged-out` (`.proplist`) ও তারিখের format; v6-এ `last-caller-id`/`last-disconnect-reason`; admin remove মানে `reset` | CHR v6 + v7 |
| L7 | `/interface pppoe-server`-এ `interface`/`vid` (v6-এ ও 7.24.7-এ আছে কি না); `remote-address` মানে MAC; `vid` কখন ভরে | CHR v6 + v7 |
| L8 | API-তে password পড়তে `sensitive` বা `show-sensitive` লাগে কি না; শুধু `write`-এ password লেখা যায় কি না | CHR v6 + v7 |
| L9 | v6-এর policy নাম ও `!` দিয়ে বাতিলের নিয়ম | CHR v6 |
| L10 | API-তে `monitor-traffic =once=` ও `/ping =count=` | CHR v6 + v7 |
| L11 | `available-from` বনাম `address`; v6-এ `max-sessions`/`tls-version`; API idle timeout | CHR v6 + v7 |
| L12 | Duplicate নামের `!trap`-এর লেখা; `comment`-এ newline বা বাংলা | CHR v6 + v7 |
| L13 | ~৪,০০০ secret/session-এ `print` ও bulk `set`-এর সময় ও CPU | CHR v6 + v7 |
| L14 | একাধিক remote action পাশাপাশি চলে; v6-এর logging property; `!account`-সহ দুই rule-এ duplicate হয় না | CHR v6 + v7 |
| L15 | `set`-এর পর password ও disabled flag পড়ে মেলে (7.21.x regression) | CHR 7.24.7 ও 7.25.2 |
| L16 | বাছাই করা PHP library API-SSL ও নতুন login-এ চলে | CHR v6 + v7 |
| L17 | `timescaledb-ha:pg18` cgroup দেখে tune করে কি না | Dev Docker |
| L18 | `editMessageText` দিয়ে ack-এর পর বার্তা বদল ও button সরানো | Test Telegram group |
| S1 | Umbrella-র পণ্য-পরিচয়, port, API/DB/export, timezone, retention-এর লিখিত প্রতিশ্রুতি | Vendor ও Umbrella server |
| S2 | Router এখন কী কোথায় পাঠায়; NAT rule-এ `log=yes`; কে API ব্যবহার করে (`/user active print`) | Production router (শুধু পড়া) |
| S3 | 172.16.2.14-এ vCPU, disk-এর ধরন, ফাঁকা port, Docker/Compose সংস্করণ, cgroup v2, `daemon.json`; router কোন উৎস-IP দেখে | Server ও router |
| S4 | প্রতিটি container-এর বর্তমান memory; Ollama model-এর আসল আকার (`ollama ps`); GPU নেই; সীমা ছাড়ালে Ollama-র আচরণ | Server |
| S5 | Open WebUI/Ollama/Portainer-এর named volume ও restart policy | Server |
| S6 | Open WebUI-তে sign-up বন্ধ ও user তালিকা পরিষ্কার | Server |
| S7 | `CLAUDE.md`-এর "Never deploy to 172.16.2.14" লাইন হালনাগাদ | Repo ও owner |
| S8 | SMS provider-এর বর্তমান BTRC enlistment, চার operator-এ (Banglalink-সহ) masking নিবন্ধন, দাম, 24/7 delivery | SMS provider |
| S9 | Router, Umbrella ও platform-এ NTP সিঙ্ক | সব device |
| S10 | ল্যাবের জন্য v6-এর সর্বশেষ build (6.49.19 নাকি 6.49.23) | MikroTik download |
| S11 | Telegram Bot API 10.3-এর পরের বদল | Telegram docs |
| S12 | 24.04-এর packaged `needrestart.conf`-এ Docker বাদ আছে কি না | Server (upgrade-এর পর) |
| G1 | Focus Online-এর licence-এ বর্তমান retention (৩ মাস নাকি ১ বছর), ক্ষেত্র-তালিকা, FTSP খসড়ার অবস্থা ও নতুন licence-শ্রেণি | BTRC ও আইনজীবী |
| G2 | PDPA 2026-এর সরকারি পাঠ: বিদেশে তথ্য পাঠানো, localisation, breach-এর সময়সীমা, ধারা ৩১–৩৫ চালুর তারিখ | আইনজীবী |
| G3 | গ্রাহকের তথ্য Telegram-এ পাঠানোর আইনি ভিত্তি ও privacy notice-এর ভাষা | আইনজীবী |
| G4 | নিজের কর্মীদের operational SMS-এর শ্রেণি (masking/transactional) | SMS provider ও BTRC |

## উপসংহার

এই গবেষণার সবচেয়ে বড় শিক্ষা হলো, RADIUS বাদ দেওয়ায় জটিলতা উধাও হয়নি, জায়গা বদলেছে। RADIUS যে accounting বিনামূল্যে দিত (session-এর শুরু-শেষ, byte, port), তা এখন API polling, `last-*` field আর অনথিভুক্ত log line জুড়ে তৈরি করতে হবে, এবং এর মধ্যে log parser-ই সবচেয়ে ভঙ্গুর অংশ। তাই CHR থেকে সংগ্রহ করা প্রতিটি RouterOS সংস্করণের নমুনা-line দিয়ে contract test হওয়া উচিত প্রকল্পের প্রথম test suite, আর provisioning-driver interface এমনভাবে আঁকা উচিত যাতে ভবিষ্যতের RADIUS driver ঠিক এই "session-ইতিহাস" স্তরটিই বদলে দিতে পারে। একই যুক্তিতে v6 router কেবল পুরনো firmware নয়, একটি স্থায়ী খরচ: কম field, সম্ভবত শুধু UDP-র log, আর এমন নথি যা আর পড়াই যায় না। NAS-গুলোকে 7.24.x long-term-এ তোলার পরিকল্পনা তাই billing-এর মতোই গুরুত্বপূর্ণ।

সতর্কবার্তার ক্ষেত্রে আসল বাধা প্রযুক্তি নয়, গতি ও আইন। Telegram-এর মিনিটে ২০ বার্তার সীমা এলাকাভিত্তিক সারাংশ বাধ্য করে, আর PDPA 2026 group chat থেকে নাম-ঠিকানা-ফোন সরিয়ে back-office link-এ পাঠায়; দেখা যায় সেই একই link acknowledge, audit ও ভূমিকাভিত্তিক অনুমতির সমস্যাও মেটায়, অর্থাৎ আইনি বাধ্যবাধকতাই এখানে ভালো নকশার দিকে ঠেলে দেয়। আর shared VM-টি একটিই ঝুঁকির বৃত্ত: Ollama-র সীমা না থাকলে LibreNMS ও billing একসঙ্গে পড়তে পারে, এবং এক বছরের session-ইতিহাস ও তার backup এই VM-এর বাইরে না থাকলে BTRC-র দায় একটি disk-এর ভাগ্যের ওপর ঝুলে থাকবে।

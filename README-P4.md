# P4 – IDS/IPS with Suricata

**Role P4:** Suricata placement, mode and configuration in the Zero Trust lab (Projet 6 – Architecture Zero Trust, INSAT).
**Branch:** `p4/ids-ips-suricata` · **Lab run:** 2026-12-03 on OPNsense 26.7 (amd64) / Suricata 8.0.6 · **Status:** design, deployment, tests, failure test, performance measurements and report all done.

P4 builds the detection layer of the architecture: **Suricata runs inside OPNsense, inspects every firewall interface, writes its events to `eve.json`, and drops the most reliable attacks inline.** The per-attack rules, their final thresholds and the automatic quarantine belong to P5. P4 supplies the engine, the configuration, the `eve.json` contract and a proposed rule set that P5 starts from.

> Every attack command in this document is for the **isolated lab only**.

---

## Contents

1. [What P4 delivered (summary)](#1-what-p4-delivered-summary)
2. [Design decisions](#2-design-decisions)
3. [Detection rules (one per scenario)](#3-detection-rules-one-per-scenario)
4. [The eve.json contract](#4-the-evejson-contract)
5. [Configuration files](#5-configuration-files)
6. [Tools and scripts](#6-tools-and-scripts)
7. [Deploying on OPNsense](#7-deploying-on-opnsense)
8. [Lab results](#8-lab-results)
9. [Report, figures and evidence](#9-report-figures-and-evidence)
10. [Limits and open coherence points](#10-limits-and-open-coherence-points)
11. [Interfaces with the other roles](#11-interfaces-with-the-other-roles)
12. [File map](#12-file-map)

---

## 1. What P4 delivered (summary)

| Task | Result |
|---|---|
| Design: placement, IDS/IPS mode, Suricata algorithm, `eve.json` contract | 9 design documents + 5 diagrams in `docs/04-ids-ips/` |
| Suricata configuration (ET Open categories, état A/B variables, offloading) | applied in the lab: IPS netmap on `em0`–`em4`, 0 check failures |
| `eve.json` output: `alert`, `flow`, `tls`, `stats`, Community ID, JA3 | checked in the lab: 1,022 events, contract `CONFORME` |
| IDS fallback when netmap fails | documented and scripted (`installer_p4.sh reglages B ids`) |
| Proposed rule set, one rule per scenario (18 SIDs, 5 in `drop`) | `docs/04-ids-ips/regles-proposees.rules`, lint: 0 errors |
| Automated installation without the GUI | `installer_p4.sh tout B ips` |
| Health monitoring (failure = 30 s without `stats`) | `surveiller_suricata.py` + Monit service `suricata_sante` |
| Failure scenario F1, with P6 | run in two variants (clean stop and `kill -STOP`): `resultats/etat-B/F1*` |
| Performance measurements, with P7 | `ips-off` / `ips-on` / `ips-on-attaque`: `resultats/performance/` |
| `eve.json` samples for P5/P7/P8 | 2 synthetic files + 1 real lab extract (249 events) |
| Unit tests | 29 tests, all passing |
| Report sections 2.3 and 4.3, plus a full P4 report as a PDF | `rapport/sections/`, `rapport/P4/Rapport_P4_IDS-IPS_Suricata.pdf` |

---

## 2. Design decisions

Detailed in `docs/04-ids-ips/01` to `09`. The main choices:

### 2.1 Placement: inside OPNsense, on every interface

| State | Inspected interfaces |
|---|---|
| **B** (Zero Trust) | WAN, DMZ (VLAN 10), Employés (VLAN 21), Serveurs (VLAN 22), Admin (VLAN 23), `wg0` |
| **A** (perimeter) | WAN, DMZ, LAN |

Each segment is one firewall interface, so all traffic between segments passes Suricata. Compared with a separate sensor on a mirror port, this needs no extra VM (the lab is limited to 8) and, more importantly, puts Suricata **inline**, which is what allows blocking. With netmap, Suricata sees frames **before** the firewall's rule engine, so a scan that the default-deny would have blocked is still detected.

WireGuard traffic is encrypted on WAN. It is inspected in clear on `wg0` and again on the egress interface.

**Known blind spots:** intra-LAN traffic in état A (PC employé 2 → DB never crosses OPNsense, which is exactly the flaw segmentation fixes); PC1 ↔ PC2 within the Employés segment in état B; HTTPS content (only the TLS handshake, SNI and JA3 are visible).

**État A:** the A0 baseline is measured **without** Suricata (firewall only), which keeps the expected results in table 7.2 accurate. An optional "A + IDS" measurement uses the same rules with `vars-etat-A.yaml`.

### 2.2 Mode: IPS (netmap), `drop` on only 5 signatures

In OPNsense the IPS mode applies to all interfaces at once, so the real granularity is the **action of each rule**. Only very high-confidence signatures whose source cannot be spoofed are set to `drop`:

| SID | Attack | Condition |
|---|---|---|
| 1000001 | SYN scan from WAN | 20 SYN in 5 s to ports other than 80/443 |
| 1000004 | NULL scan | TCP segment with no flags |
| 1000005 | Xmas scan | FIN + PSH + URG |
| 1000008 | SQL injection to 10.0.10.10 | `union … select` or `' or 1=1` in the URI |
| 1000009 | Directory traversal to 10.0.10.10 | `../` (or encoded) in the raw URI |

Every other rule, including all of ET Open, is `alert` only. The SYN flood (1000002) is alert-only and **never** triggers quarantine, because its source can be spoofed. A rule moves from `alert` to `drop` only if it has 0 false positives on the legitimate reference traffic, its source cannot be spoofed, and P5 adds it to `lint_regles.py --drop-autorises`.

**Fallback:** if netmap does not work, Suricata switches to IDS (pcap). The 5 `drop` rules become alerts (`"action":"allowed"`) and P5's automatic response does the blocking. Detection is unchanged; only the time to block increases.

### 2.3 Failure behaviour: fail-open

If Suricata stops, traffic still flows. The firewall keeps enforcing the flow matrix and default-deny: **detection is lost, filtering is not**, and the public site stays up. A failure is detected when no `stats` event has been written for **more than 30 s** (Suricata writes one every 8 s). The project checks `stats` rather than the process because a *frozen* Suricata still has a PID but can hold packets in the netmap rings. Test F1 confirmed this case (see §8.3).

### 2.4 Diagrams (`docs/04-ids-ips/diagrams/`, `.drawio` source + `.svg` export)

| Diagram | Type |
|---|---|
| `placement-suricata-etat-B` / `-etat-A` | architecture / deployment |
| `activite-suricata` | activity diagram (packet-processing algorithm) |
| `sequence-panne-suricata` | sequence diagram (F1 degradation) |
| `flux-eve-json` | data flow (who reads `eve.json`) |

---

## 3. Detection rules (one per scenario)

`docs/04-ids-ips/regles-proposees.rules` contains 18 local rules (SIDs 1000001–1000018), written against address variables so that **the same file works in état A and état B**. P5 owns the final version (`suricata/rules/p5-local.rules`). When that file exists, the packaging script uses it; otherwise it falls back to P4's proposal.

| Scenario | SID | Action | Severity | Expected in état B |
|---|---|---|---|---|
| A1 SYN / NULL / Xmas scan | 1000001 / 1000004 / 1000005 | **drop** | 1 | blocked + quarantine |
| A2 SYN flood | 1000002 (500 SYN/s) | alert | 2 | alert, **never** quarantine |
| A3 DNS tunnel from PC2 | 1000018 (new: ≥ 10 queries with a ≥ 30-char label in 60 s) | alert | 2 | alert + AI assistant analysis |
| A4 PC2 → DB / admin station | 1000003, 1000011 (first SYN), 1000010 (3 pings / 10 s) | alert | 1 | refused by firewall, alert, quarantine |
| A5 SSH brute force from WAN | 1000006 (5 SYN / 60 s to port 22) | alert | 1 | alert, quarantine |
| A6 SQL injection / traversal | 1000008 / 1000009 | **drop** | 1 | blocked + quarantine |
| A6 web form brute force | 1000007 (10 POST /login in 60 s) | alert | 1 | alert, quarantine |
| Compromised web server | 1000012–1000014 | alert | 2 | notification |
| N6 DB initiates a connection | 1000015 (TCP), 1000016 (UDP except NTP) | alert | 2 | alert, no quarantine |
| N4 non-SSH flow inside `wg0` | 1000017 | alert | 2 | alert |

Severity 1 means eligible for quarantine by P5. The minimal trigger command for each SID is in `docs/04-ids-ips/08-regles-par-scenario.md` §8.2.

**ET Open:** limited to the categories *scan*, *dos*, *web_server*, *exploit* and *info* (*info* replaces *policy* in Suricata 8). SID `2002825` ("Web Crawl using Curl") is disabled because the lab's legitimate client uses `curl`, so it was a measured false positive. Updates are frozen during the campaign so that A and B are evaluated with the same signatures. Rationale: `suricata/config/categories-et-open.md`.

---

## 4. The eve.json contract

`eve.json` is the interface between detection and the rest of the chain. The contract is specified in `docs/04-ids-ips/05-contrat-eve-json.md` and can be checked automatically with `valider_eve.py`.

| Reader | Copy | Mode |
|---|---|---|
| P5 – automatic response | `/var/log/suricata/eve.json` on OPNsense | live tail |
| P8 – central collection | shipped copy | continuous |
| P7 – evaluation, assistant | P8's central copy (never the OPNsense file) | after the campaign |

**Guaranteed fields:** `timestamp`, `event_type`, the 5-tuple, `community_id` (for joins with Zeek), `flow_id`, `alert.signature_id` / `rev` / `signature`, `alert.severity` (1 = eligible for quarantine), `alert.action` (`allowed` | `blocked`), `alert.category`, `stats.capture.kernel_packets` / `kernel_drops`, and `stats.uptime`.

**Interpretation rules for readers:**

- Suricata writes timestamps as `+0100`, while the conventions specify `+01:00`. Readers must accept both, and `eve.json` is never rewritten because it is evidence.
- One alert means one rule matched, not one attack. P7 groups alerts by (scenario, source, window).
- After a `drop`, later packets in the same flow are dropped **without new alerts**.
- If `kernel_drops` increases during an attack, a false negative may come from packet loss rather than a missing rule.
- No `stats` for more than 30 s means Suricata is down.

**Recommendations to P5:** never quarantine the firewall's `.1` addresses, the web server, the DB, the admin station, the remote admin or the external client. Never quarantine on the `dos` category or on 1000002. Require both `severity = 1` and a listed SID. Add a circuit breaker above 5 quarantines per minute.

---

## 5. Configuration files

`suricata/config/`:

| File | Purpose |
|---|---|
| `vars-etat-A.yaml` / `vars-etat-B.yaml` | address variables: `HOME_NET`, `HTTP_SERVERS`, `SQL_SERVERS`, `EMP_NET`, `SRV_NET`, `ADM_NET`, `WG_NET`, `FW_ADDRS`… **This is the only thing that changes between A and B.** |
| `eve-log.yaml` | reference `eve.json` output: event types, Community ID, `stats` every 8 s, JA3, `payload: no` |
| `categories-et-open.md` | ET Open categories enabled or excluded, and why |
| `ips-netmap.md` | IPS prerequisites (offloading disabled), checks, IDS fallback |
| `opnsense-et-open-miroir.xml` | local ET Open mirror metadata, for a lab without Internet access |
| `opnsense-regles-locales.xml.example` | declares the local rules to OPNsense |

**OPNsense 26.7 note:** `custom.yaml` is no longer included. The project config goes to `/usr/local/etc/suricata/conf.d/projet6.yaml`, which is included automatically and survives *Apply*. The `outputs` list is *merged* with OPNsense's own, because Suricata replaces the whole list on `include`. On OPNsense versions older than 24, the installer falls back to `custom.yaml`.

---

## 6. Tools and scripts

All tools live in `suricata/tools/`. The Python tools use the **standard library only** (pip is not available on OPNsense) and need Python ≥ 3.9. The shell scripts are POSIX `sh` and run on both FreeBSD and Linux.

### Deployment

| Script | Run on | What it does |
|---|---|---|
| `empaqueter_p4.sh` | your PC, repo root | builds `p4.tar.gz` (tools, config, rules), lints the rules first, picks `p5-local.rules` if it exists, otherwise P4's proposal |
| `installer_p4.sh` | OPNsense (root) | full deployment without the GUI. See the subcommands below. |
| `configurer_ids.php A\|B ips\|ids\|off [rules…] [-SID…]` | OPNsense | Suricata settings through OPNsense's MVC model (*Settings* and *Download* tabs); disables SIDs |
| `configurer_monit.php` + `sante_monit.sh` | OPNsense | creates the Monit service `suricata_sante` (check every 30 s) |

`installer_p4.sh` subcommands:

```sh
sh installer_p4.sh tout B ips         # everything below, in order (normal use)
sh installer_p4.sh reglages B ips     # Settings: interfaces, IPS netmap, home nets, syslog, Hyperscan; Apply
sh installer_p4.sh reglages B ids     # same, IDS fallback (pcap);  "reglages B off" disables Suricata
sh installer_p4.sh regles             # ET Open (5 categories, local mirror) + projet6 rules, served on 127.0.0.1:8000
sh installer_p4.sh config B [--eve]   # état B variables + stats -> conf.d/projet6.yaml, restart, check
sh installer_p4.sh config A           # same for état A
sh installer_p4.sh etat               # quick check (config + health)
sh installer_p4.sh annuler            # removes projet6.yaml / custom.yaml / projet6 rulesets, restarts
```

### Verification and monitoring

| Script | Run on | What it does |
|---|---|---|
| `verifier_config_opnsense.sh [A\|B] [--test]` | OPNsense | checks the effective config: netmap/pcap mode, offloading per NIC, interfaces, Community ID, eve types, variables, loaded rules, recent `stats`, contract on the last 5,000 lines. `--test` also runs `suricata -T`. |
| `surveiller_suricata.py [--once] [--sortie f] [--syslog]` | OPNsense | health state machine: `PANNE` (no `stats` for 30 s), `RETABLI`, `PERTES` (`kernel_drops`). `--once` is for Monit or cron. |
| `valider_eve.py <eve.json>` | anywhere | checks the contract, counts events by type and alerts by SID and action, lists gaps in `stats`, prints `CONFORME` or the violations |

### Rules, measurement and tests

| Script | Run on | What it does |
|---|---|---|
| `lint_regles.py [--table] [--drop-autorises …] <file.rules>` | workstation | static checks: SID range and duplicates, only allowed `drop` rules, every `$VARIABLE` exists in both A and B, pcre sanity |
| `test_detection.sh legitime\|wan\|employe` | external client / attacker / PC employé 2 | quick functional test: legitimate traffic, WAN attacks, lateral movement |
| `mesure_perf.sh <A\|B> <condition> [N]` | external client | TCP handshake, TTFB, 10 MB throughput (and ICMP RTT) → `resultats/performance/perf_<state>.csv` |
| `collecter_charge.sh <A\|B> <condition> <seconds>` | OPNsense | CPU, memory, Suricata CPU/RSS, and `kernel_drops`, once per second |
| `community_id.py proto src sport dst dport` | anywhere | Community ID v1, for Suricata ↔ Zeek joins (P8) |
| `generer_echantillons.py` | workstation | regenerates `suricata/samples/*.sample.json` |
| `eve_contrat.py` | module | contract definition and timestamp parser, shared by the tools and the tests |

### Unit tests

```sh
python3 -m unittest discover -s suricata/tools/tests -v     # 29 tests, OK
python3 suricata/tools/lint_regles.py docs/04-ids-ips/regles-proposees.rules   # 18 rules, 0 errors
```

The tests in `tests/test_outils_p4.py` cover:

- the official Community ID vectors (TCP, UDP, ICMP)
- `+0100` and `+01:00` timestamps
- contract violations, and sample conformance
- the F1 `stats` gap, and the monitoring state machine
- the linter: unauthorized `drop`, unknown variable, duplicate or out-of-range SID
- exactly 5 `drop` rules, and no quarantine on 1000002
- identical variable names in A and B, consistent with `CONVENTIONS.md`

### Report generation

| Script | What it does |
|---|---|
| `rapport/P4/figures_p4.py` | builds the figures (F1 availability, latency/throughput boxplots, load) from the raw lab data in `resultats/`. Needs matplotlib. |
| `rapport/P4/generer_rapport_p4.py` | builds `Rapport_P4_IDS-IPS_Suricata.pdf` with ReportLab from the figures, the evidence files and `textes_resultats.json` |

---

## 7. Deploying on OPNsense

The full beginner-friendly procedure is `docs/04-ids-ips/GUIDE-P3-PAS-A-PAS.md`. It has 17 steps, each with its expected result and a troubleshooting note. `docs/04-ids-ips/04-configuration-opnsense.md` explains what each step does under the hood. The short version:

```sh
# 1. On your PC, at the repo root
sh suricata/tools/empaqueter_p4.sh
scp p4.tar.gz root@<opnsense>:/root/

# 2. On OPNsense (root shell)
mkdir -p /root/p4 && tar -xzf /root/p4.tar.gz -C /root/p4 && cd /root/p4
#    prerequisite: Interfaces > Settings > disable Hardware CRC / TSO / LRO / VLAN filtering, then reboot
sh installer_p4.sh tout B ips
sh verifier_config_opnsense.sh B --test        # expect "0 échec(s)"
python3 surveiller_suricata.py --once          # expect {"etat": "SAIN", ...}
php configurer_monit.php /root/p4/sante_monit.sh   # Monit health check every 30 s
configctl template reload OPNsense/Monit && configctl monit restart

# 3. Functional tests (isolated lab)
sh test_detection.sh legitime                  # external client: no alert expected
sh test_detection.sh wan                       # attacker: 1000001/04/05/08/09 -> "blocked", 1000006 alert
sh test_detection.sh employe                   # PC employé 2: 1000003/10/11/18 alerts
python3 valider_eve.py /var/log/suricata/eve.json   # expect CONFORME
```

To switch between état A and état B, run `sh installer_p4.sh config A` (or `B`) and adjust the interfaces. **No rule changes.**

---

## 8. Lab results

All results come from the real lab: OPNsense 26.7 / Suricata 8.0.6, état B, 2026-12-03. The synthetic samples are used only to test the tools.

### 8.1 Configuration check (`rapport/P4/preuves/etape10.txt`)

- IPS (netmap) mode is active. CRC, TSO and LRO are disabled on `em0`–`em4`.
- 5 interfaces are inspected. `wg0` was missing because WireGuard was not configured yet (the only warning).
- Community ID, the `alert`/`flow`/`tls`/`stats` event types, and JA3 are enabled. The variables are correct.
- The last 5,000 lines match the contract. Result: **0 échec(s)**, health `SAIN`, `kernel_drops` = 0.

### 8.2 Detection tests (`resultats/etat-B/eve-tests-B.json`, 1,022 events → `CONFORME`)

| | |
|---|---|
| Events | alert 252 · drop 186 · flow 241 · dns 306 · http 20 · stats 17 |
| Alerts by SID | 1000001 = 178 · 1000003 = 2 · 1000004 = 2 · 1000005 = 2 · 1000006 = 5 · 1000008 = 1 · 1000009 = 1 · 1000010 = 1 · 1000011 = 2 · 1000016 = 56 · 1000018 = 1 · ET 2049400 = 1 |
| Alerts by action | **blocked 184** · allowed 68 |
| `kernel_drops` | 0 |

All 5 `drop` signatures actually blocked the WAN attacks (`action: blocked`). Legitimate traffic (N1) raised no alert once ET SID 2002825 was disabled.

### 8.3 Failure scenario F1 (`resultats/etat-B/F1a_*`, `F1b_*`)

| | F1a – clean stop (90 s) | F1b – freeze with `kill -STOP` (90 s) |
|---|---|---|
| HTTP availability | **379/391 (96.9 %)**: fail-open. 12 failures in two short cuts (≈ 10 s at stop, ≈ 20 s at restart) while netmap reset the NICs | **286/328 (87.2 %)**: all 42 requests during the freeze failed, so a frozen Suricata is **fail-closed in practice** |
| `PANNE` detected by the monitor | T0 + 33 s (gap 30.3 s) | T0 + 26 s (gap 31.3 s) |
| Monit | failure at T0 + 74 s | failure at T0 + 43 s |
| Recovery | `RETABLI` after 142.6 s | `RETABLI` immediately on `SIGCONT` |

A PID-based check would not have seen the F1b freeze. The `stats`-based monitor caught it. This confirms the design choice in §2.3 and is reported as limit L8.

### 8.4 Cost of inspection (`resultats/performance/`, external client → 10.0.10.10)

Medians: TCP and TTFB are over 200 measurements per condition, throughput over a 10 MB download repeated 10 times.

| Condition | TCP handshake | TTFB | Throughput | `kernel_drops` |
|---|---|---|---|---|
| `ips-off` | 2.02 ms | 3.43 ms | 323.7 Mbit/s | – |
| `ips-on` | 1.94 ms | 3.51 ms (+0.08) | 310.4 Mbit/s (−4.1 %) | 0 |
| `ips-on-attaque` (continuous WAN scan) | 2.61 ms | 5.02 ms (+1.59) | 221.6 Mbit/s (−31.6 %) | 0 |

The inline IPS costs almost nothing on legitimate traffic, well under the 10 ms target. Under attack it absorbs the scan for about a third of the throughput in this VM, still with zero packet loss. ICMP RTT could not be measured from the external client because P3's matrix blocks ICMP from WAN. Per-second CPU and memory samples are in `charge_B_*.csv`, and P7 does the official statistics.

---

## 9. Report, figures and evidence

| Path | Content |
|---|---|
| `rapport/P4/Rapport_P4_IDS-IPS_Suricata.pdf` | full P4 scientific report (generated) |
| `rapport/sections/2.3-ids-ips.md` | report section 2.3: IDS/IPS background, signatures vs. anomalies, Suricata, the IDS-or-IPS trade-off |
| `rapport/sections/4.3-deploiement-suricata.md` | report section 4.3: deployment, with lab evidence references |
| `rapport/P4/figures/` | F1 availability, `perf_B`, `charge_B`, diagram PNGs, OPNsense and attacker screenshots |
| `rapport/P4/preuves/` | `versions.txt`, `etape10.txt` (config check), `etape11-13-valider_eve.txt`, `monit.log` |
| `rapport/P4/textes_resultats.json` | result paragraphs used by the generator |
| `docs/pdf/P4-detection-IDS-IPS-Suricata.pdf` | original P4 role document |
| `suricata/samples/eve-etat-B-reel.json` | real lab extract (249 events, `CONFORME`) |
| `suricata/samples/*.sample.json` | synthetic samples (campaign, F1) for P5/P7/P8 unit tests |

---

## 10. Limits and open coherence points

From `docs/04-ids-ips/09-limites-et-coherence.md`:

| # | Limit | Mitigation |
|---|---|---|
| L1 | Intra-segment traffic is invisible (whole LAN in A; PC1 ↔ PC2 in B) | assumed; port isolation as future work |
| L2 | HTTPS is not decrypted, so the web rules apply to port 80 only | A6 campaign runs over HTTP; JA3/SNI characterise TLS |
| L3 | Spoofable sources (SYN flood) | no quarantine on 1000002 or `dos` |
| L4 | Rules are written for known scenarios, so the TPR is optimistic | ET Open as well; stated explicitly |
| L5 | Threshold rules miss slow scans | ET `emerging-scan`; P6 may add a slow-scan test |
| L6 | Capture loss under load | `kernel_drops` collected (0 measured) |
| L7 | netmap in a VM may fail | IDS fallback scripted |
| L8 | A frozen Suricata is fail-closed in practice (**confirmed by F1b**) | `stats`-based monitoring and Monit |
| L9 | ET Open updates are frozen | deliberate, so A and B are compared with identical rules |

Open points: **#11** état A with or without Suricata (P4 proposes A0 = firewall only, P1 decides), **#12** SID 1000018 for A3 (P5 to validate), **#13** `+0100` vs `+01:00` in `CONVENTIONS.md` (P1), **#14** VLANs vs. one virtual network per segment (P3), and inspecting `wg0` once P3 has created it.

---

## 11. Interfaces with the other roles

| With | P4 receives | P4 provides | Where |
|---|---|---|---|
| P2, P3 | A/B addressing, flow matrices | inspection on every interface; A/B variables | `suricata/config/vars-etat-*.yaml` |
| P5 | per-attack rules, quarantine threshold | live `eve.json`, severity, action; proposed rules; samples | `05-contrat-eve-json.md`, `regles-proposees.rules`, `suricata/samples/` |
| P6 | attack scenarios | one detection rule per scenario; F1 protocol and run | `08-regles-par-scenario.md`, `06-panne-degradation.md` |
| P7 | measurement protocol | alert timestamps (MTTD), ΔRTT, load CSVs | `07-performance.md`, `resultats/performance/` |
| P8 | correlation needs | Community ID, `flow`/`tls`/`stats` events, the "30 s without stats" rule | `05-contrat-eve-json.md`, `community_id.py` |

---

## 12. File map

```
docs/04-ids-ips/
├── README.md                        index of the design deliverables
├── 01-placement.md … 09-limites-et-coherence.md
├── GUIDE-P3-PAS-A-PAS.md            17-step lab guide
├── regles-proposees.rules           18 proposed local rules (1000001–1000018)
└── diagrams/                        5 diagrams (.drawio + .svg)
docs/pdf/P4-detection-IDS-IPS-Suricata.pdf

suricata/
├── config/                          vars A/B, eve-log.yaml, ET Open choices, netmap, OPNsense XML
├── samples/                         eve.json samples (2 synthetic + 1 real)
└── tools/                           deployment, verification, monitoring, measurement, lint, tests

resultats/
├── etat-B/                          eve-tests-B.json, F1a/F1b (curl, nmap, events, health)
└── performance/                     perf_B.csv, charge_B_{ips-off,ips-on,ips-on-attaque}.csv

rapport/
├── sections/2.3-ids-ips.md, 4.3-deploiement-suricata.md
└── P4/                              PDF report, generators, figures/, preuves/
```

**Commits on `p4/ids-ips-suricata`:**

```
72f1643 feat(suricata): P4 IDS/IPS – conception, configuration, outils et échantillons
832737b feat(suricata): guide pas à pas pour P3 + installation automatisée
3dc78a1 feat(suricata): installation sans GUI pour OPNsense 26.7 (conf.d, miroir ET Open, Monit)
a663967 feat(suricata): résultats labo P4, preuves, extrait réel et rapport PDF
```

**References:** NIST SP 800-94 (IDPS) · NIST SP 800-207 (Zero Trust) · [Suricata User Guide](https://docs.suricata.io/) · [OPNsense IPS](https://docs.opnsense.org/manual/ips.html) · [ET Open](https://rules.emergingthreats.net/) · [Community ID spec](https://github.com/corelight/community-id-spec) · L. Rizzo, *netmap*, USENIX ATC 2012 · [JA3](https://github.com/salesforce/ja3).

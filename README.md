# Projet 6 – Zero Trust Architecture & Network Defence

**INSAT – Université de Carthage · Génie logiciel · Academic year 2026–2027**

![OPNsense](https://img.shields.io/badge/Firewall-OPNsense%2026.7-orange)
![Suricata](https://img.shields.io/badge/IDS%2FIPS-Suricata%208.0-red)
![WireGuard](https://img.shields.io/badge/VPN-WireGuard-88171a)
![Python](https://img.shields.io/badge/Python-3.9%2B-3776ab)
![Lab](https://img.shields.io/badge/Lab-GNS3%20%2B%20VirtualBox-555)

This project takes a network defence from a classic **perimeter model** to a **Zero Trust architecture** (NIST SP 800-207) and measures the difference:

- **État A (perimeter):** WAN / DMZ / LAN behind one stateful firewall. Once inside the LAN, everything is trusted.
- **État B (Zero Trust):** micro-segmentation in VLANs, least-privilege flow rules (default deny), Suricata in inline IPS mode, and admin access only through WireGuard.

On top of état B, the project adds an **automated response chain**: a Suricata alert puts the source in quarantine through the OPNsense API in under a second. A **SOC layer** then computes detection KPIs (MTTD, MTTR, precision/recall) and adds context to true positives with a RAG assistant.

> ⚠️ **Ethics:** every attack script in this repository runs **only** inside the isolated lab.

---

## Table of contents

1. [Architecture at a glance](#1-architecture-at-a-glance)
2. [Detection & response pipeline](#2-detection--response-pipeline)
3. [Key results](#3-key-results)
4. [Repository structure](#4-repository-structure)
5. [Documentation index](#5-documentation-index)
6. [Getting started](#6-getting-started)
7. [Team & roles](#7-team--roles)
8. [Contributing](#8-contributing)
9. [References](#9-references)

---

## 1. Architecture at a glance

```mermaid
flowchart TB
    subgraph WAN["WAN 192.168.100.0/24"]
        attaquant["Attaquant .10"]
        clientext["Client externe .20<br/>(WireGuard 10.0.30.2)"]
    end
    subgraph DMZ["DMZ · VLAN 10 · 10.0.10.0/24"]
        web["Serveur web .10"]
    end
    subgraph EMP["Employés · VLAN 21 · 10.0.21.0/24"]
        pc1["PC 1 .10"]
        pc2["PC 2 .11"]
    end
    subgraph SERV["Serveurs · VLAN 22 · 10.0.22.0/24"]
        db["Base de données .50"]
    end
    subgraph ADMIN["Admin · VLAN 23 · 10.0.23.0/24"]
        admin["Poste admin .100"]
    end
    FW{{"OPNsense + Suricata IPS<br/>.1 in every segment · wg0 10.0.30.1"}}
    WAN --- FW
    DMZ --- FW
    EMP --- FW
    SERV --- FW
    ADMIN --- FW
```

### Addressing plan

| Machine | État A (perimeter) | État B (Zero Trust) |
|---|---|---|
| OPNsense (+ Suricata) | `.1` in each zone | `.1` in each segment, `wg0` 10.0.30.1 |
| Attaquant | 192.168.100.10 (WAN) | 192.168.100.10 (WAN) |
| Client externe / admin distant | 192.168.100.20 | 192.168.100.20, tunnel 10.0.30.2 |
| Serveur web | 10.0.10.10 (DMZ) | 10.0.10.10 (DMZ, VLAN 10) |
| PC employé 1 / 2 | 10.0.20.10 / .11 (LAN) | 10.0.21.10 / .11 (Employés, VLAN 21) |
| Base de données | 10.0.20.50 (LAN) | 10.0.22.50 (Serveurs, VLAN 22) |
| Poste admin | 10.0.20.100 (LAN) | 10.0.23.100 (Admin, VLAN 23) |

### Flow matrix (état B, default deny)

| From \ To | Web 80/443 | DB 3306 | SSH (web, db, admin) | Internet 80/443 |
|---|---|---|---|---|
| WAN | ✅ | ❌ | ❌ | – |
| VPN (client-ext) | ❌ | ❌ | ✅ port 22 only | – |
| DMZ (web) | – | ✅ | ❌ | ❌ |
| Employés | ❌ | ❌ | ❌ | ✅ |
| Serveurs (db) | ❌ | – | ❌ | ❌ |
| Admin | web UI ✅ | ❌ | ✅ to DMZ + Serveurs | ❌ |

The single source of truth for names, IPs and flows is [`CONVENTIONS.md`](CONVENTIONS.md). Any change is made there first.

---

## 2. Detection & response pipeline

```mermaid
flowchart LR
    S["Scénarios<br/>nominal · attaques · pannes"] -->|traffic| SUR["Suricata IPS<br/>ET Open + 18 local SIDs"]
    SUR -->|"eve.json<br/>(Community ID)"| SOAR["reponse_auto.py<br/>(mini-SOAR)"]
    SOAR -->|"API: alias QUARANTAINE"| PF["OPNsense pf<br/>rules 0a / 0b"]
    SUR --> KPI["evaluateur_kpi.py<br/>MTTD · MTTR · precision"]
    SOAR -->|reponse.json| KPI
    S -->|vérité terrain| KPI
    KPI --> RAG["assistant_soc.py<br/>RAG enrichment"]
```

| Stage | Component | Module |
|---|---|---|
| Detection | Suricata 8 in IPS (netmap) mode on every interface, `drop` on the 5 most reliable SIDs, alerts on the rest | [`suricata/`](suricata/) · [`docs/04-ids-ips/`](docs/04-ids-ips/README.md) |
| Local rules | 18 SIDs (1000001–1000018), one file for both states, only variables change | [`suricata/rules/p5-local.rules`](suricata/rules/p5-local.rules) |
| Response | Reads alerts live from eve.json and puts the source in quarantine through the OPNsense API. Includes a whitelist, a circuit breaker and idempotent calls | [`soar/`](soar/README.md) |
| Validation | Nominal, attack and failure scenarios (N1–N7, A1–A6, F1–F3), MITRE ATT&CK mapping, ground truth | [`scenarios/`](scenarios/) |
| SOC / AI | A deterministic KPI evaluator, plus a RAG assistant that suggests context and never acts on its own | [`soc-ia/`](soc-ia/README.md) |

**Stack:** OPNsense · Suricata · WireGuard · GNS3 · VirtualBox · Zeek / Wireshark · Grafana · Python · ChromaDB · OpenRouter · Pydantic

---

## 3. Key results

Measured in the lab on état B (OPNsense 26.7, Suricata 8.0.6):

| Indicator | Result | Evidence |
|---|---|---|
| Automatic quarantine (MTTR, 11 runs) | **median 481 ms** (min 389, max 772, mean 521 ms) | [`resultats/etat-B/P5/resume.md`](resultats/etat-B/P5/resume.md) |
| Inline blocking | 5 `drop` SIDs confirmed `blocked` (scan, SQLi, path traversal…) | [`resultats/etat-B/`](resultats/etat-B/) |
| Robustness | Quarantine survives `kill -9`, eve.json rotation, API failure and reboot | [`resultats/etat-B/P5/preuves/`](resultats/etat-B/P5/preuves/) |
| Suricata failure (F1) | Fail-open behaviour documented and supervised (alert after 30 s without `stats`) | [`resultats/etat-B/F1*`](resultats/etat-B/) · [`06-panne-degradation.md`](docs/04-ids-ips/06-panne-degradation.md) |
| IPS performance cost | RTT / TTFB / CPU with IPS off, on, and on under attack | [`resultats/performance/`](resultats/performance/) |

Full reports (PDF): [P4 – IDS/IPS Suricata](rapport/P4/Rapport_P4_IDS-IPS_Suricata.pdf) · [P5 – Suricata rules & automatic response](rapport/P5/Rapport_P5_Regles-Suricata_Reponse-automatique.pdf)

---

## 4. Repository structure

```
Architecture-Zero-Trust/
├── CONVENTIONS.md            # single source of truth: names, IPs, networks, file naming
├── PLAN-Repo-…md             # repo plan and task split per role (P1 → P8)
├── docs/                     # design deliverables per role (diagrams: .drawio + .svg)
│   ├── 04-ids-ips/           #   P4 – Suricata placement, mode, eve.json contract, lab guide
│   ├── 05-reponse-auto/      #   P5 – attack → rule → response → MITRE, sequence diagrams
│   ├── 0X-*/                 #   other roles (architecture, firewall, segmentation, …)
│   └── pdf/                  #   original role briefs
├── lab/                      # reproducible lab: hypervisor scripts, VM setup, OPNsense config, WireGuard
├── suricata/                 # Suricata config (vars A/B, eve-log), local rules, eve.json samples, tools
├── soar/                     # automatic response / quarantine (reponse_auto.py) + OPNsense installer + tests
├── scenarios/                # nominal, attack and failure scenarios, campaign runner, MITRE mapping
├── soc-ia/                   # KPI evaluator + RAG SOC assistant
├── monitoring/               # central log collection, Grafana dashboards
├── forensique/               # capture, Zeek, Wireshark, incident reports
├── resultats/                # measured results (état A, état B, comparison, performance)
└── rapport/                  # scientific report: sections (.md), generators, PDFs, evidence
```

| Folder | Content | Owner |
|---|---|---|
| [`docs/`](docs/) | Design deliverables per role | P1–P8 |
| [`lab/`](lab/) | Hypervisor, VM setup, OPNsense configs (état A / B), WireGuard | P1, P2, P3 |
| [`suricata/`](suricata/) | Suricata configuration, local rules, eve.json samples, P4 tools | P4, P5 |
| [`soar/`](soar/) | Automatic response / quarantine | P5 |
| [`scenarios/`](scenarios/) | Nominal / attack / failure scenarios + ground truth | P6 |
| [`soc-ia/`](soc-ia/) | KPI engine and RAG SOC assistant | P7 |
| [`monitoring/`](monitoring/) | Central log collection and Grafana dashboards | P8 |
| [`forensique/`](forensique/) | Capture scripts, Zeek, Wireshark filters, incident reports | P8 |
| [`resultats/`](resultats/) | Measured results | P6, P7 |
| [`rapport/`](rapport/) | Final scientific report | P1 |

---

## 5. Documentation index

Each module has its own README with the details.

### Quick access by role

| Role | Main README | Related docs |
|---|---|---|
| **P1** – Architecture & coordination | [`CONVENTIONS.md`](CONVENTIONS.md) | [Repo plan](PLAN-Repo-Architecture-Zero-Trust.md) · [report sections](rapport/sections/) |
| **P2 / P3** – Firewall, segmentation, WireGuard | [Lab setup guide – État B](lab/README%20STATE%20B.md) | [`lab/`](lab/) |
| **P4** – IDS/IPS Suricata | [`docs/04-ids-ips/README.md`](docs/04-ids-ips/README.md) | [config](suricata/config/README.md) · [tools](suricata/tools/README.md) · [samples](suricata/samples/README.md) · [lab guide](docs/04-ids-ips/GUIDE-P3-PAS-A-PAS.md) |
| **P5** – Rules & automatic response | [`docs/05-reponse-auto/README.md`](docs/05-reponse-auto/README.md) | [`soar/README.md`](soar/README.md) · [lab results](resultats/etat-B/P5/resume.md) |
| **P6** – Validation scenarios | [`scenarios/`](scenarios/) *(no README yet)* | [MITRE mapping](scenarios/mitre-mapping.csv) |
| **P7** – SOC & AI | [`soc-ia/README.md`](soc-ia/README.md) | [performance results](resultats/performance/) |
| **P8** – Forensics & monitoring | *(not started yet)* | [`forensique/`](forensique/) · [`monitoring/`](monitoring/) |

### Full index

### 🧪 Lab & infrastructure
| Document | What you will find |
|---|---|
| [**Lab setup guide – État B**](lab/README%20STATE%20B.md) | Build the full Zero Trust lab from scratch (OPNsense + GNS3 + VirtualBox) in 13 phases, each with a *done when* check, plus troubleshooting |
| [`CONVENTIONS.md`](CONVENTIONS.md) | Machine names, addressing plan, networks, component and file naming |
| [`PLAN-Repo-Architecture-Zero-Trust.md`](PLAN-Repo-Architecture-Zero-Trust.md) | Repo plan, tasks per role, cross-role coherence items, order of work |

### 🛡️ Detection – Suricata IDS/IPS (P4)
| Document | What you will find |
|---|---|
| [**`docs/04-ids-ips/README.md`**](docs/04-ids-ips/README.md) | Design deliverables: placement, IDS vs IPS mode, algorithm, eve.json contract, failure handling, performance, limits |
| [`docs/04-ids-ips/GUIDE-P3-PAS-A-PAS.md`](docs/04-ids-ips/GUIDE-P3-PAS-A-PAS.md) | Step-by-step deployment of Suricata in the lab (17 steps) |
| [`suricata/config/README.md`](suricata/config/README.md) | Address variables for état A / B, eve.json output, ET Open categories, netmap prerequisites |
| [`suricata/config/categories-et-open.md`](suricata/config/categories-et-open.md) | ET Open categories enabled / excluded, and why |
| [`suricata/config/ips-netmap.md`](suricata/config/ips-netmap.md) | Inline IPS through netmap: prerequisites (offloading), checks, fallback to IDS |
| [`suricata/tools/README.md`](suricata/tools/README.md) | Tools: config check, eve.json validator, supervision, rule linter, Community ID, perf measurement, installer |
| [`suricata/samples/README.md`](suricata/samples/README.md) | Synthetic and real eve.json samples and how they are used by P5 / P7 / P8 |

**P4 design documents**, one per section of the design. The report column gives the report section each one feeds.

| # | Document | Content | Report |
|---|---|---|---|
| 1 | [Placement](docs/04-ids-ips/01-placement.md) | Suricata inside OPNsense, inspected interfaces in A / B, blind spots | 4.3, 9 |
| 2 | [IDS or IPS mode](docs/04-ids-ips/02-mode-ids-ips.md) | IPS netmap, `drop` on 5 SIDs, alert → drop criteria, IDS fallback | 2.3, 4.3 |
| 3 | [Suricata algorithm](docs/04-ids-ips/03-algorithme-suricata.md) | Pseudo-code and activity diagram | 2.3 |
| 4 | [OPNsense configuration](docs/04-ids-ips/04-configuration-opnsense.md) | Deployment procedure and evidence to collect | 4.3 |
| 5 | [eve.json contract](docs/04-ids-ips/05-contrat-eve-json.md) | Fields guaranteed to P5 / P7 / P8, how to read them | 4.3 → 4.5, 4.6, 7.5 |
| 6 | [Failure & degradation](docs/04-ids-ips/06-panne-degradation.md) | Fail-open, supervision through `stats`, protocol F1 | 7.4 |
| 7 | [Performance](docs/04-ids-ips/07-performance.md) | ΔRTT, throughput, CPU / RAM with and without IPS | 8.3 |
| 8 | [Rules per scenario](docs/04-ids-ips/08-regles-par-scenario.md) · [`regles-proposees.rules`](docs/04-ids-ips/regles-proposees.rules) | One detection rule per scenario, trigger commands | 4.3, 7.3 |
| 9 | [Limits & coherence](docs/04-ids-ips/09-limites-et-coherence.md) | Limits, threats to validity, coherence points | 9 |

### ⚡ Response – quarantine & mini-SOAR (P5)
| Document | What you will find |
|---|---|
| [**`docs/05-reponse-auto/README.md`**](docs/05-reponse-auto/README.md) | Attack → SID → action → MITRE table, detection/blocking sequence, decision logic, coherence decisions |
| [`soar/README.md`](soar/README.md) | Installing `reponse_auto.py` on OPNsense without the GUI, releasing hosts, log formats, safeguards, offline tests |
| [`resultats/etat-B/P5/resume.md`](resultats/etat-B/P5/resume.md) | Lab test campaign summary and MTTR per test |

### 🎯 Validation scenarios (P6)
| Document | What you will find |
|---|---|
| [`scenarios/mitre-mapping.csv`](scenarios/mitre-mapping.csv) | Each attack scenario mapped to its MITRE ATT&CK tactic and technique, and the detection expected |
| [`scenarios/campagne.sh`](scenarios/campagne.sh) · [`run_scenario.sh`](scenarios/run_scenario.sh) | Campaign runner (one command per VM) and single-scenario runner that records ground truth |

### 📊 SOC & AI (P7)
| Document | What you will find |
|---|---|
| [**`soc-ia/README.md`**](soc-ia/README.md) | KPI evaluator and RAG assistant: usage, input contracts (`verite_terrain.csv`, `eve.json`, `reponse.json`), data protection |

### 📝 Report sections
| Document | Topic |
|---|---|
| [`rapport/sections/2.3-ids-ips.md`](rapport/sections/2.3-ids-ips.md) | IDS/IPS background |
| [`rapport/sections/4.3-deploiement-suricata.md`](rapport/sections/4.3-deploiement-suricata.md) | Suricata deployment |
| [`rapport/sections/4.5-quarantaine-reponse-auto.md`](rapport/sections/4.5-quarantaine-reponse-auto.md) | Quarantine & automatic response |

### 🖼️ Diagrams
Diagrams are stored as an editable `.drawio` source and an `.svg` export. The sequence and decision diagrams for automatic response are drawn in Mermaid inside [`docs/05-reponse-auto/README.md`](docs/05-reponse-auto/README.md).

| Diagram | Type | Files |
|---|---|---|
| Suricata placement – état B | Architecture / deployment | [svg](docs/04-ids-ips/diagrams/placement-suricata-etat-B.svg) · [drawio](docs/04-ids-ips/diagrams/placement-suricata-etat-B.drawio) |
| Suricata placement – état A | Architecture / deployment | [svg](docs/04-ids-ips/diagrams/placement-suricata-etat-A.svg) · [drawio](docs/04-ids-ips/diagrams/placement-suricata-etat-A.drawio) |
| Suricata algorithm | Activity | [svg](docs/04-ids-ips/diagrams/activite-suricata.svg) · [drawio](docs/04-ids-ips/diagrams/activite-suricata.drawio) |
| Suricata failure (F1) | Sequence | [svg](docs/04-ids-ips/diagrams/sequence-panne-suricata.svg) · [drawio](docs/04-ids-ips/diagrams/sequence-panne-suricata.drawio) |
| eve.json data flow | Data flow (who reads eve.json) | [svg](docs/04-ids-ips/diagrams/flux-eve-json.svg) · [drawio](docs/04-ids-ips/diagrams/flux-eve-json.drawio) |

<details>
<summary><b>Preview the diagrams</b></summary>

#### Suricata placement – état B
![Suricata placement in état B](docs/04-ids-ips/diagrams/placement-suricata-etat-B.svg)

#### Suricata placement – état A
![Suricata placement in état A](docs/04-ids-ips/diagrams/placement-suricata-etat-A.svg)

#### Suricata algorithm
![Suricata activity diagram](docs/04-ids-ips/diagrams/activite-suricata.svg)

#### Suricata failure (F1)
![Suricata failure sequence](docs/04-ids-ips/diagrams/sequence-panne-suricata.svg)

#### eve.json data flow
![eve.json data flow](docs/04-ids-ips/diagrams/flux-eve-json.svg)

</details>

### 📄 Original role briefs (PDF)
[P4 – IDS/IPS detection (Suricata)](docs/pdf/P4-detection-IDS-IPS-Suricata.pdf) · [P5 – Suricata rules & automatic response](docs/pdf/P5-regles-Suricata-et-reponse-automatique.pdf)

---

## 6. Getting started

### Prerequisites
Ubuntu 22.04+ host, 4+ cores with VT-x / AMD-V, 8 GB RAM (16 GB recommended), 40 GB free disk. You need internet only for the first lab phases.

### Build the lab
```bash
git clone <repo URL> Architecture-Zero-Trust && cd Architecture-Zero-Trust
./lab/hyperviseur/00-preflight.sh               # check the host
./lab/hyperviseur/01-install-host.sh            # VirtualBox + GNS3 (then log out / in)
./lab/hyperviseur/02-download-isos.sh           # Debian + OPNsense ISOs, SHA-256 checked
./lab/hyperviseur/03-create-debian-template.sh  # hands-free Debian template
./lab/hyperviseur/04-create-opnsense-vm.sh      # OPNsense VM
./lab/hyperviseur/05-gns3-build-topology.sh     # GNS3 topology and cabling
```
Then follow phases 7–13 in the [lab guide](lab/README%20STATE%20B.md#step-by-step).

### Deploy detection and response (on OPNsense)
```sh
sh suricata/tools/empaqueter_p4.sh                    # package P4 tools, copy to OPNsense, then:
sh installer_p4.sh tout B ips                         # Suricata IPS + ET Open + local rules
cd /root/p5 && sh installer_p5.sh tout                # quarantine alias, rules, API user, service
```

### Run the tests and evaluation (workstation)
```sh
python3 -m unittest discover -s suricata/tools/tests -v   # P4 tools
python3 -m unittest discover -s soar/tests -v             # P5 response logic (no firewall needed)
cd soc-ia && pip install -r requirements.txt && python evaluateur_kpi.py
```

---

## 7. Team & roles

| Role | Responsibility |
|---|---|
| **P1** | Project lead / security architect: global architecture, coherence, integration, report |
| **P2** | Firewall: addressing plan, état A, stateful rules, OPNsense |
| **P3** | Segmentation: VLANs, Zero Trust état B, target flow matrix, WireGuard |
| **P4** | IDS/IPS: Suricata placement, mode and configuration |
| **P5** | IDS/IPS: detection rules, automatic response, quarantine |
| **P6** | Validation: nominal / attack / failure scenarios, protocol, MITRE ATT&CK |
| **P7** | SOC quantitative validation: KPI engine, AI/RAG assistant |
| **P8** | Analysis / forensics: logs, correlation, DFD/STRIDE, Grafana |

---

## 8. Contributing

1. Create a branch: `git checkout -b p<N>/<short-topic>` (e.g. `p5/soar-tests`).
2. Commit as `type(scope): message`, where `type` is one of `feat`, `fix`, `docs`, `config`, `test`, `chore`.
3. Push and open a pull request. The owner of the folder must approve it (see [`.github/CODEOWNERS`](.github/CODEOWNERS)). Fill in the [pull request template](.github/pull_request_template.md). To open a task, use the [task issue template](.github/ISSUE_TEMPLATE/task.md).

**Never commit** API keys, WireGuard private keys, passwords, raw OPNsense backups or pcap files. Pcaps go on the shared Drive, and their SHA-256 goes in `forensique/empreintes-sha256.csv`.

---

## 9. References

- NIST SP 800-207, *Zero Trust Architecture*, 2020
- [Suricata](https://docs.suricata.io/) · [OPNsense](https://docs.opnsense.org/) · [Zeek](https://docs.zeek.org/) · [WireGuard](https://www.wireguard.com/)
- [MITRE ATT&CK](https://attack.mitre.org/) · [Chroma](https://docs.trychroma.com/) · [OpenRouter](https://openrouter.ai/docs)

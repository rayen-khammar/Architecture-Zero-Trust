# Projet 6 – Architecture Zero Trust : repo plan & task split (P1 → P8)

> Source: `TP/RapportProjectReseaux.pdf` + the role deliverables in `TP/` (P1 architecture & coherence, P2, P3, P4, P5, P7, P8).
> Repo: `Architecture-Zero-Trust/` → `https://github.com/rayen-khammar/Architecture-Zero-Trust` (initialised, remote set, **no commit yet**).
> This file lives **outside** the repo on purpose (team planning document).

---

## 0. Who is who

Fill in the member for each role (the report lists the 8 members but not the P-number mapping).

| Role | Title | Member | GitHub handle |
|------|-------|--------|---------------|
| P1 | Chef de projet / Architecte sécurité | | |
| P2 | Ingénieur pare-feu (état A, OPNsense) | | |
| P3 | Ingénieur segmentation (état B, VLAN, WireGuard) | | |
| P4 | Ingénieur IDS/IPS (placement & config Suricata) | | |
| P5 | Ingénieur IDS/IPS (règles, réponse auto, quarantaine) | | |
| P6 | Validation (scénarios, protocole, MITRE) | | |
| P7 | Validation quantitative SOC + assistant IA/RAG | | |
| P8 | Analyse / Forensique (logs, Zeek, Grafana, DFD/STRIDE) | | |

Reference values that **everyone** must use (from P1/P2/P3):

| Machine | État A | État B (segment / VLAN) |
|---|---|---|
| OPNsense (+ Suricata) | `.1` in each zone | `.1` in each segment, `wg0` = 10.0.30.1 |
| Attaquant | 192.168.100.10 (WAN) | 192.168.100.10 (WAN) |
| Client externe (+ admin distant WireGuard) | 192.168.100.20 | 192.168.100.20, tunnel 10.0.30.2 |
| Serveur web | 10.0.10.10 (DMZ) | 10.0.10.10 (DMZ, VLAN 10) |
| PC employé 1 / 2 | 10.0.20.10 / .11 (LAN) | 10.0.21.10 / .11 (Employés, VLAN 21) |
| Base de données (MySQL 3306) | 10.0.20.50 (LAN) | 10.0.22.50 (Serveurs, VLAN 22) |
| Poste admin | 10.0.20.100 (LAN) | 10.0.23.100 (Admin, VLAN 23) |

Networks: WAN 192.168.100.0/24 · DMZ 10.0.10.0/24 · LAN (A) 10.0.20.0/24 · Employés 10.0.21.0/24 · Serveurs 10.0.22.0/24 · Admin 10.0.23.0/24 · WireGuard 10.0.30.0/24 (UDP 51820).

---

## 1. Repository structure

Organised **by component** (because code is shared and integrated), with every folder owned by one role (enforced via `CODEOWNERS`). Design documents live under `docs/` by role; the final report under `rapport/`.

```
Architecture-Zero-Trust/
├── README.md                      # P1 – project overview, how to reproduce the lab, links
├── CONVENTIONS.md                 # P1 – names, IPs, colours, file naming, commit rules
├── .gitignore                     # P1 – pcaps, secrets, venv, outputs
├── .gitattributes                 # P1 – LF endings for .sh/.py/.rules (scripts run on FreeBSD/Linux)
├── .github/
│   ├── CODEOWNERS                 # folder → role owner
│   ├── pull_request_template.md
│   └── ISSUE_TEMPLATE/task.md
│
├── docs/                          # design deliverables ("livrables de conception")
│   ├── 00-conventions/            # P1 – reference-noms-ip.md, glossaire.md
│   ├── 01-architecture/           # P1 – etat-A, etat-B, diagramme de composants, coherence.md
│   ├── 02-pare-feu/               # P2 – plan d'adressage A, matrice des flux A, algorithme stateful
│   ├── 03-segmentation/           # P3 – architecture ZT, matrice des flux B, WireGuard
│   ├── 04-ids-ips/                # P4 – placement, mode IPS, algorithme Suricata, contrat eve.json
│   ├── 05-reponse-auto/           # P5 – règles par attaque, séquence "attaque bloquée", SOAR design
│   ├── 06-validation/             # P6 – protocole, scénarios, séquence "flux légitime", MITRE
│   ├── 07-soc-ia/                 # P7 – KPI, protocole de mesure, module IA
│   ├── 08-forensique/             # P8 – capture, corrélation, séquence "mouvement latéral", DFD/STRIDE
│   └── pdf/                       # exported PDFs of the design deliverables (current TP/*.pdf)
│   # each docs/0X-*/ has a diagrams/ subfolder: *.drawio (source) + *.svg/*.png (export)
│
├── lab/                           # the virtual lab (P1 + P2 + P3)
│   ├── inventaire.md              # P1 – 8 VMs: OS, vCPU/RAM, NICs, bridges, IPs
│   ├── hyperviseur/               # P1 – Proxmox/GNS3: bridges/vmbr per segment, topology export
│   ├── hosts/                     # P1 – per-VM setup scripts (web server, MySQL, NTP client, tools)
│   │   ├── serveur-web/  base-de-donnees/  pc-employe/  poste-admin/  attaquant/  client-externe/
│   ├── opnsense/
│   │   ├── etat-A/                # P2 – interfaces, rules export, aliases (sanitised config.xml)
│   │   ├── etat-B/                # P3 – VLAN interfaces, rules 1–15, aliases (sanitised)
│   │   └── common/                # P2 – NTP, DNS, logging (syslog/remote) settings
│   └── wireguard/                 # P3 – wg0-server.conf.example, admin-distant.conf.example (NO keys)
│
├── suricata/                      # P4 (config) + P5 (rules)
│   ├── config/                    # P4 – vars-etat-A.yaml, vars-etat-B.yaml, categories-et-open.md, ips-netmap.md
│   ├── rules/                     # P5 – p5-local.rules (SIDs 1000001–1000017)
│   └── samples/                   # P4 – eve.json alert/flow/stats examples (anonymised)
│
├── soar/                          # P5 – automatic response (mini-SOAR) running on OPNsense
│   ├── reponse_auto.py            # stdlib only (no pip on OPNsense)
│   ├── rc.d/reponse_auto          # rc script, `daemon -r`
│   ├── config.example.json        # SID lists, whitelist, circuit breaker (5/min), API URL
│   ├── api.key.example            # template only – real key stays in /usr/local/etc/reponse_auto/
│   ├── samples/reponse.json       # example log lines (quarantaine, levee, disjoncteur…)
│   └── tests/                     # unit tests with fake eve.json lines + mocked API
│
├── scenarios/                     # P6 – executable test campaign (+ ground truth)
│   ├── nominal/                   # web, DB, DNS/NTP, SSH, WireGuard
│   ├── attaques/                  # T1–T16 scripts (nmap, hping3, hydra, curl…) – lab only
│   ├── pannes/                    # Suricata stop, SOAR stop, load tests
│   ├── run_scenario.sh            # wrapper: logs start/end timestamps → verite_terrain.csv
│   ├── catalogue-scenarios.md     # single ID scheme used by P5/P7/P8
│   └── mitre-mapping.csv          # scenario → technique (T1046, T1110, T1021…)
│
├── soc-ia/                        # P7 – KPI engine + RAG assistant
│   ├── requirements.txt           # langchain, chromadb, pydantic, …
│   ├── evaluateur_kpi.py          # deterministic: TP/FP/FN/TN, TPR, FPR, MTTD, MTTR
│   ├── indexer_kb.py              # builds the ChromaDB collection
│   ├── assistant_soc.py           # RAG pipeline, temperature 0, only confirmed TPs
│   ├── schemas.py                 # Pydantic model: technique_mitre, criticite, explication, remediation
│   ├── kb/                        # docs to index: plan d'adressage, règles OPNsense, procédure QUARANTAINE, fiches MITRE
│   ├── data/samples/              # verite_terrain.csv, eve.json, actions_soar.json (anonymised)
│   ├── outputs/                   # rapport_kpi.json, alertes_enrichies_soc.json (examples committed, runs ignored)
│   └── tests/
│
├── monitoring/                    # P8 – central log collection + Grafana
│   ├── docker-compose.yml         # e.g. Grafana + Loki + Promtail (P8 chooses the stack)
│   ├── collecte/                  # syslog/Promtail config for eve.json + reponse.json + OPNsense filterlog
│   └── grafana/
│       ├── provisioning/
│       └── dashboards/            # soc-dashboard.json
│
├── forensique/                    # P8 – evidence handling (no pcaps in git)
│   ├── capture/                   # tcpdump rotation scripts, naming: <Etat>_<scenario>_<essai>_<Cx>.pcap
│   ├── zeek/                      # local.zeek (Community ID enabled)
│   ├── wireshark/                 # display filters, profiles
│   ├── registre-essais.csv        # date, état, scénario, files, anomalies
│   ├── empreintes-sha256.csv      # hash of every capture
│   └── rapports-incident/         # TEMPLATE.md + one report per important incident
│
├── resultats/                     # P6 + P7 – final measured results (tables, graphs, raw CSV)
│   ├── etat-A/  etat-B/  comparaison/  performance/
│
└── rapport/                       # P1 – final scientific report (LaTeX/Overleaf or Markdown)
    ├── main.tex
    ├── sections/                  # one file per section, owner = section responsible
    ├── figures/
    └── references.bib
```

### `.gitignore` (essential)

```gitignore
# secrets – never commit
*.key
api.key
*private*
wg*.conf
!*.conf.example
.env

# evidence & big files (stored on the shared Drive, hashes in forensique/)
*.pcap
*.pcapng
*.pcap.gz
evidence/

# generated
soc-ia/outputs/*
!soc-ia/outputs/*.example.json
soc-ia/chroma_db/
__pycache__/
.venv/
venv/

# OS / editors
.DS_Store
Thumbs.db
.vscode/
*.drawio.bkp
```

### `.github/CODEOWNERS` (replace `@pX-handle` with real handles)

```
*                    @p1-handle
/docs/01-architecture/ /lab/inventaire.md /lab/hyperviseur/ /rapport/  @p1-handle
/docs/02-pare-feu/   /lab/opnsense/etat-A/ /lab/opnsense/common/      @p2-handle
/docs/03-segmentation/ /lab/opnsense/etat-B/ /lab/wireguard/          @p3-handle
/docs/04-ids-ips/    /suricata/config/ /suricata/samples/              @p4-handle
/docs/05-reponse-auto/ /suricata/rules/ /soar/                         @p5-handle
/docs/06-validation/ /scenarios/                                       @p6-handle
/docs/07-soc-ia/     /soc-ia/                                          @p7-handle
/docs/08-forensique/ /monitoring/ /forensique/                         @p8-handle
/resultats/                                                            @p6-handle @p7-handle
```

---

## 2. Steps to create the repo (P1 does steps 1–6, everyone does 7–8)

The folder `Architecture-Zero-Trust/` already has `.git` and `origin` → GitHub, with no commits.

**Step 1 – Create the skeleton** (Git Bash, from `RX/`):

```bash
cd Architecture-Zero-Trust
git checkout -B main

mkdir -p .github/ISSUE_TEMPLATE \
  docs/{00-conventions,pdf} \
  docs/{01-architecture,02-pare-feu,03-segmentation,04-ids-ips,05-reponse-auto,06-validation,07-soc-ia,08-forensique}/diagrams \
  lab/{hyperviseur,wireguard} \
  lab/hosts/{serveur-web,base-de-donnees,pc-employe,poste-admin,attaquant,client-externe} \
  lab/opnsense/{etat-A,etat-B,common} \
  suricata/{config,rules,samples} \
  soar/{rc.d,samples,tests} \
  scenarios/{nominal,attaques,pannes} \
  soc-ia/{kb,data/samples,outputs,tests} \
  monitoring/{collecte,grafana/provisioning,grafana/dashboards} \
  forensique/{capture,zeek,wireshark,rapports-incident} \
  resultats/{etat-A,etat-B,comparaison,performance} \
  rapport/{sections,figures}

# keep empty folders in git
find . -type d -empty -not -path "./.git/*" -exec touch {}/.gitkeep \;
```

**Step 2 – Add the root files**: `README.md`, `CONVENTIONS.md`, `.gitignore`, `.gitattributes` (`* text=auto eol=lf` + `*.pdf binary`, `*.png binary`), `.github/CODEOWNERS`, `.github/pull_request_template.md`.

**Step 3 – Import what already exists** (from `../TP/`):

```bash
cp ../TP/P5_fichiers/p5-local.rules suricata/rules/
cp ../TP/P5_fichiers/reponse_auto.py soar/
cp ../TP/*.pdf "../TP/Project 6.png" docs/pdf/
```

> Before committing `reponse_auto.py`, check it contains **no API key/secret** (it must read them from `/usr/local/etc/reponse_auto/api.key`).

**Step 4 – First commit and push**

```bash
git add .
git commit -m "chore: initial repo structure and existing P5 deliverables"
git push -u origin main
```

**Step 5 – GitHub settings** (repo owner):
- Settings → Collaborators: invite the 7 other members (Write access).
- Settings → Branches: protect `main` → require a pull request + 1 approval (CODEOWNERS review), no force-push.
- Labels: `P1` … `P8`, `docs`, `lab`, `code`, `test`, `coherence`, `bloquant`.
- Projects: create a board (To do / In progress / Review / Done) and create one issue per task from section 3 below, labelled with its owner.

**Step 6 – Conventions** (in `CONVENTIONS.md`): machine names & IPs exactly as in the table of section 0; diagrams in draw.io, source `.drawio` committed next to the `.svg`; capture naming `<A|B>_<scenario>_<NN>_<C1..C6>.pcap`; scenario IDs from `scenarios/catalogue-scenarios.md`; timestamps ISO-8601 with timezone (`2026-11-30T14:00:02.987+01:00`).

**Step 7 – Workflow for everyone**

```bash
git clone https://github.com/rayen-khammar/Architecture-Zero-Trust.git
git checkout -b p5/soar-tests          # branch name: p<N>/<short-topic>
# ... work ...
git add <files> && git commit -m "feat(soar): add unit tests for whitelist"
git push -u origin p5/soar-tests       # then open a PR → reviewed by CODEOWNER + P1
```

Commit style: `type(scope): message` with `type` ∈ `feat, fix, docs, config, test, chore` and `scope` = folder (`opnsense`, `suricata`, `soar`, `soc-ia`, `rapport`…).

**Step 8 – Rules that never change**
- No secrets in git: OPNsense API keys, WireGuard private keys, passwords. Commit only `*.example` files and sanitised `config.xml` exports.
- No pcaps in git → shared Drive; only their SHA-256 goes in `forensique/empreintes-sha256.csv`.
- Every attack runs only in the isolated lab.
- Any change to an IP, name or flow → update `docs/00-conventions/` **first**, then the rest (P1 reviews).

---

## 3. Tasks per role

Each role has: **report sections to write**, **repo deliverables**, **dependencies**, **done when**. Order of start: **P1, P2, P3 first** (everyone depends on the addressing plan and the flow matrices), then P4/P5, then P6, then P7/P8.

### P1 – Chef de projet / Architecte sécurité

Report sections: **1** Introduction · **4.1** Environnement virtualisé (with P2, P3) · **6** Extensions vs cahier des charges · **9** Limites et menaces à la validité (with P4, P6, P7, P8) · **10** Conclusion · **Références** (centralise everyone's).

Tasks:
- [ ] Create the repo (section 2, steps 1–6), invite members, set CODEOWNERS and branch protection, create the issues/board.
- [ ] `CONVENTIONS.md` + `docs/00-conventions/reference-noms-ip.md` (table of section 0).
- [ ] `docs/01-architecture/`: diagrams état A, état B, global component diagram (already designed – export to draw.io + svg), `coherence.md` (the 8 coherence points + decisions).
- [ ] `lab/inventaire.md` + `lab/hyperviseur/`: Proxmox or GNS3, one bridge per segment, 8 VMs, resources, how to reproduce. Decide where the P7 LLM runs (outside the 8 VMs).
- [ ] `lab/hosts/*`: base setup of each VM (web server on 10.0.10.10, MySQL on DB, NTP pointing to the OPNsense `.1`, attack tools on Attaquant).
- [ ] Track and close the coherence decisions (section 4 below) with the roles concerned.
- [ ] Mid-project 30-min meeting: check names/IPs/components are identical in all diagrams.
- [ ] Section 6: table "demandé par le sujet" vs "ajout" (SOAR, Grafana, IA/RAG, WireGuard, MITRE) and collect one proof per addition from its owner.
- [ ] Assemble `rapport/` in the plan order, check figures/tables/references, produce the final PDF.

Done when: every report section is filled with validated content, every cross-reference (names, IPs, flows, components) passes the 6 coherence checks.

### P2 – Ingénieur pare-feu (état A)

Report sections: **2.1** Architecture périmétrique & filtrage stateful · **3.1** Architecture initiale (état A) · **3.3** Inventaire & plan d'adressage (with P3) · **3.4** Matrice des flux – état initial · **4.2** Configuration d'OPNsense.

Tasks:
- [ ] `docs/02-pare-feu/plan-adressage.md` (final, A + reserved B ranges) – **first deliverable, team depends on it**.
- [ ] `docs/02-pare-feu/matrice-flux-A.md`: source, destination, protocol, port, direction, justification; default deny. **Add "LAN → pare-feu : DNS 53, NTP 123"** (coherence point 6).
- [ ] `docs/02-pare-feu/algorithme-stateful.md`: pseudo-code + activity diagram (state table → rules top-down → default deny).
- [ ] Install/configure OPNsense état A: interfaces WAN/DMZ/LAN, aliases, stateful rules, logging on deny, NTP server, DNS. Export to `lab/opnsense/etat-A/` (sanitised) + screenshots.
- [ ] `lab/opnsense/common/`: NTP (OPNsense = single time source), remote syslog towards P8's collector.
- [ ] Provide P8 with capture points and disk space (P8 dependency).
- [ ] Write 2.1 with references (limits of perimeter filtering vs lateral movement).

Done when: état A is running, matrix = configured rules (screenshots), PC employé 2 → DB works in A (the known flaw), documented.

### P3 – Ingénieur segmentation (état B, Zero Trust, WireGuard)

Report sections: **2.2** Zero Trust & moindre privilège · **3.2** Architecture cible (état B) · **3.3** (with P2) · **3.4** Matrice des flux – état cible · **4.4** Administration distante par WireGuard.

Tasks:
- [ ] `docs/03-segmentation/`: Zero Trust architecture (VLAN 10/21/22/23 + wg0), updated addressing plan, logical & physical diagrams.
- [ ] `matrice-flux-B.md`: rules 1–15 (alias-based, one machine + one port), explicit logged denies 10–14, default deny 15. **Fix rule 13: "la BD n'initie rien, sauf NTP vers le pare-feu"** (coherence point 1). **Reword principle to "entre segments, rien ne passe sans règle"** and document the PC1↔PC2 same-segment limit (point 2).
- [ ] Configure OPNsense état B: VLAN interfaces (or one virtual network per segment), aliases, rules 1–15. Export to `lab/opnsense/etat-B/` (sanitised) + screenshots.
- [ ] WireGuard: wg0 10.0.30.1/24, UDP 51820 on WAN, peer 10.0.30.2/32 on Client externe (point 5), split tunnel AllowedIPs 10.0.10.10/32, 10.0.22.50/32; rules 8 & 9. Commit only `*.conf.example`. Proof of connection (`wg show` with keys masked).
- [ ] Run the 9 segmentation validation tests of the P3 doc with P6 (PC2→DB blocked & logged, admin via WG → DB SSH allowed, SSH from WAN without tunnel blocked…).

Done when: état B running, every flow in the matrix is verified allowed/blocked with logs, WireGuard proof captured, no private key in git.

### P4 – Ingénieur IDS/IPS (placement & configuration Suricata)

Report sections: **2.3** IDS/IPS & inspection réseau · **4.3** Déploiement de Suricata · contributes to **7.4** (pannes) and **8.3** (performance) · input to **9**.

Tasks:
- [ ] `docs/04-ids-ips/`: placement (inside OPNsense, all interfaces + wg0), IPS mode via netmap (drop only on high-confidence SIDs), Suricata algorithm (pseudo-code + activity diagram), `eve.json` output contract.
- [ ] Configure Suricata on OPNsense: ET Open categories scan/dos/web_server/exploit/policy, variables for A and B (`suricata/config/vars-etat-A.yaml`, `vars-etat-B.yaml`: HOME_NET, HTTP_SERVERS, SQL_SERVERS, EMP_NET, SRV_NET, ADM_NET, WG_NET), disable NIC offloading (CRC/TSO/LRO).
- [ ] eve.json: types alert/flow/tls/stats, **Community ID on** (for P8), JA3 (JA4 if available), NTP clock.
- [ ] Fallback documented: if netmap fails → IDS mode, blocking by P5's SOAR.
- [ ] `suricata/samples/`: real anonymised alert, flow and stats events.
- [ ] Decide with P5 the final IDS/IPS mode per rule (coherence point 7).
- [ ] With P6: Suricata failure scenario (fail-open), verify a hung Suricata doesn't block traffic; supervision = no `stats` event for > 30 s.
- [ ] With P7: measure RTT/throughput/CPU/RAM with and without IPS.

Done when: Suricata inspects all interfaces in A and B, sample alerts produced for each scenario, failure behaviour verified.

### P5 – Ingénieur IDS/IPS (règles, réponse automatique, quarantaine)

Report sections: **4.5** Quarantaine & réponse automatisée · contributes to **7.4** (pannes).

Tasks:
- [x] `suricata/rules/p5-local.rules` (SIDs 1000001–1000018, `priority:1` for quarantine-eligible), loaded next to ET Open; variants for état A (EMP_NET/SRV_NET/ADM_NET values).
- [x] `docs/05-reponse-auto/`: attack → rule → action → response (Q/N) → MITRE table; sequence diagram "attaque détectée et bloquée"; decision flowchart of the script.
- [x] OPNsense: alias `QUARANTAINE` (External/advanced), floating rules 0a/0b (src & dst QUARANTAINE, quick, logged, before all rules), API user `reponse-auto` with minimal privileges.
- [x] `soar/reponse_auto.py` (stdlib only): tail eve.json (rotation-safe), filters (SID lists, whitelist, circuit breaker 5/min), `alias_util/add` + `query_states`/`del_state` (exact match; `kill_states` unusable on 26.7), persistent state `/var/db/reponse_auto/quarantaines.json`, `--liberer <ip>`, heartbeat.
- [x] Log every decision in `/var/log/reponse_auto/reponse.json` (+ syslog local5) with **t_alerte, t_lue, t_blocage, mttr_ms** (coherence point 8) → this is P7's `actions_soar.json`.
- [x] `soar/rc.d/reponse_auto` with `daemon -r`; `soar/config.example.json`; `soar/tests/` (fake eve lines, mocked API).
- [x] Whitelist: firewall `.1`s + 192.168.100.1, 10.0.10.10, 10.0.22.50, 10.0.23.100, 10.0.30.2, 192.168.100.20. No quarantine on SID 1000002 (spoofable).
- [x] Run tests T1–T16 with P6, export evidence (log lines, alias content, failed curl after quarantine).

Done when: each attack scenario triggers the expected alert/drop/quarantine, MTTR logged per event, script survives restart/rotation/API failure.

### P6 – Validation (scénarios, protocole, MITRE)

Report sections: **7.1** Conditions expérimentales · **7.2** Scénarios nominaux · **7.3** Activité malveillante contrôlée · **7.4** Pannes & dégradation (with P4, P5) · **8.2** Comparaison états A et B (with P2, P3).

Tasks:
- [ ] `scenarios/catalogue-scenarios.md`: **one single ID scheme** for all roles (today P5 uses T1–T16 and P7 uses A1/A3/A4 → unify and keep a mapping).
- [ ] `docs/06-validation/`: common protocol (resources, versions, NTP sync, number of repetitions, A vs B comparison conditions), table of test conditions, sequence diagram "flux légitime".
- [ ] `scenarios/nominal/`: web, DB, DNS/NTP, SSH, WireGuard – source, destination, expected result, proof collected.
- [ ] `scenarios/attaques/`: recon (nmap -sS/-sN/-sX/-sn), SSH & web brute force, SQLi, path traversal, SYN flood, lateral movement – tools, parameters, expected result. Lab only.
- [ ] `scenarios/pannes/`: Suricata stop, SOAR stop, load tests.
- [ ] `scenarios/run_scenario.sh`: writes each run to `verite_terrain.csv` (timestamp, src IP, dst IP, port, scenario, légitime/malveillant) – the ground truth for P7 & P8.
- [ ] `scenarios/mitre-mapping.csv` (T1595.001, T1046, T1110, T1190, T1021/T1021.004, T1018, T1498, T1071, T1041, T1133).
- [ ] Execute the full campaign on état A and état B (enough legitimate traffic so FPR is meaningful), store results in `resultats/etat-A|etat-B/`.
- [ ] Section 8.2: comparative table (allowed/denied flows, lateral movement detection, blocking) and explanation of differences.

Done when: every scenario has been run in A and B with timestamps in the ground truth and evidence stored, and the A/B table is complete.

### P7 – Validation quantitative SOC + assistant d'investigation IA

Report sections: **5.1 → 5.10** (whole module) · **7.5** Indicateurs & méthode de calcul · **8.1** Résultats de détection & blocage (with P6) · **8.3** Performance & disponibilité (with P4) · **8.4** Évaluation de l'assistant IA.

Tasks:
- [ ] `docs/07-soc-ia/`: KPI definitions & formulas (TP/FP/FN/TN, TPR, FPR, MTTD, MTTR, latency, load, availability), 3-phase protocol, two-stage component diagram (inputs → KPI engine → rapport JSON → TP filter → ChromaDB → LLM → Pydantic output), investigation sequence diagram.
- [ ] Input formats with anonymised examples: `verite_terrain.csv` (from P6), `eve.json` (P8's central copy), `actions_soar.json` (P5's `reponse.json`); timestamp format documented.
- [ ] `soc-ia/evaluateur_kpi.py`: correlation rules (scenario, IPs, port, time window, SID), TP/FP/FN/TN classification, excluded events & missing-timestamp conventions, output `rapport_kpi.json`; forwards **only confirmed TPs** to the assistant.
- [ ] `soc-ia/indexer_kb.py` + `soc-ia/kb/`: addressing plan, OPNsense least-privilege rules, QUARANTAINE procedure, MITRE remediation sheets; chunking, metadata, retrieval strategy. **Check the IP ranges against the final plan before indexing.**
- [ ] `soc-ia/assistant_soc.py`: LangChain + ChromaDB + local model, temperature 0; `schemas.py` (Pydantic: `technique_mitre`, `criticite`, `explication`, `remediation` + context used) → `alertes_enrichies_soc.json`.
- [ ] Decide the LLM (report says `nvidia/nemotron-3.5-lightning`, P7 design says Llama 3 / Mistral) and the machine it runs on (with P1). Document access mode and parameters.
- [ ] Fix the KPI consistency: with 2 TP, TPR = 66.67 % implies 1 FN → document it; document TNs for FPR; add more legitimate scenarios than A3.
- [ ] Final run: insert real values in 5.9 / 8.1, commit `rapport_kpi.json` example, graphs in `resultats/`.
- [ ] 8.4: evaluate assistant outputs vs reference (MITRE accuracy, explanation quality, errors). 5.10: limits + full reproduction instructions (versions, commands, files).

Done when: KPIs are computed by the script only (never by the LLM), denominators are consistent, the pipeline is reproducible from the README.

### P8 – Analyse / Forensique (logs, Zeek, Grafana, DFD/STRIDE)

Report sections: **4.6** Journalisation & supervision · input to **8.1/8.2** and **9**.

Tasks:
- [ ] `docs/08-forensique/`: capture architecture (C1 WAN, C2–C5 segments, C6 mirror for Zeek/Wireshark, wg0, local captures on web & DB; état A: capture on the LAN bridge because lateral traffic bypasses OPNsense), sequence diagram "mouvement latéral" before/after, DFD + STRIDE analysis.
- [ ] `monitoring/`: central collection of eve.json, `reponse.json`, OPNsense filterlog (keep the **central copy that P7 reads**, coherence point 3); Grafana dashboard (alerts, blocks, quarantines, KPIs, Suricata health = no `stats` > 30 s) in `grafana/dashboards/`.
- [ ] `forensique/zeek/local.zeek` with Community ID; `forensique/wireshark/` filters.
- [ ] `forensique/capture/`: rotating capture scripts, naming `B_nmap_03_C2.pcap`, reference capture of normal traffic, SHA-256 of each file → `empreintes-sha256.csv`, `registre-essais.csv`.
- [ ] Correlation method in 5 steps (eve.json alert → Zeek conn.log via Community ID or 5-tuple + window → Wireshark → qualification TP/FP/missed → timeline) and give verified evidence to P7.
- [ ] `forensique/rapports-incident/TEMPLATE.md` + full reports for the key incidents (nmap scan état B, lateral movement A vs B, …).
- [ ] Screenshots of dashboard and logging diagram for 4.6.

Done when: every alert of the campaign can be traced to packets, evidence is hashed and registered, dashboard shows live data during the demo.

---

## 4. Cross-role coherence items (from P1's coherence review)

| # | Point | Decision proposed by P1 | Owners | Status |
|---|---|---|---|---|
| 1 | NTP & synchronised clocks | OPNsense is the single time source; rule 13 → "BD n'initie rien sauf NTP" | P3, P7 | ☐ |
| 2 | PC employé 1 & 2 in the same segment | Keep one Employés segment; document the limit; add test PC2 → PC1 | P3, P6 | ☐ |
| 3 | Who reads eve.json | SOAR reads live; P8 keeps central copy; P7 reads P8's copy | P5, P7, P8 | ☐ |
| 4 | Suricata separate box or inside OPNsense | Inside OPNsense on architecture diagrams | P7 | ☐ |
| 5 | Remote admin simulated where | On Client externe (10.0.30.2), keeps 8 VMs | P3, P6 | ☐ |
| 6 | État A without DNS/NTP | Add "LAN → pare-feu : DNS 53, NTP 123" to matrix A | P2 | ☐ |
| 7 | IDS or IPS mode | IPS, drop on 5 high-confidence SIDs, rest alert | P4, P5 | ☐ |
| 8 | MTTR measurement | SOAR logs t_alerte / t_blocage on same clock | P5, P7 | ☑ (P5 side: median 481 ms, `resultats/etat-B/P5/`) |
| 9 | Scenario IDs (T1–T16 vs A1/A3/A4) | Single catalogue in `scenarios/` | P6, P5, P7 | ☐ |
| 10 | LLM choice & host | Pick one model, run it outside the 8 lab VMs | P7, P1 | ☐ |

---

## 5. Order of work (dependencies)

```
P2 plan d'adressage ──► P3 segmentation ──► P1 lab inventory / VMs
        │                     │
        ▼                     ▼
   OPNsense état A       OPNsense état B + WireGuard
        └──────────┬──────────┘
                   ▼
        P4 Suricata (A & B) ──► P5 rules + SOAR + quarantine
                   │                     │
                   ▼                     ▼
        P8 log collection / captures / Grafana
                   │
                   ▼
        P6 scenario campaign (A then B) → verite_terrain.csv
                   │
                   ▼
        P7 evaluateur_kpi.py → rapport_kpi.json → assistant_soc.py
                   │
                   ▼
        P6/P7/P8 results (section 8) ──► P1 final report assembly
```

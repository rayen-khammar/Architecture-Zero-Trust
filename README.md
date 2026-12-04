# Projet 6 – Architecture Zero Trust et défense réseau

INSAT – Université de Carthage · Génie logiciel · Année universitaire 2026–2027

Evolution of a network defence from a classic perimeter model (**état A**: WAN / DMZ / LAN + stateful firewall) to a **Zero Trust** architecture (**état B**: micro-segmentation, least privilege, IDS/IPS inspection, WireGuard admin access), with an automated response chain (quarantine via the OPNsense API) and a SOC assistant based on RAG.

**Stack:** OPNsense · Suricata (IPS) · WireGuard · Zeek / Wireshark · Grafana · Python · LangChain · ChromaDB · Pydantic

> All attacks are run **only** inside the isolated lab.

## Topology

| Machine | État A | État B |
|---|---|---|
| OPNsense (+ Suricata) | `.1` in each zone | `.1` in each segment, `wg0` 10.0.30.1 |
| Attaquant | 192.168.100.10 (WAN) | 192.168.100.10 (WAN) |
| Client externe / admin distant | 192.168.100.20 | 192.168.100.20, tunnel 10.0.30.2 |
| Serveur web | 10.0.10.10 (DMZ) | 10.0.10.10 (DMZ, VLAN 10) |
| PC employé 1 / 2 | 10.0.20.10 / .11 (LAN) | 10.0.21.10 / .11 (Employés, VLAN 21) |
| Base de données | 10.0.20.50 (LAN) | 10.0.22.50 (Serveurs, VLAN 22) |
| Poste admin | 10.0.20.100 (LAN) | 10.0.23.100 (Admin, VLAN 23) |

Full conventions: [`CONVENTIONS.md`](CONVENTIONS.md).
## How to set up the Zero Trust architecture?

The step-by-step guide to deploying **état B** (VLAN micro-segmentation, least-privilege rules, Suricata in IPS mode, WireGuard admin access) is in:

➡️ **[lab/README STATE B.md](lab/README%20STATE%20B.md)**

Start from a working **état A** (perimeter WAN / DMZ / LAN), then follow the guide to migrate to état B. The addressing plan is in the [Topology](#topology) table above and in [`CONVENTIONS.md`](CONVENTIONS.md).

## Repository layout

| Folder | Content | Owner |
|---|---|---|
| `docs/` | Design deliverables per role (`0X-*/`, diagrams as `.drawio` + `.svg`) | P1–P8 |
| `lab/` | Hypervisor, VM setup, OPNsense configs (état A / B), WireGuard templates | P1, P2, P3 |
| `suricata/` | Suricata configuration, local rules, eve.json samples, P4 tools (config check, eve.json contract, health, perf) | P4, P5 |
| `soar/` | Automatic response / quarantine script (`reponse_auto.py`) | P5 |
| `scenarios/` | Nominal, attack and failure scenarios + ground truth | P6 |
| `soc-ia/` | KPI engine (`evaluateur_kpi.py`) and RAG SOC assistant (`assistant_soc.py`) | P7 |
| `monitoring/` | Central log collection and Grafana dashboards | P8 |
| `forensique/` | Capture scripts, Zeek, Wireshark filters, evidence registry, incident reports | P8 |
| `resultats/` | Measured results (état A, état B, comparison, performance) | P6, P7 |
| `rapport/` | Final scientific report | P1 |

## Roles

| Role | Responsibility |
|---|---|
| P1 | Project lead / security architect – global architecture, coherence, integration, report |
| P2 | Firewall – addressing plan, état A, stateful rules, OPNsense |
| P3 | Segmentation – VLANs, Zero Trust état B, target flow matrix, WireGuard |
| P4 | IDS/IPS – Suricata placement, mode and configuration |
| P5 | IDS/IPS – detection rules, automatic response, quarantine |
| P6 | Validation – nominal / attack / failure scenarios, protocol, MITRE ATT&CK |
| P7 | SOC quantitative validation – KPI engine, AI/RAG assistant |
| P8 | Analysis / forensics – logs, correlation, DFD/STRIDE, Grafana |

## Contributing

1. `git checkout -b p<N>/<short-topic>` (e.g. `p5/soar-tests`)
2. Commit with `type(scope): message` — types: `feat`, `fix`, `docs`, `config`, `test`, `chore`
3. Push and open a pull request; it needs the approval of the folder's owner (see `.github/CODEOWNERS`).

**Never commit:** API keys, WireGuard private keys, passwords, raw OPNsense backups, pcap files (they go on the shared Drive; their SHA-256 goes in `forensique/empreintes-sha256.csv`).

## References

- NIST SP 800-207, *Zero Trust Architecture*, 2020
- [Suricata](https://docs.suricata.io/) · [OPNsense](https://docs.opnsense.org/) · [Zeek](https://docs.zeek.org/) · [WireGuard](https://www.wireguard.com/)
- [MITRE ATT&CK](https://attack.mitre.org/) · [LangChain](https://python.langchain.com/docs/) · [Chroma](https://docs.trychroma.com/)

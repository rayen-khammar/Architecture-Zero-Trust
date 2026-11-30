# Conventions

Any change to a name, IP or flow is made **here first** (PR reviewed by P1), then propagated to diagrams, configs and code.

## 1. Machine names and addresses

The firewall always takes `.1` in each zone / segment. Servers and firewall use static IPs; PCs may use DHCP from OPNsense in the same range.

| Machine | État A (zone – IP) | État B (segment / VLAN – IP) |
|---|---|---|
| Pare-feu OPNsense | all zones – `.1` | all segments – `.1`; `wg0` 10.0.30.1 |
| Attaquant | WAN – 192.168.100.10 | WAN – 192.168.100.10 |
| Client externe | WAN – 192.168.100.20 | WAN – 192.168.100.20 |
| Admin distant (WireGuard client, on Client externe) | – | Tunnel – 10.0.30.2 |
| Serveur web | DMZ – 10.0.10.10 | DMZ / VLAN 10 – 10.0.10.10 |
| PC employé 1 | LAN – 10.0.20.10 | Employés / VLAN 21 – 10.0.21.10 |
| PC employé 2 | LAN – 10.0.20.11 | Employés / VLAN 21 – 10.0.21.11 |
| Base de données | LAN – 10.0.20.50 | Serveurs / VLAN 22 – 10.0.22.50 |
| Poste admin | LAN – 10.0.20.100 | Admin / VLAN 23 – 10.0.23.100 |

## 2. Networks

| Network | CIDR | État |
|---|---|---|
| WAN | 192.168.100.0/24 | A, B |
| DMZ (VLAN 10) | 10.0.10.0/24 | A, B |
| LAN | 10.0.20.0/24 | A only |
| Employés (VLAN 21) | 10.0.21.0/24 | B |
| Serveurs (VLAN 22) | 10.0.22.0/24 | B |
| Admin (VLAN 23) | 10.0.23.0/24 | B |
| WireGuard `wg0` | 10.0.30.0/24, UDP 51820 | B |

Time source: OPNsense (NTP, UDP 123) for every machine.

## 3. Component names

Use exactly these names in every diagram: Moteur de règles · Table d'états · Suricata · Règles Suricata · Réponse automatique · API OPNsense · WireGuard · Collecte centralisée des logs · Dashboard Grafana · Scénarios et Attaquant · Évaluation · Assistant SOC.

## 4. Files and naming

| Item | Convention |
|---|---|
| Diagrams | draw.io: commit `name.drawio` (source) + `name.svg` (export) in `docs/0X-*/diagrams/` |
| Captures | `<A\|B>_<scenario>_<NN>_<C1..C6>.pcap` (e.g. `B_nmap_03_C2.pcap`) – Drive only |
| Scenario IDs | defined once in `scenarios/catalogue-scenarios.md` |
| Timestamps | ISO 8601 with timezone, ms precision: `2026-11-30T14:00:02.987+01:00` |
| Suricata local SIDs | 1000001–1000999 |
| Config exports | `*.sanitized.xml` (secrets removed) |
| Secret templates | `*.example` |

## 5. Git

- Branch: `p<N>/<short-topic>`
- Commit: `type(scope): message` — types `feat`, `fix`, `docs`, `config`, `test`, `chore`; scope = folder (`opnsense`, `suricata`, `soar`, `soc-ia`, `rapport`, …)
- No direct push to `main`: pull request + approval of the folder owner.

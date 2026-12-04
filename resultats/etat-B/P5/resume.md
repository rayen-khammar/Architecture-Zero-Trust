| Test | Attendu | SID | Suricata | Décision(s) | MTTR (ms) | États coupés | Alias pendant | Alias après levée |
|---|---|---|---|---|---|---|---|---|
| a1_scan | quarantaine (1000001, drop) | 1000001 | blocked | quarantaine | 454.4 | 3 | 192.168.100.10 |  |
| a6_sqli | quarantaine (1000008, drop) | 1000008 | blocked | quarantaine | 654.0 | 6 | 192.168.100.10 |  |
| a6_traversee | quarantaine (1000009, drop) | 1000009 | blocked | quarantaine | 481.2 | 4 | 192.168.100.10 |  |
| a6_login | quarantaine (1000007) | 1000007 | allowed | quarantaine | 772.0 | 26 | 192.168.100.10 |  |
| a5_ssh | quarantaine (1000006) | 1000006 | allowed | quarantaine | 420.1 | 2 | 192.168.100.10 |  |
| a4_lateral | quarantaine interne sans levee auto (1000003) | 1000003 | allowed | quarantaine | 388.9 | 1 | 10.0.21.11 |  |
| liste_blanche | drop Suricata, PAS de quarantaine | 1000008 | blocked | ignore_liste_blanche |  |  |  |  |
| etats | quarantaine + connexion ouverte coupee | 1000008 | blocked | quarantaine | 571.8 | 7 | 192.168.100.10 |  |
| dns_tunnel | notification seule (1000018) | 1000018 | allowed | notification |  |  |  |  |
| redemarrage | kill -9 : relance + quarantaine reappliquee | 1000001 | blocked | demarrage,quarantaine | 535.9 | 2 | 192.168.100.10 |  |
| rotation | quarantaine apres rotation d'eve.json | 1000008 | blocked | quarantaine | 524.6 | 3 | 192.168.100.10 |  |
| panne_api | echec_api puis quarantaine | 1000008 | blocked | echec_api,quarantaine | 468.4 | 5 | 192.168.100.10 |  |
| reboot | service au demarrage + quarantaine reappliquee | 1000003 | allowed | demarrage,quarantaine | 457.0 | 4 | 10.0.21.11 | 10.0.21.11 |

MTTR sur 11 quarantaines : médiane 481 ms, min 389 ms, max 772 ms, moyenne 521 ms.

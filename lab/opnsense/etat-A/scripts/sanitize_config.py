"""Produit une copie "sanitized" d'un config.xml OPNsense (convention du depot : *.sanitized.xml).

Remplace le contenu des balises sensibles par REDACTED, sans toucher au reste du fichier :
hash du mot de passe, cles privees, cles SSH autorisees, graines OTP, secrets d'API, PSK.

Usage : python sanitize_config.py <config.xml> <sortie.sanitized.xml>
"""
import re
import sys

SENSIBLES = ("password", "prv", "authorizedkeys", "otp_seed", "secret", "key", "psk",
             "privkey", "pre-shared-key", "httpdPassword", "ldap_bindpw", "radius_secret")

src, out = sys.argv[1], sys.argv[2]
xml = open(src, encoding="utf-8").read()
total = 0
for tag in SENSIBLES:
    motif = re.compile(r"(<%s(?:\s[^>]*)?>)([^<]+)(</%s>)" % (re.escape(tag), re.escape(tag)))
    xml, n = motif.subn(r"\1REDACTED\3", xml)
    total += n
    if n:
        print(f"  <{tag}> : {n} valeur(s) masquee(s)")

# Garde-fous : rien de ce qui ressemble a une cle privee ou a un hash ne doit rester
for indice in ("LS0tLS1CRUdJTiBQUklWQVRF", "PRIVATE KEY", "$2y$", "$6$"):
    if indice in xml:
        sys.exit(f"ERREUR : '{indice}' encore present, fichier non ecrit")
open(out, "w", encoding="utf-8", newline="\n").write(xml)
print(f"{total} valeur(s) masquee(s) -> {out}")

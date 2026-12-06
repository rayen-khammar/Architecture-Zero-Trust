"""Build the "etat A" OPNsense config.xml from the original backup.

Usage: python build_config.py backup/config_before.xml backup/config_etatA_candidate.xml [epoch]
"""
import copy
import sys
import time
import uuid
import xml.etree.ElementTree as ET

SRC, DST = sys.argv[1], sys.argv[2]
tree = ET.parse(SRC)
root = tree.getroot()


def set_text(parent, tag, text):
    el = parent.find(tag)
    if el is None:
        el = ET.SubElement(parent, tag)
    el.text = text
    return el


def remove_all(parent, tag):
    for el in parent.findall(tag):
        parent.remove(el)


# --- Initial wizard: configuration is done by hand, do not redirect the GUI to the wizard
remove_all(root, "trigger_initial_wizard")

# --- System
system = root.find("system")
set_text(system, "hostname", "fw-etatA")
set_text(system, "domain", "lab.local")
set_text(system, "timezone", "Africa/Tunis")

# --- Interfaces
ifaces = root.find("interfaces")


def static_iface(name, device, ip, subnet, descr=None):
    node = ifaces.find(name)
    if node is None:
        node = ET.SubElement(ifaces, name)
    for child in list(node):
        node.remove(child)
    values = [("if", device)]
    if descr:
        values.append(("descr", descr))
    values += [
        ("enable", "1"),
        ("ipaddr", ip),
        ("subnet", subnet),
        ("gateway", ""),      # no upstream gateway
        ("ipaddrv6", ""),
        ("subnetv6", ""),
        ("gatewayv6", ""),
    ]
    for tag, val in values:
        ET.SubElement(node, tag).text = val
    # blockpriv / blockbogons are intentionally NOT present (= turned off)


static_iface("wan", "em0", "192.168.100.1", "24")
static_iface("opt1", "em2", "10.0.10.1", "24", descr="DMZ")
lan = ifaces.find("lan")
assert lan.findtext("if") == "em1" and lan.findtext("ipaddr") == "10.0.20.1" and lan.findtext("subnet") == "24"

# --- No DHCP server: dnsmasq (default DHCP/DNS service in 26.x) disabled, Kea already disabled
set_text(root.find("dnsmasq"), "enable", "0")
for kea in ("dhcp4", "dhcp6"):
    assert root.find(f"OPNsense/Kea/{kea}/general/enabled").text == "0"

# --- Unbound DNS: listen on LAN (loopback is always added by OPNsense)
unbound = root.find("OPNsense/unboundplus/general")
set_text(unbound, "enabled", "1")
set_text(unbound, "active_interface", "lan")

# --- NTP server: listen on LAN only (loopback is always added by OPNsense)
set_text(root.find("ntpd"), "interface", "lan")

# --- Aliases
aliases = root.find("OPNsense/Firewall/Alias/aliases")
ALIASES = [
    ("WEB_SERVER", "host", "10.0.10.10", "Serveur web en DMZ"),
    ("DB_SERVER", "host", "10.0.20.50", "Serveur de base de donnees (LAN)"),
    ("ADMIN_PC", "host", "10.0.20.100", "Poste d'administration (PC hote)"),
    ("PORTS_WEB", "port", "80\n443", "Ports web HTTP (80) et HTTPS (443)"),
]
for name, atype, content, descr in ALIASES:
    a = ET.SubElement(aliases, "alias", {"uuid": str(uuid.uuid4())})
    for tag, val in [
        ("enabled", "1"), ("name", name), ("type", atype), ("path_expression", ""),
        ("proto", ""), ("interface", ""), ("counters", "0"), ("updatefreq", ""),
        ("content", content), ("password", ""), ("username", ""), ("authtype", ""),
        ("expire", ""), ("categories", ""), ("description", descr),
    ]:
        ET.SubElement(a, tag).text = val

# --- Firewall rules (MVC model = Firewall > Rules pages)
rules = root.find("OPNsense/Firewall/Filter/rules")
template = copy.deepcopy(rules.find("rule"))
for r in list(rules):  # removes "Default allow LAN to any" IPv4 + IPv6
    rules.remove(r)

# (interface, sequence, action, ipprotocol, protocol, src, dst, dst_port, description)
RULES = [
    ("wan", 10, "pass", "inet", "TCP", "any", "WEB_SERVER", "PORTS_WEB",
     "WAN: autoriser HTTP/HTTPS (PORTS_WEB) depuis Internet vers WEB_SERVER en DMZ"),
    ("wan", 20, "block", "inet46", "any", "any", "any", "",
     "WAN: bloquer et journaliser tout le reste (refus par defaut)"),
    ("lan", 110, "pass", "inet", "TCP", "lan", "wan", "PORTS_WEB",
     "LAN: autoriser HTTP/HTTPS (PORTS_WEB) du reseau LAN vers le reseau WAN"),
    ("lan", 120, "pass", "inet", "UDP", "lan", "(self)", "53",
     "LAN: autoriser DNS (UDP 53) vers le pare-feu (Unbound)"),
    ("lan", 130, "pass", "inet", "UDP", "lan", "(self)", "123",
     "LAN: autoriser NTP (UDP 123) vers le pare-feu (ntpd)"),
    ("lan", 140, "pass", "inet", "TCP", "ADMIN_PC", "WEB_SERVER", "22",
     "LAN: autoriser SSH (TCP 22) de ADMIN_PC vers WEB_SERVER (administration)"),
    ("lan", 150, "block", "inet46", "any", "any", "any", "",
     "LAN: bloquer et journaliser tout le reste (refus par defaut)"),
    ("opt1", 210, "pass", "inet", "TCP", "WEB_SERVER", "DB_SERVER", "3306",
     "DMZ: autoriser MySQL (TCP 3306) de WEB_SERVER vers DB_SERVER"),
    ("opt1", 220, "block", "inet46", "any", "any", "any", "",
     "DMZ: bloquer et journaliser tout le reste (refus par defaut)"),
]
for iface, seq, action, ipproto, proto, src, dst, dport, descr in RULES:
    r = copy.deepcopy(template)
    r.set("uuid", str(uuid.uuid4()))
    for tag, val in [
        ("enabled", "1"), ("statetype", "keep"), ("sequence", str(seq)), ("action", action),
        ("quick", "1"), ("interfacenot", "0"), ("interface", iface), ("direction", "in"),
        ("ipprotocol", ipproto), ("protocol", proto),
        ("source_net", src), ("source_not", "0"), ("source_port", ""),
        ("destination_net", dst), ("destination_not", "0"), ("destination_port", dport),
        ("log", "1"), ("description", descr),
    ]:
        r.find(tag).text = val
    rules.append(r)

# --- Revision (shown in System > Configuration > History)
# revision time = firewall clock (argv[3]) so the history stays in order
now = float(sys.argv[3]) if len(sys.argv) > 3 else time.time()
# MVC models cache their content keyed on "persisted_at": bump it on every
# model we changed (as OPNsense does on save), otherwise the GUI/validators
# keep serving the old cached content (e.g. aliases missing from dropdowns).
for path in ("OPNsense/Firewall/Alias", "OPNsense/Firewall/Filter",
             "OPNsense/unboundplus", "dnsmasq"):
    root.find(path).set("persisted_at", f"{now:.2f}")

rev = root.find("revision")
set_text(rev, "username", "root@10.0.20.100 (SSH)")
set_text(rev, "description", "Etat A: configuration du pare-feu perimetrique via SSH (config.xml)")
set_text(rev, "time", f"{now:.2f}")

ET.indent(tree, space="  ")
with open(DST, "w", encoding="utf-8", newline="\n") as fh:
    fh.write('<?xml version="1.0"?>\n')
    # keep OPNsense's own empty-tag style (<tag/>) so diffs stay readable
    fh.write(ET.tostring(root, encoding="unicode").replace(" />", "/>"))
    fh.write("\n")
print(f"written {DST}; revision time {now:.4f}")

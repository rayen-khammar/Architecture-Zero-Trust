# Zero Trust lab: OPNsense + GNS3 + VirtualBox

Build a segmented Zero Trust network from scratch on one Ubuntu PC: an **OPNsense** firewall in the center, **five zones** (WAN, DMZ, EMP, SERV, ADMIN) around it, **WireGuard** remote access and **Suricata** in IDS mode. The machines are **VirtualBox** VMs and **GNS3** wires them together.

The repo automates the slow, repetitive parts: installing the host, downloading and checking the ISOs, installing the Debian template without any clicks, building the GNS3 topology, configuring each VM and running the tests. The OPNsense configuration is in [`lab/opnsense/`](opnsense/) and can be restored in one step (phase 9).

> Each phase ends with a **done when** check. Don't start the next phase until it passes.

---

## Contents

1. [Architecture](#architecture)
2. [Repository layout](#repository-layout)
3. [Requirements](#requirements)
4. [Quick start](#quick-start)
5. [Step by step](#step-by-step) (phases 1 to 13)
6. [Deliverables](#deliverables)
7. [Troubleshooting (VirtualBox)](#troubleshooting-virtualbox)
8. [Differences from the course guide](#differences-from-the-course-guide)

---

## Architecture

```mermaid
flowchart TB
    subgraph WAN["WAN 192.168.100.0/24"]
        attaquant["attaquant<br/>.10"]
        clientext["client-ext<br/>.20 (+ WireGuard 10.0.30.2)"]
    end
    subgraph DMZ["DMZ 10.0.10.0/24"]
        web["web<br/>.10 nginx"]
    end
    subgraph EMP["EMP 10.0.21.0/24"]
        pc1["pc1 .10"]
        pc2["pc2 .11"]
    end
    subgraph SERV["SERV 10.0.22.0/24"]
        db["db<br/>.50 :3306"]
    end
    subgraph ADMIN["ADMIN 10.0.23.0/24"]
        admin["admin<br/>.100 Xfce + Firefox"]
    end
    FW{{"OPNsense<br/>em0 WAN .1 | em1 ADMIN .1 | em2 DMZ .1 | em3 EMP .1 | em4 SERV .1<br/>wg0 10.0.30.1 · Suricata IDS on WAN"}}
    WAN --- FW
    DMZ --- FW
    EMP --- FW
    SERV --- FW
    ADMIN --- FW
```

### Addressing plan

| Zone | Network | OPNsense interface | Gateway | Machines |
|---|---|---|---|---|
| WAN | 192.168.100.0/24 | em0 = WAN | 192.168.100.1 | attaquant .10, client-ext .20 |
| ADMIN | 10.0.23.0/24 | em1 = LAN (named ADMIN) | 10.0.23.1 | admin .100 |
| DMZ | 10.0.10.0/24 | em2 = OPT1 | 10.0.10.1 | web .10 |
| EMP | 10.0.21.0/24 | em3 = OPT2 | 10.0.21.1 | pc1 .10, pc2 .11 |
| SERV | 10.0.22.0/24 | em4 = OPT3 | 10.0.22.1 | db .50 |
| VPN | 10.0.30.0/24 | wg0 (WireGuard) | 10.0.30.1 | client-ext .2 |

### Who may talk to whom

| From \ To | WEB 80/443 | DB 3306 | SSH (web, db, admin) | Internet (WAN) 80/443 |
|---|---|---|---|---|
| WAN | ✅ | ❌ | ❌ | – |
| VPN (client-ext) | ❌ | ❌ | ✅ (port 22 only) | – |
| DMZ (web) | – | ✅ | ❌ | ❌ |
| EMP (pc1, pc2) | ❌ | ❌ | ❌ | ✅ |
| SERV (db) | ❌ | – | ❌ | ❌ |
| ADMIN | web UI ✅ | ❌ | ✅ to DMZ + SERV | ❌ |

Everything that isn't allowed is denied (Zero Trust: default deny, least privilege).

---

## Repository layout

Everything for the lab lives in `lab/`. Nothing outside it is needed or changed. Run all commands **from the repo root**.

```
lab/
├── README.md                          # this guide
├── .gitignore                         # keeps ISOs / disk images out of git
├── hyperviseur/                       # run on the Ubuntu HOST, in order
│   ├── config.env                     # every setting (paths, RAM, keyboard, user...) in one place
│   ├── 00-preflight.sh                # check VT-x, RAM, disk, Secure Boot, KVM (changes nothing)
│   ├── 01-install-host.sh             # phase 1: VirtualBox + GNS3 + groups (+ KVM unload)
│   ├── 02-download-isos.sh            # phase 2: Debian netinst + OPNsense DVD, SHA-256 check, bunzip2
│   ├── 03-create-debian-template.sh   # phase 3: debian-lab VM, hands-free install (preseed)
│   ├── 04-create-opnsense-vm.sh       # phase 4: OPNsense VM (ICH9, BIOS, 5 NICs) + installer
│   ├── 05-gns3-build-topology.sh      # phases 5-6: GNS3 templates + project + cabling (GNS3 API)
│   └── lib.sh                         # shared helpers
├── hosts/                             # the Linux machines (copied INTO the Debian template)
│   ├── preseed.cfg                    # answers for the Debian installer (plan section 3.2)
│   ├── template-prep.sh               # plan 3.3: packages, tools, services off, unique machine-id
│   ├── lab-setup.sh                   # `sudo lab-setup web` -> hostname, IP, gateway, service
│   └── lab-tests.sh                   # `lab-tests` -> phase 13 tests, PASS/FAIL + log for the report
├── wireguard/
│   └── wg-client.sh                   # `sudo wg-client keys|up|down` -> WireGuard on client-ext
└── opnsense/                          # the OPNsense configuration (config.xml) to restore
```

How the pieces connect: script 03 puts `lab/hosts/*.sh`, `lab/wireguard/wg-client.sh` and everything in `lab/opnsense/` inside the Debian template. Every GNS3 clone therefore already has `lab-setup`, `lab-tests` and `wg-client`, and the admin PC has the OPNsense config in `~/opnsense-config/`. The lab has no internet, so nothing needs downloading later.

---

## Requirements

| | Minimum | Recommended |
|---|---|---|
| Host OS | Ubuntu 22.04 / 24.04 / 26.04 (desktop) | |
| CPU | 4 cores, **VT-x / AMD-V enabled in the BIOS** | 6+ cores |
| RAM | 8 GB (run 3-4 VMs at a time) | 16 GB |
| Disk | 40 GB free | SSD |
| Internet | needed for phases 1-3 only | |

---

## Quick start

```bash
git clone <repo URL> Architecture-Zero-Trust && cd Architecture-Zero-Trust
nano lab/hyperviseur/config.env               # optional: keyboard (fr/us), paths, passwords

./lab/hyperviseur/00-preflight.sh               # is this PC ready?
./lab/hyperviseur/01-install-host.sh            # then LOG OUT / LOG IN (groups)
./lab/hyperviseur/02-download-isos.sh           # ~3 GB
./lab/hyperviseur/03-create-debian-template.sh  # 15-40 min, no clicks
./lab/hyperviseur/04-create-opnsense-vm.sh      # 5 clicks in the OPNsense installer
gns3 &                                         # start the GUI once (it starts the local server)
./lab/hyperviseur/05-gns3-build-topology.sh     # templates + project + cabling
```

Then in GNS3: **phase 7** (OPNsense console), **phase 8** (`sudo lab-setup <role>` in each VM), **phases 9-12** (restore `lab/opnsense` or configure by hand), **phase 13** (`lab-tests` in each VM).

---

## Step by step

### Phase 1: Prepare the Ubuntu host

```bash
./lab/hyperviseur/00-preflight.sh
./lab/hyperviseur/01-install-host.sh            # add --unload-kvm or --blacklist-kvm if KVM is loaded
```

What `01-install-host.sh` does (plan 1.1-1.4):

- installs `virtualbox` and adds you to `vboxusers`
- adds `ppa:gns3/ppa`, installs `gns3-gui gns3-server`, adds you to `ubridge` and `wireshark` (**answer Yes** if asked about ubridge / non-root Wireshark)
- installs the tools the other scripts use (`curl jq xorriso cpio bzip2 mokutil`)
- with `--unload-kvm`, unloads KVM for this session; with `--blacklist-kvm`, keeps it off permanently (fixes `VERR_VMX_IN_VMX_ROOT_MODE`)

Then:

1. **Log out and back in.** Without this, the new groups don't apply. Check with `groups`: you should see `vboxusers` and `ubridge`.
2. **Secure Boot on?** (`mokutil --sb-state`) During the install you set a MOK password. At the next reboot a blue "MOK" screen appears: choose **Enroll MOK** and type that password. Skip this and every VM fails with a `vboxdrv` error.
3. Start `gns3`, choose **Run appliances on my local computer**, then check that *Edit → Preferences → VirtualBox* finds `VBoxManage`.

> **Done when:** VirtualBox and GNS3 both open without errors.

### Phase 2: Download the two ISOs

```bash
./lab/hyperviseur/02-download-isos.sh
```

- **Debian:** reads `SHA256SUMS` on cdimage.debian.org, downloads the latest **netinst amd64** (~700 MB) and checks it.
- **OPNsense:** finds the latest release on the mirror, downloads the **dvd amd64** `.iso.bz2`, checks it against the official `.sha256` file and decompresses it.
- Files go to `~/zero-trust-lab-data/iso/` (`ISO_DIR` in `lab/hyperviseur/config.env`). An interrupted download resumes when you run the script again.

Pin a version or use a faster mirror (list on [opnsense.org/download](https://opnsense.org/download/)):

```bash
OPNSENSE_VERSION=26.7 OPNSENSE_MIRROR=https://<mirror>/opnsense/releases/mirror ./lab/hyperviseur/02-download-isos.sh
```

> **Done when:** `iso/` contains one Debian `.iso` and one OPNsense `.iso`.

### Phase 3: Create the Debian template

**Why a template?** The lab needs about 8 Linux machines. You install Debian **once**, and GNS3 makes light **linked clones** from it.

#### Option A: automatic (default)

```bash
./lab/hyperviseur/03-create-debian-template.sh            # add --headless to hide the window
```

The script:

1. copies the netinst ISO and adds `lab/hosts/preseed.cfg` plus the lab tools to it, so it installs by itself (`build/debian-lab-auto.iso`)
2. creates the VM **debian-lab**: Debian 64-bit, **2048 MB, 2 CPU, 12 GB VDI** (dynamic), **NAT**, BIOS
3. boots it. The installer applies the answers from plan 3.2: hostname `debian-lab`, **no root password**, user `lab` with sudo, whole disk, Xfce + SSH server + standard utilities, GRUB on the disk
4. installs the lab packages: `curl netcat-openbsd nmap tcpdump iproute2 iputils-ping nginx mariadb-server wireguard-tools firefox-esr python3`
5. runs `lab/hosts/template-prep.sh`: installs `lab-setup`, `lab-tests`, `wg-client`; copies `lab/opnsense/*` to `~lab/opnsense-config/`; **disables nginx and MariaDB**; boots to **multi-user.target** (no desktop, saves RAM); resets machine-id
6. powers off by itself, then the script **removes the ISO**

#### Option B: manual (exactly the plan, with help)

```bash
./lab/hyperviseur/03-create-debian-template.sh --manual
```

The VM boots the normal netinst ISO plus a small **LABTOOLS** CD. Install Debian by hand following plan 3.2 (text mode, **Space** to select Xfce + SSH server + standard utilities, uncheck GNOME). At the first boot, log in as `lab` and run:

```bash
sudo mount LABEL=LABTOOLS /mnt && sudo bash /mnt/template-prep.sh && sudo poweroff
```

`template-prep.sh` does all of plan 3.3. If you missed the software selection screen, it installs Xfce/SSH with `tasksel` too (plan 3.4).

> ⚠️ **Never start `debian-lab` again in VirtualBox.** Changing the template breaks every clone.
>
> **Done when:** `debian-lab` is powered off, has no ISO, and appears in VirtualBox.

### Phase 4: Create the OPNsense VM

```bash
./lab/hyperviseur/04-create-opnsense-vm.sh
```

The script creates **OPNsense**: FreeBSD 64-bit, **2048 MB, 2 CPU, 20 GB VDI**, chipset **ICH9** (needed for more than 4 NICs), **BIOS** (no EFI). It boots the ISO. OPNsense has no unattended installer, so in the window:

1. login `installer` / password `opnsense`
2. keymap → **Install (UFS)** → the disk → confirm
3. **set a root password and write it down** → Complete install
4. after the reboot, log in as `root` → **5) Power off system**

The script waits for the power-off, then **removes the ISO**.

> **Done when:** OPNsense is installed, powered off, without ISO.

### Phases 5 and 6: GNS3 templates and topology

Start the `gns3` GUI first (it runs the local server the script talks to), then:

```bash
./lab/hyperviseur/05-gns3-build-topology.sh                     # every machine
./lab/hyperviseur/05-gns3-build-topology.sh --vms "admin pc1"   # the plan's order: admin + pc1 first...
./lab/hyperviseur/05-gns3-build-topology.sh                     # ...then the rest later (existing nodes are kept)
./lab/hyperviseur/05-gns3-build-topology.sh --recreate          # start the project again from zero
```

The script reads the server address and password from `~/.config/GNS3/2.2/gns3_server.conf` and calls the GNS3 2.2 REST API:

**Phase 5 – templates**

| Template | Linked base | Adapters | Type | Other |
|---|---|---|---|---|
| debian-lab | ✅ yes | 1 | Intel PRO/1000 MT Desktop (82540EM) | 512 MB, not headless, no remote console |
| OPNsense | ❌ no (single instance) | 5 | Intel PRO/1000 MT Desktop (82540EM) | not headless, no remote console |

**Phase 6 – project `ZeroTrust-Lab`**: 5 Ethernet switches (WAN, DMZ, EMP, SERV, ADMIN), OPNsense cabled **in this order**, and each VM on its switch (admin with 1536 MB).

| GNS3 adapter | OPNsense interface | Switch |
|---|---|---|
| Adapter 0 | em0 = **WAN** | WAN |
| Adapter 1 | em1 = **LAN (ADMIN role)** | ADMIN |
| Adapter 2 | em2 = OPT1 | DMZ |
| Adapter 3 | em3 = OPT2 | EMP |
| Adapter 4 | em4 = OPT3 | SERV |

Then in the GUI: **File → Open project → ZeroTrust-Lab**.

<details><summary>Doing it by hand (GNS3 3.x, or if the API script fails)</summary>

1. *Edit → Preferences → VirtualBox → VirtualBox VMs → New*: pick `debian-lab`, tick **Use as a linked base VM**. *Edit*: Network 1 adapter, Intel PRO/1000 MT Desktop; General: untick *Start VM in headless mode* and *Enable remote console*; RAM 512.
2. Same for `OPNsense`, **without** linked base, 5 adapters.
3. *File → New blank project* `ZeroTrust-Lab`. Drag 5 *Ethernet switch* nodes and rename them (right-click → *Change hostname*). Drag OPNsense and cable it as in the table above. Drag `debian-lab` for each machine, rename it, cable it to its switch.

</details>

> **Done when:** the topology is drawn and no link is red.

### Phase 7: First boot of OPNsense (console)

Right-click OPNsense → **Start**. Log in as `root` in the VirtualBox window.

1. **Option 1 (Assign interfaces):** LAGGs **n**, VLANs **n**, then WAN = `em0`, LAN = `em1`, Optional 1 = `em2`, Optional 2 = `em3`, Optional 3 = `em4`, Enter, confirm **y**. If the names differ, use the ones the console lists, **in that order**.
2. **Option 2 (Set interface IP address):**

| Interface | IPv4 | Upstream gateway | DHCP |
|---|---|---|---|
| LAN (1) | 10.0.23.1 / 24 | none (Enter) | no |
| WAN (2) | 192.168.100.1 / 24 | none | no |

Answer **n** to IPv6 and **n** to "HTTP instead of HTTPS".

> **Done when:** the console shows WAN 192.168.100.1/24 and LAN 10.0.23.1/24.

### Phase 8: Configure the Linux VMs

Start a VM (right-click → Start), log in as `lab`, run **one command**:

| VM | Command | Switch | IP | Gateway | Also does |
|---|---|---|---|---|---|
| admin | `sudo lab-setup admin` | ADMIN | 10.0.23.100/24 | 10.0.23.1 | switches to the Xfce desktop (`sudo reboot` afterwards) |
| attaquant | `sudo lab-setup attaquant` | WAN | 192.168.100.10/24 | none | route 10.0.0.0/8 via 192.168.100.1 (persistent) |
| client-ext | `sudo lab-setup client-ext` | WAN | 192.168.100.20/24 | none | same route + HTTP server on :80 (service `lab-http`) |
| web | `sudo lab-setup web` | DMZ | 10.0.10.10/24 | 10.0.10.1 | `nginx` enabled |
| pc1 / pc2 | `sudo lab-setup pc1` / `pc2` | EMP | 10.0.21.10 / .11 /24 | 10.0.21.1 | – |
| db | `sudo lab-setup db` | SERV | 10.0.22.50/24 | 10.0.22.1 | listener on :3306 (service `lab-db-listener`) |

`lab-setup` finds the network card name itself (`enp0s3`, `ens3`...), writes `/etc/network/interfaces`, sets the hostname, creates new SSH host keys (clones must not share them) and starts the right service. Everything survives a reboot, including the WAN routes and listeners. `lab-setup --list` prints the table.

<details><summary>Same thing by hand (plan 8.1)</summary>

```bash
ip -br link                                   # card name, often enp0s3
sudo hostnamectl set-hostname admin
sudo nano /etc/network/interfaces             # replace the dhcp lines with:
#   auto enp0s3
#   iface enp0s3 inet static
#       address 10.0.23.100/24
#       gateway 10.0.23.1
sudo systemctl restart networking
ip -br addr ; ip route
```
</details>

**Admin PC:** after `sudo reboot`, log in to the Xfce desktop, open Firefox at **https://10.0.23.1** (*Advanced → Accept the risk*), log in as `root`. You can skip the setup wizard.

Window tips: **minimize** the VirtualBox windows instead of closing them (closing offers to power the VM off). **Right Ctrl** releases the mouse.

> **Done when:** every VM has the right IP and admin opens the OPNsense web UI.

### Phases 9 to 12: Configure OPNsense

Two ways. **Option A** restores the configuration stored in this repo. **Option B** builds it by hand; the tables below are the reference for both, so use them to check Option A too.

#### Option A: restore `lab/opnsense` (fastest)

The template copied the files from `lab/opnsense/` to the admin PC, so they are in `~/opnsense-config/`.

1. Admin PC → Firefox → **System → Configuration → Backups**
2. **Restore:** *Restore areas* = **All**, choose the `.xml` file from `~/opnsense-config/`, untick *Reboot after a successful restore* if you want to check first, then **Restore configuration**.
3. Reboot OPNsense if it asks. Log in again **with the root password stored in that configuration**, which replaces the one you set in phase 4.
4. Go through the **checklists** below (interfaces, aliases, rules, WireGuard, Suricata) to confirm everything came back.
5. **WireGuard keys:** the client-ext clone has new keys. Run `sudo wg-client keys` on client-ext and paste the printed public key into *VPN → WireGuard → Peers → client-ext → Public key*, then Apply (see 11.2).

> The restored config expects the interfaces to be called `em0`…`em4`. If your console showed other names in phase 7, re-assign them in *Interfaces → Assignments* after the restore.

#### Option B: by hand

##### Phase 9: Interfaces

1. **Interfaces → Assignments:** check that OPT1, OPT2 and OPT3 exist.
2. For each one (*Interfaces → [OPT1]*): **Enable**, *Description* `DMZ` / `EMP` / `SERV`, *IPv4 Configuration Type* **Static**, address `10.0.10.1/24`, `10.0.21.1/24`, `10.0.22.1/24`. **Save**, **Apply**. Rename **LAN** to **ADMIN**.
3. **Interfaces → WAN:** **untick** *Block private networks* and *Block bogon networks*. If they stay ticked, 192.168.100.x is a private range and gets blocked.
4. **Interfaces → Settings:** tick **Disable hardware checksum offload**, **Disable hardware TCP segmentation offload**, **Disable hardware large receive offload** (avoids known slowness and lost packets under VirtualBox). Save, Apply, reboot if asked.

> **Done when:** *Interfaces → Overview* shows 5 interfaces **up** with the right IPs.

##### Phase 10: Firewall rules

**Principles:** a rule applies on the interface where the traffic **enters** OPNsense. An interface with no rules **blocks everything**. The **first matching rule wins**.

**10.1 Aliases**: *Firewall → Aliases → +*

| Name | Type | Content |
|---|---|---|
| WEB | Host(s) | 10.0.10.10 |
| DB | Host(s) | 10.0.22.50 |
| ADMINPC | Host(s) | 10.0.23.100 |
| WEB_PORTS | Port(s) | 80, 443 |
| SSH_NETS | Network(s) | 10.0.10.0/24, 10.0.22.0/24 |
| SSH_TARGETS | Host(s) | 10.0.23.100, 10.0.22.50, 10.0.10.10 |
| INTERNAL_NETS | Network(s) | 10.0.10.0/24, 10.0.21.0/24, 10.0.22.0/24, 10.0.23.0/24, 10.0.30.0/24 |

**10.2 Creating a rule:** *Firewall → Rules → [interface] → +*, then fill in *Action, Protocol, Source, Destination, Destination port, Log* (on Block rules) and *Description*. **Save**, then **Apply changes**.

**10.3 ICMP rule**, **first** on DMZ, EMP, SERV and ADMIN: *Pass, ICMP, source any, destination "This Firewall"*, description `ICMP-to-GW`. Without it, pinging the gateway fails.

**10.4 Matrix rules** (after the ICMP rule, **in this order**):

| Interface | Action | Proto | Source | Destination | Port | Description |
|---|---|---|---|---|---|---|
| WAN | Pass | TCP | any | WEB | WEB_PORTS | WAN-to-WEB |
| WAN | Pass | UDP | any | WAN address | 51820 | WAN-to-WG |
| WAN | Block + log | any | any | INTERNAL_NETS | any | WAN-block-internal |
| DMZ | Pass | TCP | WEB | DB | 3306 | WEB-to-DB |
| DMZ | Block + log | any | any | any | any | DMZ-deny |
| EMP | Block + log | any | EMP net | INTERNAL_NETS | any | EMP-block-internal |
| EMP | Pass | TCP | EMP net | any | WEB_PORTS | EMP-to-WAN-HTTP(S) |
| ADMIN | Pass | TCP | ADMINPC | SSH_NETS | 22 | ADMIN-to-SSH |

> ⚠️ On **ADMIN**, **disable** the default *Default allow LAN to any* rules (IPv4 and IPv6) but **keep the anti-lockout rule**, or you lose the web UI.
>
> **Done when:** the project matrix is written as rules and applied.

##### Phase 11: WireGuard

**11.1 On OPNsense:** *VPN → WireGuard* (on old versions, install the `os-wireguard` plugin first in *System → Firmware → Plugins*).

1. **Instance:** name `wg0`, port `51820`, *Tunnel address* `10.0.30.1/24`, generate the keys (key icon), **copy the public key**.
2. **Peer** (after 11.2): name `client-ext`, its public key, *Allowed IPs* `10.0.30.2/32`, linked to `wg0`.
3. Tick **Enable WireGuard**, **Apply**.
4. *Firewall → Rules →* **WireGuard (Group)** tab: *Pass TCP, source 10.0.30.2, destination SSH_TARGETS, port 22*, then *Pass ICMP to "This Firewall"* (to ping 10.0.30.1).

**11.2 On client-ext:**

```bash
sudo wg-client keys                    # prints the client PUBLIC key -> paste it in the OPNsense peer
sudo wg-client up <OPNsense instance public key>
sudo wg show                           # a "latest handshake" line must appear
ping -c 3 10.0.30.1
nc -vz 10.0.23.100 22                  # allowed
nc -vz -w 3 10.0.22.50 3306            # through the tunnel but not port 22: must time out
sudo wg-client boot                    # optional: tunnel up at every boot
```

`wg-client up` writes `/etc/wireguard/wg0.conf` as in the plan: `Address 10.0.30.2/32`, `Endpoint 192.168.100.1:51820`, `AllowedIPs 10.0.30.0/24, 10.0.23.100/32, 10.0.22.50/32, 10.0.10.10/32`, `PersistentKeepalive 25`.

**Negative test from the plan** (optional): widen AllowedIPs, then try a host outside SSH_TARGETS. It must fail, which shows that the firewall blocks it, not the client config:

```bash
sudo ALLOWED="10.0.30.0/24, 10.0.21.0/24" wg-client up <key>
nc -vz -w 3 10.0.21.10 22              # timeout = blocked by OPNsense
sudo wg-client up <key>                # back to normal
```

> **Done when:** the handshake is visible, allowed access works and forbidden access is blocked.

##### Phase 12: Suricata (minimal)

*Services → Intrusion Detection → Administration*: tick **Enabled**, leave **IPS mode unticked**, interface **WAN**, **Apply**. Check that the service is green in *Services → Status*. No rules to write; that is out of scope.

> **Done when:** Suricata runs on WAN in IDS mode.

### Phase 13: Tests and evidence

In each VM, run:

```bash
lab-tests
```

It runs the tests for that machine, prints **PASS / FAIL**, and saves a log in `~/evidence/` for the report. While it runs, keep **Firewall → Log Files → Live View** open on the admin PC: each blocked test appears there with the rule that blocked it. Take a screenshot of both.

Listeners started by `lab-setup`: web (nginx), db (`:3306`), client-ext (HTTP `:80`).

| Test | Run on | Command (what `lab-tests` runs) | Expected |
|---|---|---|---|
| Gateway | every internal VM | `ping -c 3 <gateway>` | replies |
| Employee PC → DB | pc1 | `nc -vz -w 3 10.0.22.50 3306` | **timeout** |
| Web → DB | web | `nc -vz 10.0.22.50 3306` | succeeds |
| WAN → Web | attaquant | `curl -I http://10.0.10.10` | HTTP 200 |
| WAN → internal | attaquant | `nc -vz -w 3 10.0.22.50 3306` | **timeout** |
| Admin → SSH | admin | `nc -vz 10.0.10.10 22` | succeeds |
| Employee → WAN | pc1 | `curl -I http://192.168.100.20` | answer |
| VPN up | client-ext | `sudo wg show` | handshake |
| VPN → not allowed | client-ext | `nc -vz -w 3 10.0.22.50 3306` | **timeout** |

`lab-tests` adds a few more negative checks per role (for example pc1 → web DMZ, admin → pc1 SSH, db → anything).

A **Block** gives a **timeout**, not "connection refused". That is normal. `lab-tests` marks a "refused" on a test that should be blocked as **FAIL**, because it means the packet reached the target host.

---

## Deliverables

- [ ] Screenshot of the GNS3 topology (OPNsense, 5 switches, machines)
- [ ] Addressing plan table (above)
- [ ] Screenshots of *Interfaces → Overview* and of the rule list (with descriptions)
- [ ] WireGuard: configuration screenshot + `wg show`
- [ ] Proof that Suricata runs (*Services → Status*, IDS on WAN)
- [ ] Test table (phase 13) with results: the `~/evidence/*.log` files + Live View screenshots
- [ ] The final OPNsense config: *System → Configuration → Backups → Download*, commit it to `lab/opnsense/`

---

## Troubleshooting (VirtualBox)

| Symptom | Cause / fix |
|---|---|
| `vboxdrv` error, no VM starts | Secure Boot: enroll the MOK key (phase 1), or `sudo modprobe vboxdrv` after reboot |
| `VERR_VMX_IN_VMX_ROOT_MODE` | KVM is loaded: `./lab/hyperviseur/01-install-host.sh --unload-kvm` (or `--blacklist-kvm`) |
| "VirtualBox VM not found" / VM missing in GNS3 | The VM isn't registered for **your** user: `VBoxManage list vms`, and check that `groups` lists `vboxusers`. Never run the scripts with `sudo`. |
| Clones don't start / linked clone error | `debian-lab` must be **powered off** and closed in VirtualBox. Never open it again. |
| `05-gns3-build-topology.sh`: server unreachable | Start the `gns3` GUI first; check `~/.config/GNS3/2.2/gns3_server.conf` |
| No ping between two VMs on the same segment | Compare MACs with `ip -br link`. If identical, change one in VirtualBox (*Network → Advanced → MAC address*) while the node is off. |
| Card isn't `enp0s3` | Normal (`ens3`...). `lab-setup` detects it; by hand use `ip -br link`. |
| OPNsense web UI unreachable from admin | admin must be on the ADMIN switch, cabled to **Adapter 1 (em1)**, with 10.0.23.100/24 and gateway 10.0.23.1 |
| WAN traffic blocked despite a Pass rule | *Block private networks* is still ticked on WAN |
| Automatic Debian install stops on a question | A preseed answer didn't match your ISO version: answer it by hand. The rest continues automatically. |
| PC slows down | Run only OPNsense, admin and the VMs of the current test |
| No internet in the lab | That's intended. Everything was installed in the template. |

---

## Differences from the course guide

Write these up in the report:

1. **LAN is used as the ADMIN interface.** OPNsense protects LAN with an **anti-lockout** rule, so a rule mistake can't cut off access to the web UI.
2. **WAN routes are persistent and cover 10.0.0.0/8** (the plan uses `ip route add 10.0.10.0/24` by hand). `lab-setup` writes the route in `/etc/network/interfaces`, so it survives reboots. Routing all of 10/8 through OPNsense makes "WAN → internal" tests end in a **firewall timeout logged by OPNsense**, instead of a local "network unreachable" on the attacker.
3. **VPN negative test without editing AllowedIPs.** The default test sends a port the WireGuard rules don't allow (`10.0.22.50:3306`) through the tunnel. The plan's original test (wider AllowedIPs, `10.0.21.10:22`) is still described in 11.2.
4. **The OPNsense VM is created with 5 network cards** (em0 NAT, em1-em4 disconnected) instead of 1. GNS3 rewires all five anyway, and OPNsense sees `em0`…`em4` from its first boot.
5. **The `db` listener and the client-ext HTTP server are systemd services** (`lab-db-listener`, `lab-http`) instead of background `&` commands, so they survive reboots.

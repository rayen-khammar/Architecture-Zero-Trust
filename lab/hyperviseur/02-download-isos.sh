#!/usr/bin/env bash
# Phase 2 - Downloads the Debian netinst ISO and the OPNsense DVD ISO, checks their SHA-256
# and decompresses OPNsense. Safe to run again: finished downloads are skipped, cut ones resume.
#
# Usage: ./lab/hyperviseur/02-download-isos.sh
#   OPNSENSE_VERSION=26.7 ./lab/hyperviseur/02-download-isos.sh      pin an OPNsense release
#   OPNSENSE_MIRROR=https://<mirror>/opnsense/releases/mirror ./lab/hyperviseur/02-download-isos.sh
source "$(dirname "$0")/lib.sh"
need_cmd curl sha256sum bunzip2
mkdir -p "$ISO_DIR"
cd "$ISO_DIR" || die "Cannot enter $ISO_DIR"

fetch() { # url dest
  info "Downloading $1"
  curl -fL --retry 3 -C - -o "$2" "$1"
}

# ---- Debian ------------------------------------------------------------------
step "Debian netinst (amd64)"
curl -fsSL "$DEBIAN_ISO_BASE/SHA256SUMS" -o debian-SHA256SUMS \
  || die "Cannot reach $DEBIAN_ISO_BASE"
deb_line=$(grep -E ' debian-[0-9.]+-amd64-netinst\.iso$' debian-SHA256SUMS | head -1)
[[ -n $deb_line ]] || die "No netinst ISO listed in $DEBIAN_ISO_BASE/SHA256SUMS"
deb_sum=${deb_line%% *}
deb_iso=${deb_line##* }
info "Latest: $deb_iso"

if [[ -f $deb_iso ]] && echo "$deb_sum  $deb_iso" | sha256sum -c --quiet - 2>/dev/null; then
  ok "$deb_iso already downloaded and verified"
else
  fetch "$DEBIAN_ISO_BASE/$deb_iso" "$deb_iso"
  echo "$deb_sum  $deb_iso" | sha256sum -c - || die "Checksum mismatch for $deb_iso: delete it and retry."
  ok "$deb_iso verified"
fi
ln -sfn "$deb_iso" debian-netinst.iso

# ---- OPNsense ----------------------------------------------------------------
step "OPNsense DVD (amd64)"
if [[ -z $OPNSENSE_VERSION ]]; then
  OPNSENSE_VERSION=$(curl -fsSL "$OPNSENSE_MIRROR/" \
    | grep -oE 'OPNsense-[0-9]+\.[0-9]+(\.[0-9]+)?-dvd-amd64\.iso\.bz2' \
    | sed -E 's/OPNsense-(.*)-dvd-amd64\.iso\.bz2/\1/' | sort -uV | tail -1)
  [[ -n $OPNSENSE_VERSION ]] || die "Could not find an OPNsense release on $OPNSENSE_MIRROR"
fi
opn_bz2="OPNsense-${OPNSENSE_VERSION}-dvd-amd64.iso.bz2"
opn_iso="${opn_bz2%.bz2}"
opn_sums="OPNsense-${OPNSENSE_VERSION}-checksums-amd64.sha256"
info "Release: $OPNSENSE_VERSION"

if [[ -f $opn_iso ]]; then
  ok "$opn_iso already present"
else
  curl -fsSL "$OPNSENSE_MIRROR/$opn_sums" -o "$opn_sums" || die "Cannot download $opn_sums"
  # BSD format line:  SHA256 (OPNsense-26.7-dvd-amd64.iso.bz2) = <hash>
  opn_sum=$(sed -n "s/^SHA256 ($opn_bz2) = \([0-9a-f]*\)$/\1/p" "$opn_sums")
  [[ -n $opn_sum ]] || die "No checksum for $opn_bz2 in $opn_sums"
  if ! { [[ -f $opn_bz2 ]] && echo "$opn_sum  $opn_bz2" | sha256sum -c --quiet - 2>/dev/null; }; then
    fetch "$OPNSENSE_MIRROR/$opn_bz2" "$opn_bz2"
  fi
  echo "$opn_sum  $opn_bz2" | sha256sum -c - || die "Checksum mismatch for $opn_bz2: delete it and retry."
  ok "$opn_bz2 verified"
  info "Decompressing (takes a minute)..."
  bunzip2 -f "$opn_bz2"
  ok "$opn_iso ready"
fi
ln -sfn "$opn_iso" opnsense-dvd.iso

step "Phase 2 done"
ls -lh "$ISO_DIR"/*.iso | sed 's/^/    /'
echo
info "Next: ./lab/hyperviseur/03-create-debian-template.sh"

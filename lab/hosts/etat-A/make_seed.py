"""Build a cloud-init NoCloud seed ISO (volume label "cidata").

Usage: python make_seed.py <dir with user-data/meta-data[/network-config]> <out.iso>
"""
import io
import os
import sys

import pycdlib

src, out = sys.argv[1], sys.argv[2]
iso = pycdlib.PyCdlib()
iso.new(interchange_level=4, joliet=3, rock_ridge="1.09", vol_ident="cidata")
for name in ("user-data", "meta-data", "network-config"):
    path = os.path.join(src, name)
    if not os.path.exists(path):
        continue
    data = open(path, "rb").read()
    iso.add_fp(io.BytesIO(data), len(data), "/" + name.upper().replace("-", "_") + ".;1",
               rr_name=name, joliet_path="/" + name)
iso.write(out)
iso.close()
print("seed written:", out)

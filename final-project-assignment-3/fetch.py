"""Download the benchmark (liftsim, Vallavaraj 2026) at a fixed commit into external/liftsim.

The benchmark's code is used unchanged and is not stored in this repository.
Code: MIT licence. Data and results: CC BY 4.0.
"""
import io
import shutil
import ssl
import urllib.request
import zipfile
from pathlib import Path

import certifi

COMMIT = "fbe61f057564ea6addfd8ace82d15bfe41e289a5"
URL = f"https://github.com/alanvallavaraj/liftsim/archive/{COMMIT}.zip"
EXTERNAL = Path(__file__).resolve().parent / "external"
TARGET = EXTERNAL / "liftsim"


def main():
    if TARGET.exists():
        print(f"already there: {TARGET}")
        return
    EXTERNAL.mkdir(exist_ok=True)
    print(f"downloading liftsim at {COMMIT[:7]} ...")
    # Windows can hold an expired copy of a certificate, and Python then refuses the download.
    # certifi brings an up-to-date list; the certificate of the site is still checked.
    trusted = ssl.create_default_context(cafile=certifi.where())
    data = urllib.request.urlopen(URL, timeout=120, context=trusted).read()
    unpacked = EXTERNAL / f"liftsim-{COMMIT}"
    if unpacked.exists():               # left over from an interrupted download
        shutil.rmtree(unpacked)
    zipfile.ZipFile(io.BytesIO(data)).extractall(EXTERNAL)
    unpacked.rename(TARGET)
    print(f"saved to {TARGET}")


if __name__ == "__main__":
    main()

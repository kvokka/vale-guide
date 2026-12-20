"""Build the release archive from the public style files."""

import hashlib
from pathlib import Path
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent


def build():
    archive = ROOT / "Guide.zip"
    inputs = [ROOT / ".vale.ini", *sorted(ROOT.glob("styles/Guide/*.yml")),
              ROOT / "styles/config/scripts/verified.tengo"]
    with ZipFile(archive, "w") as package:
        for path in inputs:
            # Fixed metadata keeps the digest independent of checkout times.
            entry = ZipInfo("Guide/" + path.relative_to(ROOT).as_posix())
            package.writestr(entry, path.read_bytes())
    print(archive.name, hashlib.sha256(archive.read_bytes()).hexdigest(), flush=True)
    return archive

"""Fetch only the public archive. Fail closed on changed content or sign-in pages."""

import os
from hashlib import file_digest
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
HOME = Path(os.getenv("OUTTURN_HOME", ROOT / ".local"))
ARCHIVE = HOME / "olist.zip"
URL = "https://www.kaggle.com/api/v1/datasets/download/olistbr/brazilian-ecommerce"
SHA = "967e41e04fc306fe604e2a693f488995a8b41e5047418f8a5c8e4abd6deca784"


def verify(path):
    with path.open("rb") as f:
        if file_digest(f, "sha256").hexdigest() != SHA:
            raise ValueError(
                "Unexpected Kaggle archive. Check the dataset version and access terms."
            )


def acquire():
    HOME.mkdir(exist_ok=True, parents=True)
    if ARCHIVE.exists():
        verify(ARCHIVE)
        return
    tmp = ARCHIVE.with_suffix(".part")
    with urlopen(URL, timeout=90) as response, tmp.open("wb") as f:
        while block := response.read(1024 * 1024):
            if f.tell() + len(block) > 64 * 1024 * 1024:
                raise ValueError("Archive exceeds 64 MiB")
            f.write(block)
    verify(tmp)
    tmp.replace(ARCHIVE)


if __name__ == "__main__":
    acquire()

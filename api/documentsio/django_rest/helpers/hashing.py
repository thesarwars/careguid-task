import hashlib
from typing import BinaryIO

CHUNK = 1024 * 1024


def sha256_of(fileobj: BinaryIO) -> str:
    """Stream-hash a file object without loading it into memory; rewinds afterwards."""
    digest = hashlib.sha256()
    fileobj.seek(0)
    for chunk in iter(lambda: fileobj.read(CHUNK), b""):
        digest.update(chunk)
    fileobj.seek(0)
    return digest.hexdigest()

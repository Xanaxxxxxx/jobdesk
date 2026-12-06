"""Owner-only credentials for the loopback event service."""
import os
import re
import secrets
import stat
import tempfile
from pathlib import Path


def read_token(directory: Path) -> str:
    fd = os.open(directory / "http-token", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise PermissionError("http-token must be an owner-only regular file")
        raw = stream.read(128)
    if not re.fullmatch(rb"[a-f0-9]{64}\n", raw):
        raise ValueError("invalid http-token file")
    return raw[:-1].decode("ascii")


def service_token(directory: Path) -> str:
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        return read_token(directory)
    except FileNotFoundError:
        pass
    # Publish only a complete file, and keep an existing token on concurrent start.
    fd, tmp = tempfile.mkstemp(dir=directory, prefix=".http-token-")
    try:
        with os.fdopen(fd, "w", encoding="ascii") as stream:
            stream.write(secrets.token_hex(32) + "\n")
        try:
            os.link(tmp, directory / "http-token")
        except FileExistsError:
            pass
    finally:
        os.unlink(tmp)
    return read_token(directory)

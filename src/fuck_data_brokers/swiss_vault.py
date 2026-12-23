"""Encrypted Swiss records. Only encrypted bytes reach the state file and its temporary replacement."""

import json
import os
import stat
from contextlib import contextmanager
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from .errors import Oops
from .storage import private_folder, private_output

# Version 1 fixes the scrypt parameters and the field lengths.
MAGIC = b'FDB-CH-1'
SALT_END = len(MAGIC) + 16
HEADER_END = SALT_END + 12


def _regular(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise Oops('Use a regular vault file without links.')
    return True


def _read(path):
    return path.read_bytes() if _regular(path) else None


@contextmanager
def _lock(path):
    # This file stays in place across atomic replacement of the vault.
    lock = path.with_name(path.name + '.lock')
    _regular(lock)
    with lock.open('a+b') as stream:
        try:
            if os.name == 'nt':
                import msvcrt
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (ImportError, OSError) as exc:
            raise Oops('Cannot lock the vault. Close other sessions and use a local drive.') from exc
        yield


def _encode(state):
    return json.dumps(state, ensure_ascii=False, allow_nan=False).encode('utf-8')


@contextmanager
def vault(path: Path, password: str):
    """Yield one mutable JSON object. Commit changes only after successful completion."""
    if not password.strip():
        raise Oops('Enter a passphrase.')
    path = Path(path).absolute()
    private_folder(path.parent, keep_mode=True)
    with _lock(path):
        original = _read(path)
        if original is not None and (not original.startswith(MAGIC) or len(original) < HEADER_END + 16):
            raise Oops('Invalid or unsupported vault file.')
        salt = os.urandom(16) if original is None else original[len(MAGIC):SALT_END]
        kdf = Scrypt(salt=salt, length=32, n=2**17, r=8, p=1)
        cipher = AESGCM(kdf.derive(password.encode('utf-8')))
        state = {}
        if original is not None:
            try:
                state = json.loads(cipher.decrypt(original[SALT_END:HEADER_END], original[HEADER_END:],
                                                  original[:HEADER_END]))
            except (InvalidTag, ValueError) as exc:
                raise Oops('Incorrect passphrase or damaged vault.') from exc
            if not isinstance(state, dict):
                raise Oops('Invalid vault contents.')
        before = _encode(state)
        yield state
        after = _encode(state)
        if after == before:
            return
        nonce = os.urandom(12)
        header = MAGIC + salt + nonce
        encrypted = cipher.encrypt(nonce, after, header)
        with private_output(path) as output:
            output.write(header + encrypted)
            output.flush()
            os.fsync(output.fileno())
            if _read(path) != original:
                raise Oops('The vault changed during this session. Reopen it and try again.')

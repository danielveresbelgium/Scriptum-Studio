"""User-scoped Windows Credential Manager storage for Scriptum Studio AI keys."""

from .brand import APP_ID, APP
import ctypes
import hashlib
import os
import re
from ctypes import wintypes


class CredentialStoreError(Exception):
    pass


class Credential(ctypes.Structure):
    _fields_ = [
        ("Flags", wintypes.DWORD),
        ("Type", wintypes.DWORD),
        ("TargetName", wintypes.LPWSTR),
        ("Comment", wintypes.LPWSTR),
        ("LastWritten", wintypes.FILETIME),
        ("CredentialBlobSize", wintypes.DWORD),
        ("CredentialBlob", ctypes.c_void_p),
        ("Persist", wintypes.DWORD),
        ("AttributeCount", wintypes.DWORD),
        ("Attributes", ctypes.c_void_p),
        ("TargetAlias", wintypes.LPWSTR),
        ("UserName", wintypes.LPWSTR),
    ]


GENERIC = 1
LOCAL_MACHINE = 2  # Persist for the current Windows user on this computer.
NOT_FOUND = 1168


def _target(destination):
    return APP_ID+"/AI/" + hashlib.sha256(destination.encode()).hexdigest()


def _api():
    if os.name != "nt":
        raise CredentialStoreError("credential_store_unavailable")
    try:
        library = ctypes.WinDLL("advapi32", use_last_error=True)
        library.CredReadW.argtypes = [
            wintypes.LPCWSTR,
            wintypes.DWORD,
            wintypes.DWORD,
            ctypes.POINTER(ctypes.POINTER(Credential)),
        ]
        library.CredWriteW.argtypes = [ctypes.POINTER(Credential), wintypes.DWORD]
        library.CredDeleteW.argtypes = [
            wintypes.LPCWSTR,
            wintypes.DWORD,
            wintypes.DWORD,
        ]
        library.CredFree.argtypes = [ctypes.c_void_p]
        library.CredFree.restype = None
    except (AttributeError, OSError):
        raise CredentialStoreError("credential_store_unavailable") from None
    return library


def read(destination):
    api = _api()
    result = ctypes.POINTER(Credential)()
    if not api.CredReadW(_target(destination), GENERIC, 0, ctypes.byref(result)):
        if ctypes.get_last_error() == NOT_FOUND:
            return None
        raise CredentialStoreError("credential_store_unavailable")
    try:
        key = ctypes.string_at(
            result.contents.CredentialBlob, result.contents.CredentialBlobSize
        ).decode("ascii")
        if not valid_key(key):
            raise CredentialStoreError("credential_invalid")
        return key
    except UnicodeError:
        raise CredentialStoreError("credential_invalid") from None
    finally:
        api.CredFree(result)


def valid_key(key):
    return (
        isinstance(key, str)
        and re.fullmatch(r"[A-Za-z0-9._~+/=-]{1,2560}", key) is not None
    )


def write(destination, key):
    if not valid_key(key):
        raise CredentialStoreError("credential_invalid")
    api = _api()
    blob = ctypes.create_string_buffer(key.encode("ascii"))
    entry = Credential(
        Type=GENERIC,
        TargetName=_target(destination),
        CredentialBlobSize=len(key),
        CredentialBlob=ctypes.cast(blob, ctypes.c_void_p),
        Persist=LOCAL_MACHINE,
        UserName=APP,
    )
    try:
        if not api.CredWriteW(ctypes.byref(entry), 0):
            raise CredentialStoreError("credential_store_unavailable")
    finally:
        ctypes.memset(ctypes.addressof(blob), 0, ctypes.sizeof(blob))


def remove(destination):
    api = _api()
    if (
        not api.CredDeleteW(_target(destination), GENERIC, 0)
        and ctypes.get_last_error() != NOT_FOUND
    ):
        raise CredentialStoreError("credential_store_unavailable")


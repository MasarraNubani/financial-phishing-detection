"""Protect a Gmail refresh token with Windows user-scoped DPAPI."""

import hashlib
import os
from pathlib import Path
import subprocess
from tempfile import NamedTemporaryFile


def token_path(client_id, account):
    key = hashlib.sha256(f"{client_id}\n{account.casefold()}".encode()).hexdigest()
    return Path(os.environ["LOCALAPPDATA"]) / "FinancialPhishingDetection" / "oauth" / f"{key}.dpapi"


def convert_token(value, *, encrypt):
    conversion = (
        "ConvertTo-SecureString -String $value -AsPlainText -Force | ConvertFrom-SecureString"
        if encrypt else
        "$secret = ConvertTo-SecureString -String $value; "
        "[pscredential]::new('gmail', $secret).GetNetworkCredential().Password"
    )
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
         "$ErrorActionPreference = 'Stop'; $value = [Console]::In.ReadToEnd(); " + conversion],
        input=value, capture_output=True, text=True, timeout=20,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if result.returncode or not result.stdout.strip():
        raise OSError("Windows could not protect or read the Gmail refresh token.")
    return result.stdout.strip()


def read_token(path):
    try:
        encrypted = path.read_text(encoding="ascii")
    except FileNotFoundError:
        return None
    return convert_token(encrypted, encrypt=False)


def save_token(path, token):
    encrypted = convert_token(token, encrypt=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="ascii", dir=path.parent, delete=False) as file:
        temporary = Path(file.name)
        file.write(encrypted)
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)

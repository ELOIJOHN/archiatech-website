"""Install ONLY the private staging backend after explicit approval on VPS1."""
import http.client
import json
import os
from pathlib import Path
import pwd
import re
import secrets
import socket
import stat
import subprocess
import sys
import time

import staging_preflight

NAME = "archi-staging"
UNIT = NAME + ".service"
CODE = Path("/opt") / NAME
CONFIG = Path("/etc") / NAME
STATE = Path("/var/lib") / NAME
UNIT_PATH = Path("/etc/systemd/system") / UNIT
TOKEN_PATH = CONFIG / "gateway-token"
SOCKET_PATH = STATE / "socket" / "gateway.sock"
HERE = Path(__file__).resolve().parent


def run(*args, timeout=30):
    return subprocess.run(args, check=True, text=True, capture_output=True, timeout=timeout).stdout.strip()


def exclusive_write(path, data, mode):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)


def source(name):
    path = HERE / name
    # In the repository gateway.py is one directory up; the VPS download is flat.
    if name == "gateway.py" and not path.exists():
        path = HERE.parent / name
    metadata = path.lstat()
    if not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != 0:
        raise RuntimeError("Source file must be regular and root owned: " + name)
    return path.read_bytes()


class UnixHTTPConnection(http.client.HTTPConnection):
    def __init__(self, path, timeout=40):
        super().__init__("localhost", timeout=timeout)
        self.socket_path = path

    def connect(self):
        conn = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        conn.settimeout(self.timeout)
        try:
            conn.connect(str(self.socket_path))
        except BaseException:
            conn.close()
            raise
        self.sock = conn


def request(message, token=None):
    connection = UnixHTTPConnection(SOCKET_PATH)
    headers = {"Content-Type": "application/json"}
    if token is not None:
        headers["Authorization"] = "Bearer " + token
    try:
        connection.request("POST", "/v1/chat", json.dumps({"message": message}), headers)
        response = connection.getresponse()
        raw = response.read(8193)
        if len(raw) > 8192:
            raise RuntimeError("Oversize gateway response")
        return response.status, json.loads(raw)
    finally:
        connection.close()


def validate_response(kind, status, data):
    if not isinstance(data, dict):
        return False
    if kind == "auth":
        return status == 401 and data.get("error") == "unauthorized"
    if (status != 200 or not isinstance(data.get("requestId"), str)
            or not re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
                                data["requestId"])):
        return False
    reply = data.get("reply")
    if not isinstance(reply, str):
        return False
    if kind == "price":
        return "Seul l'audit est gratuit" in reply and "prestations sont sur devis" in reply
    if kind == "excel":
        return reply.startswith("AutoFlow peut") and "audit gratuit" in reply and "?" in reply
    return False


def verify_service():
    uid = pwd.getpwnam(NAME).pw_uid
    if run("systemctl", "is-enabled", UNIT) != "enabled":
        raise RuntimeError("Service is not enabled")
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if SOCKET_PATH.exists() and run("systemctl", "is-active", UNIT) == "active":
            break
        time.sleep(0.3)
    else:
        raise RuntimeError("Service socket not ready")
    directory = SOCKET_PATH.parent.lstat()
    metadata = SOCKET_PATH.lstat()
    if (not stat.S_ISDIR(directory.st_mode) or directory.st_uid != uid
            or stat.S_IMODE(directory.st_mode) != 0o700
            or not stat.S_ISSOCK(metadata.st_mode) or metadata.st_uid != uid
            or (stat.S_IMODE(metadata.st_mode) & 0o077)):
        raise RuntimeError("Socket ownership or permissions incorrect")
    token_meta = TOKEN_PATH.lstat()
    if not stat.S_ISREG(token_meta.st_mode) or token_meta.st_uid != 0 or stat.S_IMODE(token_meta.st_mode) != 0o600:
        raise RuntimeError("Secret permissions incorrect")
    token = TOKEN_PATH.read_text().strip()
    print("Service systemd actif et active au demarrage : OK", flush=True)
    print("Socket Unix prive et secret root-only : OK", flush=True)
    cases = [
        ("auth", "test sans jeton", None, "Refus sans jeton"),
        ("price", "Combien coûte AutoFlow ?", token, "Regles tarifaires"),
        ("excel", "Je perds du temps à relancer mes devis Excel.", token, "Ollama"),
    ]
    for kind, message, value, label in cases:
        started = time.monotonic()
        status, data = request(message, value)
        ok = validate_response(kind, status, data)
        print(f"{label} : {'OK' if ok else 'ECHEC'} | HTTP {status} | {time.monotonic()-started:.2f} s", flush=True)
        if not ok:
            raise RuntimeError("Service validation failed at " + kind)
    if run("docker", "inspect", "--format", "{{.State.Running}}", "n8n") != "true":
        raise RuntimeError("Existing n8n is not running")
    print("n8n de production toujours actif : OK", flush=True)


def install():
    if os.geteuid() != 0 or sys.platform != "linux" or sys.argv[1:] != ["--apply"]:
        raise RuntimeError("Run as VPS root with explicit --apply")
    os.umask(0o077)
    payloads = {name: source(name) for name in ("gateway.py", "staging_backend.py", UNIT)}
    if staging_preflight.main() != 0:
        raise RuntimeError("Preflight failed; no installation attempted")
    if not Path("/usr/sbin/nologin").is_file():
        raise RuntimeError("nologin unavailable")
    unit_written = False
    stage = "account"
    try:
        run("useradd", "--system", "--user-group", "--no-create-home",
            "--home-dir", "/nonexistent", "--shell", "/usr/sbin/nologin", NAME)
        print("Compte systeme dedie : OK", flush=True)
        stage = "files"
        CODE.mkdir(mode=0o755)
        CODE.chmod(0o755)  # root-owned executable code, readable by the service account
        CONFIG.mkdir(mode=0o700)
        for name in ("gateway.py", "staging_backend.py"):
            exclusive_write(CODE / name, payloads[name], 0o644)
            (CODE / name).chmod(0o644)
        exclusive_write(TOKEN_PATH, (secrets.token_urlsafe(32) + "\n").encode(), 0o600)
        exclusive_write(UNIT_PATH, payloads[UNIT], 0o644)
        unit_written = True
        UNIT_PATH.chmod(0o644)
        print("Fichiers et secret generes sans affichage : OK", flush=True)
        stage = "unit"
        run("systemd-analyze", "verify", str(UNIT_PATH), timeout=30)
        run("systemctl", "daemon-reload")
        run("systemctl", "enable", "--now", UNIT, timeout=45)
        stage = "validation"
        verify_service()
    except BaseException:
        print("Installation interrompue a l'etape : " + stage, flush=True)
        if unit_written:
            try:
                run("systemctl", "disable", "--now", UNIT, timeout=55)
                print("Service Archi arrete et desactive ; fichiers conserves.", flush=True)
            except (OSError, subprocess.SubprocessError):
                print("Arret automatique non confirme. Verifier uniquement " + UNIT, flush=True)
        raise
    print("INSTALLATION BACKEND STAGING VALIDEE ; relais absent, aucun port public.", flush=True)


if __name__ == "__main__":
    try:
        install()
    except (RuntimeError, OSError, subprocess.SubprocessError, ValueError, KeyboardInterrupt) as exc:
        # Never print raw subprocess stdout/stderr or any token.
        print("ECHEC :", str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__, flush=True)
        sys.exit(1)

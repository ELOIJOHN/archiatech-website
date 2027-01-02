"""Install ONLY the approved private staging TLS relay, after backend validation."""
import json
import os
from pathlib import Path
import pwd
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import uuid

NAME = "archi-staging"
NETWORK = NAME + "-net"
RELAY = NAME + "-relay"
CODE = Path("/opt") / NAME
CONFIG = Path("/etc") / NAME
TLS = CONFIG / "tls"
SOCKET = Path("/var/lib") / NAME / "socket"
TOKEN = CONFIG / "gateway-token"
UNIT = NAME + ".service"
HERE = Path(__file__).resolve().parent


def run(*args, capture=True, timeout=30):
    return subprocess.run(args, check=True, text=True, timeout=timeout,
                          stdout=subprocess.PIPE if capture else None,
                          stderr=subprocess.PIPE if capture else None).stdout


def docker(*args, capture=True, timeout=30):
    value = run("docker", *args, capture=capture, timeout=timeout)
    return value.strip() if value is not None else ""


def secure_dir(path, uid, mode):
    metadata = path.lstat()
    return (stat.S_ISDIR(metadata.st_mode) and metadata.st_uid == uid
            and stat.S_IMODE(metadata.st_mode) == mode)


def write_new(path, data, mode=0o600):
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, mode)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)
    path.chmod(mode)


def source(name):
    path = HERE / name
    if not path.exists():
        path = HERE.parent / name
    metadata = path.lstat()
    if not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != 0:
        raise RuntimeError("Unsafe source: " + name)
    return path.read_bytes()


def checked_preflight():
    if os.geteuid() != 0 or sys.platform != "linux" or sys.argv[1:] != ["--apply"]:
        raise RuntimeError("Run as VPS root with explicit --apply")
    if run("systemctl", "is-active", UNIT).strip() != "active":
        raise RuntimeError("Backend staging is not active")
    if run("systemctl", "is-enabled", UNIT).strip() != "enabled":
        raise RuntimeError("Backend staging is not enabled")
    account = pwd.getpwnam(NAME)
    uid, gid = account.pw_uid, account.pw_gid
    if uid == 0 or not secure_dir(CODE, 0, 0o755) or not secure_dir(CONFIG, 0, 0o700):
        raise RuntimeError("Unexpected installation permissions")
    if not secure_dir(SOCKET, uid, 0o700):
        raise RuntimeError("Private socket directory not ready")
    sock = (SOCKET / "gateway.sock").lstat()
    tok = TOKEN.lstat()
    if (not stat.S_ISSOCK(sock.st_mode) or sock.st_uid != uid or stat.S_IMODE(sock.st_mode) & 0o077
            or not stat.S_ISREG(tok.st_mode) or tok.st_uid != 0 or stat.S_IMODE(tok.st_mode) != 0o600):
        raise RuntimeError("Socket or token permissions incorrect")
    if os.path.lexists(TLS) or os.path.lexists(CODE / "relay.js"):
        raise RuntimeError("TLS path or relay code already present; no overwrite")
    if NETWORK in docker("network", "ls", "--format", "{{.Name}}").splitlines():
        raise RuntimeError("Staging network already exists")
    if RELAY in docker("ps", "-a", "--format", "{{.Names}}").splitlines():
        raise RuntimeError("Staging relay already exists")
    if docker("network", "inspect", "archi-lab-net", "--format", "{{.Internal}} {{len .Containers}}") != "true 0":
        raise RuntimeError("Lab network not empty")
    if docker("ps", "-a", "--filter", "label=archiatech.lab", "--format", "{{.Names}}"):
        raise RuntimeError("Lab containers remain")
    if docker("inspect", "--format", "{{.State.Running}}", "n8n") != "true":
        raise RuntimeError("Existing n8n is not running")
    image = docker("inspect", "--format", "{{.Image}}", "n8n")
    if not image.startswith("sha256:") or docker("image", "inspect", "--format", "{{.Id}}", image) != image:
        raise RuntimeError("Existing local image not available")
    docker("network", "inspect", "bridge")
    print("Preflight relais : OK ; backend actif, noms libres, n8n actif.", flush=True)
    return uid, gid, image


def issue_certificates(root, gid):
    root.mkdir(mode=0o700)
    relay = root / "relay"
    relay.mkdir(mode=0o700)
    # CA key remains root-only and is never mounted into a container.
    run("openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "365",
        "-subj", "/CN=ArchiaTech staging CA", "-keyout", str(root / "ca.key"),
        "-out", str(root / "ca.crt"), "-addext", "basicConstraints=critical,CA:TRUE",
        "-addext", "keyUsage=critical,keyCertSign,cRLSign")
    run("openssl", "req", "-new", "-newkey", "rsa:2048", "-nodes",
        "-subj", "/CN=" + RELAY, "-keyout", str(relay / "server.key"),
        "-out", str(root / "server.csr"))
    extension = root / "extensions.cnf"
    write_new(extension, ("basicConstraints=critical,CA:FALSE\n"
                          "keyUsage=critical,digitalSignature,keyEncipherment\n"
                          "extendedKeyUsage=serverAuth\nsubjectAltName=DNS:" + RELAY + "\n").encode())
    run("openssl", "x509", "-req", "-in", str(root / "server.csr"),
        "-CA", str(root / "ca.crt"), "-CAkey", str(root / "ca.key"), "-CAcreateserial",
        "-days", "30", "-extfile", str(extension), "-out", str(relay / "server.crt"))
    run("openssl", "verify", "-CAfile", str(root / "ca.crt"), "-verify_hostname",
        RELAY, str(relay / "server.crt"))
    run("openssl", "x509", "-checkend", "604800", "-noout", "-in", str(relay / "server.crt"))
    for name in ("server.key", "server.crt"):
        path = relay / name
        os.chown(path, 0, gid)
        path.chmod(0o640)
    (root / "ca.key").chmod(0o600)
    (root / "ca.crt").chmod(0o600)
    os.chown(relay, 0, gid)
    relay.chmod(0o750)


def mount(path, dest):
    return ["--mount", f"type=bind,source={path},target={dest},readonly"]


def common(uid, gid):
    return ["--pull=never", "--user", f"{uid}:{gid}", "--cap-drop=ALL",
            "--security-opt=no-new-privileges", "--read-only",
            "--pids-limit=64", "--memory=256m", "--cpus=1", "--entrypoint", "node"]


def cleanup_test(label):
    ids = docker("ps", "-aq", "--filter", "label=archiatech.staging-test=" + label).split()
    for identifier in ids:
        docker("rm", "-f", identifier)
    if docker("ps", "-aq", "--filter", "label=archiatech.staging-test=" + label):
        raise RuntimeError("Temporary client cleanup incomplete")


def test_relay(uid, gid, image, ip, client_source, suffix):
    args = common(uid, gid)
    with tempfile.TemporaryDirectory(prefix="archi-stage-check-") as tmp:
        root = Path(tmp)
        inside, outside = root / "inside", root / "outside"
        inside.mkdir(mode=0o700)
        outside.mkdir(mode=0o700)
        for directory in (inside, outside):
            write_new(directory / "client.js", client_source, 0o640)
        write_new(inside / "ca.crt", (TLS / "ca.crt").read_bytes(), 0o640)
        write_new(inside / "token", TOKEN.read_bytes(), 0o640)
        for directory in (inside, outside):
            for file in directory.iterdir():
                os.chown(file, 0, gid)
            os.chown(directory, 0, gid)
            directory.chmod(0o750)
        root.chmod(0o711)
        try:
            docker("run", "--rm", *args, "--name", NAME + "-client-" + suffix,
                   "--label", "archiatech.staging-test=" + suffix, "--network", NETWORK,
                   "-e", "ARCHI_RELAY_HOST=" + RELAY,
                   *mount(inside, "/client"), image, "/client/client.js",
                   capture=False, timeout=100)
            docker("run", "--rm", *args, "--name", NAME + "-outside-" + suffix,
                   "--label", "archiatech.staging-test=" + suffix, "--network", "bridge",
                   *mount(outside, "/client"), image, "/client/client.js", "outside", ip,
                   capture=False, timeout=20)
        finally:
            cleanup_test(suffix)


def install():
    os.umask(0o077)
    uid, gid, image = checked_preflight()
    client_source, relay_source = source("network_client.js"), source("network_relay.js")
    suffix = uuid.uuid4().hex[:12]
    label_key = "archiatech.staging-install"
    stage = "certificates"
    try:
        issue_certificates(TLS, gid)
        write_new(CODE / "relay.js", relay_source, 0o644)
        print("CA privee 365 j et certificat serveur 30 j : OK", flush=True)
        stage = "network"
        docker("network", "create", "--driver", "bridge", "--internal",
               "--label", label_key + "=" + suffix, NETWORK)
        if docker("network", "inspect", NETWORK, "--format", "{{.Internal}} {{len .Containers}}") != "true 0":
            raise RuntimeError("Unexpected staging network settings")
        stage = "relay"
        docker("run", "-d", *common(uid, gid), "--name", RELAY,
               "--label", label_key + "=" + suffix, "--restart", "unless-stopped",
               "--network", NETWORK, "--network-alias", RELAY,
               *mount(TLS / "relay", "/relay"), *mount(SOCKET, "/socket"),
               *mount(CODE / "relay.js", "/app/relay.js"),
               image, "/app/relay.js")
        for _ in range(50):
            if "Relay TLS ready" in docker("logs", RELAY):
                break
            time.sleep(0.2)
        else:
            raise RuntimeError("Relay not ready")
        info = json.loads(docker("inspect", RELAY))[0]
        networks = info["NetworkSettings"]["Networks"]
        if (set(networks) != {NETWORK} or info["HostConfig"]["PortBindings"]
                or info["HostConfig"]["RestartPolicy"]["Name"] != "unless-stopped"
                or not info["State"]["Running"]):
            raise RuntimeError("Unexpected relay configuration")
        ip = networks[NETWORK]["IPAddress"]
        print("Relais prive actif, aucun port hote, redemarrage automatique : OK", flush=True)
        stage = "tests"
        test_relay(uid, gid, image, ip, client_source, suffix)
        if run("systemctl", "is-active", UNIT).strip() != "active" or docker(
                "inspect", "--format", "{{.State.Running}}", "n8n") != "true":
            raise RuntimeError("Backend or existing n8n not running")
        print("Backend Archi et n8n de production actifs : OK", flush=True)
    except BaseException:
        print("Installation relais interrompue a l'etape : " + stage, flush=True)
        # Roll back only resources owned by this invocation. Keep keys/files for diagnosis.
        try:
            cleanup_test(suffix)
            ids = docker("ps", "-aq", "--filter", "label=" + label_key + "=" + suffix).split()
            for identifier in ids:
                docker("rm", "-f", identifier)
            nets = docker("network", "ls", "--filter", "label=" + label_key + "=" + suffix,
                          "--format", "{{.ID}}").splitlines()
            for identifier in nets:
                docker("network", "rm", identifier)
            print("Relais et reseau crees par ce test retires ; fichiers conserves.", flush=True)
        except (OSError, subprocess.SubprocessError, RuntimeError):
            print("Nettoyage non confirme ; verifier uniquement les ressources archi-staging.", flush=True)
        raise
    print("INSTALLATION RELAIS STAGING VALIDEE ; aucun n8n rattache.", flush=True)


if __name__ == "__main__":
    try:
        install()
    except (RuntimeError, ValueError, OSError, subprocess.SubprocessError, KeyboardInterrupt) as exc:
        print("ECHEC :", str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__, flush=True)
        sys.exit(1)

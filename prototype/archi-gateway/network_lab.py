"""One-shot private Docker HTTPS lab. Run only on VPS1 after review."""
import json
import os
import pathlib
import pwd
import secrets
import shutil
import signal
import socketserver
import subprocess
import sys
import tempfile
import time
import uuid

NETWORK = "archi-lab-net"
ALIAS = "archi-lab-relay"
HERE = pathlib.Path(__file__).resolve().parent


def backend():
    import gateway
    root = pathlib.Path.cwd()
    token = (root / "token").read_text().strip()
    path = root.parent / "socket" / "gateway.sock"
    os.umask(0o077)
    with socketserver.UnixStreamServer(str(path), gateway.Handler) as server:
        server.gateway = gateway.Gateway(token)
        server.serve_forever()


def run(args, *, capture=False, timeout=30):
    return subprocess.run(args, check=True, text=True, timeout=timeout,
                          stdout=subprocess.PIPE if capture else None,
                          stderr=subprocess.PIPE if capture else None).stdout


def docker(*args, capture=True, timeout=30):
    return run(["docker", *args], capture=capture, timeout=timeout)


def write_private(path, data, uid, gid):
    path.write_text(data)
    path.chmod(0o600)
    os.chown(path, uid, gid)


def copy_owned(source, target, uid, gid):
    shutil.copyfile(source, target)
    target.chmod(0o600)
    os.chown(target, uid, gid)


def certs(root, relay, client, uid, gid):
    commands = [
        ["req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
         "-subj", "/CN=Archi temporary lab CA", "-keyout", str(root / "ca.key"),
         "-out", str(root / "ca.crt"), "-addext", "basicConstraints=critical,CA:TRUE",
         "-addext", "keyUsage=critical,keyCertSign,cRLSign"],
        ["req", "-new", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN=" + ALIAS,
         "-keyout", str(relay / "server.key"), "-out", str(root / "server.csr")],
    ]
    ext = root / "extensions.cnf"
    ext.write_text("basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature,keyEncipherment\n"
                   "extendedKeyUsage=serverAuth\nsubjectAltName=DNS:" + ALIAS + "\n")
    commands.append(["x509", "-req", "-in", str(root / "server.csr"), "-CA", str(root / "ca.crt"),
                     "-CAkey", str(root / "ca.key"), "-CAcreateserial", "-days", "1",
                     "-extfile", str(ext), "-out", str(relay / "server.crt")])
    for command in commands:
        run(["openssl", *command], capture=True)
    copy_owned(root / "ca.crt", client / "ca.crt", uid, gid)
    for file in ("server.key", "server.crt"):
        (relay / file).chmod(0o600)
        os.chown(relay / file, uid, gid)


def lab(with_n8n=False):
    if os.geteuid() != 0:
        raise RuntimeError("Run from VPS root terminal for Docker orchestration")
    if with_n8n:
        mem = pathlib.Path("/proc/meminfo").read_text()
        available = next(int(line.split()[1]) for line in mem.splitlines()
                         if line.startswith("MemAvailable:"))
        if available < 4 * 1024 * 1024:
            raise RuntimeError("Less than 4 GiB of RAM available; postpone n8n test")
    config = json.loads(docker("network", "inspect", NETWORK))[0]
    if not config.get("Internal") or config.get("Driver") != "bridge" or config.get("Containers"):
        raise RuntimeError("Dedicated lab network must be internal, bridge and empty")
    image = docker("inspect", "--format", "{{.Image}}", "n8n").strip()
    if not image.startswith("sha256:"):
        raise RuntimeError("Cannot identify existing n8n image")
    docker("image", "inspect", image)
    docker("network", "inspect", "bridge")
    account = pwd.getpwnam("nobody")
    uid, gid = account.pw_uid, account.pw_gid
    if uid == 0:
        raise RuntimeError("Invalid unprivileged user")
    suffix = uuid.uuid4().hex[:12]
    relay_name = "archi-lab-relay-" + suffix
    client_name = "archi-lab-client-" + suffix
    outside_name = "archi-lab-outside-" + suffix
    n8n_name = "archi-lab-n8n-" + suffix
    common = ["--pull=never", "--rm", "--user", f"{uid}:{gid}", "--cap-drop=ALL",
              "--security-opt=no-new-privileges", "--read-only", "--pids-limit=64",
              "--memory=256m", "--cpus=1", "--label", "archiatech.lab=" + suffix,
              "--entrypoint", "node"]
    def mount(path, dest):
        return ["--mount", f"type=bind,source={path},target={dest},readonly"]
    process = None
    with tempfile.TemporaryDirectory(prefix="archi-net-lab-") as tmp:
        root = pathlib.Path(tmp)
        for directory in ("backend", "socket", "relay", "client", "outside"):
            path = root / directory
            path.mkdir(mode=0o700)
        backend_dir, relay, client = root / "backend", root / "relay", root / "client"
        for name in ("gateway.py", "network_lab.py"):
            copy_owned(HERE / name, backend_dir / name, uid, gid)
        copy_owned(HERE / "network_relay.js", relay / "relay.js", uid, gid)
        copy_owned(HERE / "network_client.js", client / "client.js", uid, gid)
        # Negative test gets neither token nor certificate nor mounted socket.
        copy_owned(HERE / "network_client.js", root / "outside" / "client.js", uid, gid)
        token = secrets.token_urlsafe(32)
        write_private(backend_dir / "token", token, uid, gid)
        write_private(client / "token", token, uid, gid)
        certs(root, relay, client, uid, gid)
        if with_n8n:
            copy_owned(HERE / "n8n_workflow.json", client / "workflow.json", uid, gid)
            copy_owned(HERE / "n8n_lab_runner.cjs", client / "n8n_runner.cjs", uid, gid)
            credentials = [{
                "id": "archiLabHeader01",
                "name": "Archi LAB temporaire",
                "type": "httpHeaderAuth",
                "data": {"name": "Authorization", "value": "Bearer " + token},
            }]
            write_private(client / "credentials.json", json.dumps(credentials), uid, gid)
        # Root owns all populated directories; grant traversal/read only after
        # finishing root file writes. Only the socket directory is writable.
        for directory in ("backend", "relay", "client", "outside"):
            path = root / directory
            os.chown(path, 0, gid)
            path.chmod(0o750)
        os.chown(root / "socket", uid, gid)
        root.chmod(0o711)
        try:
            process = subprocess.Popen([sys.executable, str(backend_dir / "network_lab.py"), "--backend"],
                                       cwd=backend_dir, user=uid, group=gid, extra_groups=[],
                                       env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8",
                                            "PYTHONDONTWRITEBYTECODE": "1"}, start_new_session=True)
            socket_path = root / "socket" / "gateway.sock"
            for _ in range(50):
                if socket_path.exists():
                    break
                if process.poll() is not None:
                    raise RuntimeError("Backend exited")
                time.sleep(0.1)
            else:
                raise RuntimeError("Backend not ready")
            docker("run", "-d", *common, "--name", relay_name, "--network", NETWORK,
                   "--network-alias", ALIAS, *mount(relay, "/relay"),
                   *mount(root / "socket", "/socket"), image, "/relay/relay.js")
            for _ in range(50):
                if "Relay TLS ready" in docker("logs", relay_name):
                    break
                time.sleep(0.2)
            else:
                raise RuntimeError("Relay not ready")
            info = json.loads(docker("inspect", relay_name))[0]
            networks = info["NetworkSettings"]["Networks"]
            if set(networks) != {NETWORK} or info["HostConfig"]["PortBindings"]:
                raise RuntimeError("Unexpected network or published ports")
            ip = networks[NETWORK]["IPAddress"]
            print("Relais prive, aucun port hote publie : OK", flush=True)
            docker("run", *common, "--name", client_name, "--network", NETWORK,
                   *mount(client, "/client"), image, "/client/client.js", capture=False, timeout=100)
            if with_n8n:
                n8n_args = [arg for arg in common if not arg.startswith(("--memory=", "--pids-limit="))]
                n8n_args += ["--memory=1g", "--pids-limit=128",
                             "--tmpfs", f"/tmp:rw,nosuid,nodev,size=512m,uid={uid},gid={gid},mode=0700"]
                settings = {
                    "HOME": "/tmp", "N8N_USER_FOLDER": "/tmp/archi-n8n",
                    "DB_TYPE": "sqlite", "NODE_EXTRA_CA_CERTS": "/client/ca.crt",
                    "N8N_DIAGNOSTICS_ENABLED": "false", "N8N_VERSION_NOTIFICATIONS_ENABLED": "false",
                    "N8N_TEMPLATES_ENABLED": "false", "N8N_PERSONALIZATION_ENABLED": "false",
                    "N8N_LOG_LEVEL": "info", "N8N_LOG_OUTPUT": "console", "N8N_ENFORCE_SETTINGS_FILE_PERMISSIONS": "true",
                    "N8N_SSRF_PROTECTION_ENABLED": "true",
                    "N8N_SSRF_ALLOWED_HOSTNAMES": ALIAS,
                }
                env_args = [arg for key, value in settings.items() for arg in ("-e", key + "=" + value)]
                print("Demarrage du n8n jetable (base SQLite neuve, aucun port publie)", flush=True)
                docker("run", *n8n_args, *env_args, "--name", n8n_name, "--network", NETWORK,
                       *mount(client, "/client"), image, "/client/n8n_runner.cjs",
                       capture=False, timeout=400)
            docker("run", *common, "--name", outside_name, "--network", "bridge",
                   *mount(root / "outside", "/client"), image, "/client/client.js", "outside", ip,
                   capture=False, timeout=20)
        finally:
            # Remove only containers carrying this invocation's unique label.
            try:
                # The unique random label limits cleanup to this test.
                ids = docker("ps", "-aq", "--filter", "label=archiatech.lab=" + suffix).split()
                for container_id in ids:
                    docker("rm", "-f", container_id)
                if docker("ps", "-aq", "--filter", "label=archiatech.lab=" + suffix).strip():
                    raise RuntimeError("Lab container cleanup incomplete")
            finally:
                if process is not None and process.poll() is None:
                    os.killpg(process.pid, signal.SIGTERM)
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        os.killpg(process.pid, signal.SIGKILL)
                        process.wait()
    print("Test termine ; conteneurs et secrets temporaires supprimes.", flush=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["--backend"]:
        backend()
    else:
        try:
            if sys.argv[1:] not in ([], ["--n8n"]):
                raise RuntimeError("Unknown argument")
            lab(with_n8n=sys.argv[1:] == ["--n8n"])
        except (RuntimeError, subprocess.SubprocessError, OSError) as exc:
            print("Test echoue :", str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__, flush=True)
            print("Verifier les conteneurs temporaires : docker ps -a --filter label=archiatech.lab", flush=True)
            sys.exit(1)

"""One-shot real n8n workflow against the already installed private staging relay."""
import json
import os
from pathlib import Path
import pwd
import stat
import subprocess
import sys
import tempfile
import uuid

import staging_relay_install as relay
from staging_restart_test import validate_identity

LAB_URL = "https://archi-lab-relay:18443/v1/chat"
STAGING_URL = "https://archi-staging-relay:18443/v1/chat"


def adapt_workflow(data):
    workflow = json.loads(data)
    if workflow.get("active") is not False or len(workflow.get("nodes", [])) != 3:
        raise RuntimeError("Unexpected workflow activation or nodes")
    nodes = workflow["nodes"]
    if nodes[0].get("type") != "n8n-nodes-base.manualTrigger":
        raise RuntimeError("Unexpected workflow trigger")
    for node in nodes[1:]:
        p = node.get("parameters", {})
        if (node.get("type") != "n8n-nodes-base.httpRequest" or p.get("url") != LAB_URL
                or p.get("method") != "POST" or p.get("genericAuthType") != "httpHeaderAuth"
                or p.get("options", {}).get("allowUnauthorizedCerts")
                or p.get("options", {}).get("redirect", {}).get("redirect", {}).get("followRedirects") is not False
                or node.get("credentials", {}).get("httpHeaderAuth", {}).get("id") != "archiLabHeader01"
                or set(json.loads(p.get("jsonBody", "{}"))) != {"message"}):
            raise RuntimeError("Unexpected HTTP node configuration")
        p["url"] = STAGING_URL
    workflow["name"] = "Archi 2.0 PREPRODUCTION - test temporaire"
    return workflow


def inspect(name):
    return json.loads(relay.docker("inspect", name))[0]


def run():
    if os.geteuid() != 0 or sys.platform != "linux" or sys.argv[1:] != ["--test"]:
        raise RuntimeError("Run as VPS root with explicit --test")
    os.umask(0o077)
    memory = Path("/proc/meminfo").read_text()
    available = int(next(line.split()[1] for line in memory.splitlines()
                         if line.startswith("MemAvailable:")))
    if available < 4 * 1048576:
        raise RuntimeError("Less than 4 GiB available; postpone n8n test")
    if relay.run("systemctl", "is-active", relay.UNIT).strip() != "active":
        raise RuntimeError("Backend staging is not active")
    container = inspect(relay.RELAY)
    network = json.loads(relay.docker("network", "inspect", relay.NETWORK))[0]
    if not validate_identity(container, network):
        raise RuntimeError("Unexpected permanent relay/network; no test started")
    n8n_before = inspect("n8n")
    if not n8n_before["State"]["Running"]:
        raise RuntimeError("Production n8n not running")
    image = n8n_before["Image"]
    if not image.startswith("sha256:") or relay.docker("image", "inspect", "--format", "{{.Id}}", image) != image:
        raise RuntimeError("Local image unavailable")
    account = pwd.getpwnam(relay.NAME)
    uid, gid = account.pw_uid, account.pw_gid
    if uid == 0:
        raise RuntimeError("Invalid service UID")
    token_meta = relay.TOKEN.lstat()
    if not stat.S_ISREG(token_meta.st_mode) or token_meta.st_uid != 0 or stat.S_IMODE(token_meta.st_mode) != 0o600:
        raise RuntimeError("Secret permissions incorrect")
    token = relay.TOKEN.read_text().strip()
    if len(token) < 32:
        raise RuntimeError("Invalid existing token")
    ca = relay.TLS / "ca.crt"
    relay.run("openssl", "verify", "-CAfile", str(ca), "-verify_hostname", relay.RELAY,
              str(relay.TLS / "relay" / "server.crt"))
    relay.run("openssl", "x509", "-checkend", "604800", "-noout",
              "-in", str(relay.TLS / "relay" / "server.crt"))
    workflow = adapt_workflow(relay.source("n8n_workflow.json"))
    runner = relay.source("n8n_lab_runner.cjs")
    suffix = uuid.uuid4().hex[:12]
    print("Preflight : relais permanent, CA, n8n et ressources disponibles : OK", flush=True)
    with tempfile.TemporaryDirectory(prefix="archi-stage-n8n-") as tmp:
        root = Path(tmp)
        client = root / "client"
        client.mkdir(mode=0o700)
        files = {
            "workflow.json": json.dumps(workflow).encode(),
            "n8n_runner.cjs": runner,
            "ca.crt": ca.read_bytes(),
            "credentials.json": json.dumps([{
                "id": "archiLabHeader01", "name": "Archi LAB temporaire", "type": "httpHeaderAuth",
                "data": {"name": "Authorization", "value": "Bearer " + token},
            }]).encode(),
        }
        for name, contents in files.items():
            relay.write_new(client / name, contents, 0o640)
            os.chown(client / name, 0, gid)
        os.chown(client, 0, gid)
        client.chmod(0o750)
        root.chmod(0o711)
        args = [arg for arg in relay.common(uid, gid) if not arg.startswith(("--memory=", "--pids-limit="))]
        args += ["--memory=1g", "--pids-limit=128", "--tmpfs",
                 f"/tmp:rw,nosuid,nodev,size=512m,uid={uid},gid={gid},mode=0700"]
        env = {
            "HOME": "/tmp", "N8N_USER_FOLDER": "/tmp/archi-n8n", "DB_TYPE": "sqlite",
            "NODE_EXTRA_CA_CERTS": "/client/ca.crt", "N8N_DIAGNOSTICS_ENABLED": "false",
            "N8N_VERSION_NOTIFICATIONS_ENABLED": "false", "N8N_TEMPLATES_ENABLED": "false",
            "N8N_PERSONALIZATION_ENABLED": "false", "N8N_LOG_LEVEL": "info",
            "N8N_LOG_OUTPUT": "console", "N8N_ENFORCE_SETTINGS_FILE_PERMISSIONS": "true",
            "N8N_SSRF_PROTECTION_ENABLED": "true", "N8N_SSRF_ALLOWED_HOSTNAMES": relay.RELAY,
        }
        env_args = [arg for key, value in env.items() for arg in ("-e", key + "=" + value)]
        try:
            print("Workflow n8n temporaire vers HTTPS staging permanent ; aucun port publie.", flush=True)
            relay.docker("run", "--rm", *args, *env_args, "--name", "archi-stage-n8n-" + suffix,
                         "--label", "archiatech.staging-test=" + suffix, "--network", relay.NETWORK,
                         *relay.mount(client, "/client"), image, "/client/n8n_runner.cjs",
                         capture=False, timeout=400)
        finally:
            relay.cleanup_test(suffix)
    final = inspect(relay.RELAY)
    final_network = json.loads(relay.docker("network", "inspect", relay.NETWORK))[0]
    n8n_after = inspect("n8n")
    if (not validate_identity(final, final_network)
            or final["Id"] != container["Id"] or final["State"]["StartedAt"] != container["State"]["StartedAt"]
            or not n8n_after["State"]["Running"] or n8n_after["Id"] != n8n_before["Id"]
            or n8n_after["State"]["StartedAt"] != n8n_before["State"]["StartedAt"]):
        raise RuntimeError("Persistent service or production n8n state unexpectedly changed")
    print("Relais permanent et n8n production actifs, aucun redemarrage : OK", flush=True)
    print("RACCORDEMENT N8N PREPRODUCTION VALIDE ; client temporaire supprime.", flush=True)


if __name__ == "__main__":
    try:
        run()
    except (RuntimeError, ValueError, OSError, subprocess.SubprocessError, KeyboardInterrupt) as exc:
        print("TEST NON VALIDE :", str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__, flush=True)
        sys.exit(1)

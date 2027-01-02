"""Approved restart of the private Archi staging backend and relay only."""
import json
import os
import pwd
import stat
import subprocess
import sys
import time
import uuid

import staging_relay_install as relay

UNIT = "archi-staging.service"
NETWORK = "archi-staging-net"
NAME = "archi-staging-relay"
LABEL = "archiatech.staging-install"


def inspect(name):
    return json.loads(relay.docker("inspect", name))[0]


def validate_identity(container, network):
    label = (container.get("Config", {}).get("Labels") or {}).get(LABEL)
    network_label = (network.get("Labels") or {}).get(LABEL)
    attachments = container.get("NetworkSettings", {}).get("Networks") or {}
    return (container.get("Name") == "/" + NAME and container.get("State", {}).get("Running") is True
            and isinstance(label, str) and len(label) == 12 and label == network_label
            and network.get("Name") == NETWORK and network.get("Internal") is True
            and network.get("Driver") == "bridge" and set(attachments) == {NETWORK}
            and len(network.get("Containers") or {}) == 1
            and not container.get("HostConfig", {}).get("PortBindings")
            and container.get("HostConfig", {}).get("RestartPolicy", {}).get("Name") == "unless-stopped")


def run():
    if os.geteuid() != 0 or sys.platform != "linux" or sys.argv[1:] != ["--restart-approved"]:
        raise RuntimeError("Run as VPS root with explicit --restart-approved")
    if relay.run("systemctl", "is-active", UNIT).strip() != "active":
        raise RuntimeError("Backend not active")
    if relay.run("systemctl", "is-enabled", UNIT).strip() != "enabled":
        raise RuntimeError("Backend not enabled")
    initial_pid = relay.run("systemctl", "show", UNIT, "-p", "MainPID", "--value").strip()
    if not initial_pid.isdigit() or initial_pid == "0":
        raise RuntimeError("Invalid initial backend PID")
    initial = inspect(NAME)
    network = json.loads(relay.docker("network", "inspect", NETWORK))[0]
    if not validate_identity(initial, network):
        raise RuntimeError("Unexpected relay or network; refusing restart")
    n8n = inspect("n8n")
    if not n8n.get("State", {}).get("Running"):
        raise RuntimeError("Existing n8n is not running")
    n8n_started = n8n["State"]["StartedAt"]
    client = relay.source("network_client.js")
    account = pwd.getpwnam("archi-staging")
    if account.pw_uid == 0:
        raise RuntimeError("Invalid dedicated UID")
    print("Identite des deux composants et n8n actif : OK", flush=True)

    relay.run("systemctl", "restart", UNIT, timeout=60)
    for _ in range(50):
        try:
            active = relay.run("systemctl", "is-active", UNIT).strip() == "active"
            started_pid = relay.run("systemctl", "show", UNIT, "-p", "MainPID", "--value").strip()
            sock = (relay.SOCKET / "gateway.sock").lstat()
            if (active and started_pid.isdigit() and started_pid not in ("0", initial_pid)
                    and stat.S_ISSOCK(sock.st_mode) and sock.st_uid == account.pw_uid
                    and not stat.S_IMODE(sock.st_mode) & 0o077):
                break
        except (OSError, subprocess.SubprocessError):
            pass
        time.sleep(0.2)
    else:
        raise RuntimeError("Backend not ready after restart")
    print("Backend redemarre, socket prive disponible : OK", flush=True)

    relay.docker("restart", "--time", "10", NAME, timeout=40)
    for _ in range(50):
        now = inspect(NAME)
        net = json.loads(relay.docker("network", "inspect", NETWORK))[0]
        if (validate_identity(now, net) and now["State"]["StartedAt"] != initial["State"]["StartedAt"]
                and "Relay TLS ready" in relay.docker("logs", "--since", now["State"]["StartedAt"], NAME)):
            break
        time.sleep(0.2)
    else:
        raise RuntimeError("Relay not ready after restart")
    print("Relais redemarre, aucun port hote : OK", flush=True)
    ip = now["NetworkSettings"]["Networks"][NETWORK]["IPAddress"]
    relay.test_relay(account.pw_uid, account.pw_gid, now["Image"], ip, client, uuid.uuid4().hex[:12])
    n8n_after = inspect("n8n")
    if (not n8n_after["State"]["Running"] or n8n_after["Id"] != n8n["Id"]
            or n8n_after["State"]["StartedAt"] != n8n_started):
        raise RuntimeError("n8n state unexpectedly changed; investigate separately")
    print("n8n de production toujours actif, aucun redemarrage : OK", flush=True)
    print("REDEMARRAGE CONTROLE VALIDE ; aucun conteneur de production rattache.", flush=True)


if __name__ == "__main__":
    try:
        run()
    except (RuntimeError, ValueError, OSError, subprocess.SubprocessError, KeyboardInterrupt) as exc:
        print("TEST NON VALIDE :", str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__, flush=True)
        print("Ne pas relancer aveuglement ; verifier uniquement les composants Archi.", flush=True)
        sys.exit(1)

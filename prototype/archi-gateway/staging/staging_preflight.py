"""Read-only VPS1 staging preflight. Does not install, write secrets or start services."""
import grp
import http.client
import json
import os
import pathlib
import pwd
import shutil
import subprocess
import sys

NAME = "archi-staging"
NETWORK = "archi-staging-net"
RELAY = "archi-staging-relay"
PATHS = ("/opt/archi-staging", "/etc/archi-staging", "/var/lib/archi-staging",
         "/etc/systemd/system/archi-staging.service")


def command(*args):
    return subprocess.run(args, text=True, capture_output=True, timeout=15, check=True).stdout.strip()


def missing(lookup, name):
    try:
        lookup(name)
    except KeyError:
        return True
    return False


def check_model():
    conn = http.client.HTTPConnection("127.0.0.1", 11434, timeout=5)
    try:
        conn.request("GET", "/api/tags")
        response = conn.getresponse()
        if response.status != 200:
            return False
        raw = response.read(65537)
    finally:
        conn.close()
    if len(raw) > 65536:
        return False
    return any(item.get("name") == "qwen2.5:1.5b"
               for item in json.loads(raw).get("models", []))


def main():
    if os.geteuid() != 0 or sys.platform != "linux":
        print("Executer sur VPS1 depuis le terminal root Linux.")
        return 2
    checks = []

    def report(name, ok):
        checks.append(bool(ok))
        print(f"{name} : {'OK' if ok else 'A VERIFIER'}", flush=True)

    def guarded(name, fn):
        try:
            report(name, fn())
        except (OSError, ValueError, subprocess.SubprocessError, KeyError, TypeError, IndexError, StopIteration):
            report(name, False)

    report("Outils systemd, Docker, OpenSSL, useradd, python3", all(
        shutil.which(tool) for tool in ("systemctl", "systemd-analyze", "docker", "openssl", "useradd", "python3", "ss")))
    guarded("Docker actif", lambda: command("systemctl", "is-active", "docker") == "active")
    guarded("Systemd version avec LoadCredential", lambda: int(command("systemctl", "--version").split()[1]) >= 247)
    report("Compte et groupe de staging libres", missing(pwd.getpwnam, NAME) and missing(grp.getgrnam, NAME))
    for path in PATHS:
        report("Chemin libre " + path, not os.path.lexists(path))
    guarded("Nom de service systemd libre", lambda: command("systemctl", "show", "-p", "LoadState",
                                                            "--value", NAME + ".service") == "not-found")
    guarded("Nom du reseau de staging libre", lambda: NETWORK not in
            command("docker", "network", "ls", "--format", "{{.Name}}").splitlines())
    guarded("Nom du relais libre", lambda: RELAY not in
            command("docker", "ps", "-a", "--format", "{{.Names}}").splitlines())

    def n8n_image():
        info = command("docker", "inspect", "--format", "{{.State.Running}} {{.Image}}", "n8n").split()
        if len(info) != 2 or info[0] != "true" or not info[1].startswith("sha256:"):
            return False
        return command("docker", "image", "inspect", "--format", "{{.Id}}", info[1]) == info[1]

    guarded("n8n production actif et image locale disponible (lecture seule)", n8n_image)
    guarded("Reseau LAB interne et vide", lambda: command("docker", "network", "inspect", "archi-lab-net",
            "--format", "{{.Internal}} {{len .Containers}}") == "true 0")
    guarded("Aucun conteneur temporaire du LAB", lambda: not command("docker", "ps", "-a", "--filter",
            "label=archiatech.lab", "--format", "{{.Names}}"))

    def local_listener():
        listeners = command("ss", "-H", "-ltn", "sport = :11434").splitlines()
        addresses = [line.split()[3] for line in listeners if len(line.split()) >= 5]
        return "127.0.0.1:11434" in addresses and all(address in
            ("127.0.0.1:11434", "[::1]:11434") for address in addresses)

    guarded("Ollama ecoute uniquement sur loopback", local_listener)
    guarded("Modele local qwen2.5:1.5b disponible", check_model)

    def available_memory():
        info = pathlib.Path("/proc/meminfo").read_text()
        available = int(next(line.split()[1] for line in info.splitlines()
                             if line.startswith("MemAvailable:")))
        print(f"RAM disponible : {available / 1048576:.1f} Gio", flush=True)
        return available >= 4 * 1048576

    guarded("Au moins 4 Gio de RAM disponible", available_memory)

    def disk():
        free = shutil.disk_usage("/var/lib").free
        print(f"Espace disque disponible : {free / 1073741824:.1f} Gio", flush=True)
        return free >= 1073741824

    guarded("Au moins 1 Gio disque disponible", disk)
    print(f"Preflight : {sum(checks)}/{len(checks)} ; aucune modification.", flush=True)
    return 0 if all(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())

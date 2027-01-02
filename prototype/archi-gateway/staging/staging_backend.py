"""Private persistent staging backend, configured only by its systemd unit."""
import fcntl
import os
from pathlib import Path
import signal
import socketserver
import stat

from gateway import Gateway, Handler


def secure_directory(path):
    path.mkdir(mode=0o700, exist_ok=True)
    metadata = path.lstat()
    if (not stat.S_ISDIR(metadata.st_mode) or metadata.st_uid != os.getuid()
            or stat.S_IMODE(metadata.st_mode) != 0o700):
        raise RuntimeError("Unsafe staging socket directory")


def remove_stale_socket(path):
    try:
        metadata = path.lstat()
    except FileNotFoundError:
        return
    if not stat.S_ISSOCK(metadata.st_mode) or metadata.st_uid != os.getuid():
        raise RuntimeError("Refusing to remove unexpected file at socket path")
    path.unlink()


def main():
    os.umask(0o077)
    state = Path(os.environ["STATE_DIRECTORY"])
    directory = state / "socket"
    secure_directory(directory)
    token = (Path(os.environ["CREDENTIALS_DIRECTORY"]) / "gateway-token").read_text().strip()
    app = Gateway(token)
    path = directory / "gateway.sock"
    # Serialize instances before touching a stale socket from a prior shutdown.
    flags = os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW
    fd = os.open(directory / "gateway.lock", flags, 0o600)
    with os.fdopen(fd, "w") as lock:
        metadata = os.fstat(lock.fileno())
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != os.getuid():
            raise RuntimeError("Unsafe staging lock")
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        remove_stale_socket(path)
        stop = False

        def request_stop(*_):
            nonlocal stop
            stop = True

        signal.signal(signal.SIGTERM, request_stop)
        signal.signal(signal.SIGINT, request_stop)
        try:
            with socketserver.UnixStreamServer(str(path), Handler) as server:
                server.gateway = app
                server.timeout = 0.5
                print("Archi staging backend ready (Unix socket only)", flush=True)
                while not stop:
                    server.handle_request()
        finally:
            remove_stale_socket(path)


if __name__ == "__main__":
    main()

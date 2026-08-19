"""Prolane launcher - one cross-platform command to set up and run.

Usage:
    python run.py               start the app (realistic vulnerable target)
    python run.py --reseed      delete the local database first, then start (fresh seed)
    python run.py --check       run host detection + preflight checks only, then exit
    python run.py --pentest     print the optional real-hostname (Burp-visible) setup steps

The launcher detects your host, checks the required tools, and installs everything
it safely can (the Python and web dependencies, into a local .venv when needed).
Anything it cannot safely install itself - Node.js, system packages, folder
ownership - it detects and prints the exact commands for your OS/distro, then stops.
It never runs sudo for you. Ctrl-C stops both servers.

Requires Python 3.11+ and Node.js 18.17+ (for Next.js 14). No native tooling? Use
Docker instead: `docker compose up --build`.
"""
import sys

if sys.version_info < (3, 11):
    sys.stderr.write(
        "[prolane] Python 3.11+ is required (found %s).\n"
        "  Install it from https://www.python.org/downloads/ and run again.\n"
        % sys.version.split()[0]
    )
    raise SystemExit(1)

import argparse
import os
import platform
import shutil
import signal
import socket
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
REQ = ROOT / "api" / "requirements.txt"
API_PORT, WEB_PORT = 8081, 8082
IS_WIN = os.name == "nt"
MIN_NODE = (18, 17)
CANARY = ["uvicorn", "fastapi", "jose", "jwt", "bcrypt", "aiosqlite", "httpx", "jinja2", "dotenv", "multipart", "strawberry"]


# --- colored console output (stdlib only; this runs before deps are installed) -

def _enable_color() -> bool:
    if os.environ.get("NO_COLOR") or os.environ.get("PROLANE_NO_COLOR"):
        return False
    if not sys.stdout.isatty():
        return False
    if IS_WIN:
        try:
            import ctypes
            k = ctypes.windll.kernel32
            h = k.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
            mode = ctypes.c_uint32()
            if not k.GetConsoleMode(h, ctypes.byref(mode)):
                return False
            k.SetConsoleMode(h, mode.value | 0x0004)  # ENABLE_VIRTUAL_TERMINAL_PROCESSING
        except Exception:
            return False
    return True


_COLOR = _enable_color()


def _p(code: str) -> str:
    return code if _COLOR else ""


RESET = _p("\033[0m"); BOLD = _p("\033[1m"); DIM = _p("\033[2m")
RED = _p("\033[31m"); GREEN = _p("\033[32m"); YELLOW = _p("\033[33m")
BLUE = _p("\033[34m"); CYAN = _p("\033[36m")


def hdr(msg: str) -> None:
    print("\n%s%s==>%s %s%s%s" % (BOLD, CYAN, RESET, BOLD, msg, RESET))


def ok(msg: str) -> None:
    print("  %s[ OK ]%s %s" % (GREEN, RESET, msg))


def warn(msg: str) -> None:
    print("  %s[WARN]%s %s" % (YELLOW, RESET, msg))


def bad(msg: str) -> None:
    print("  %s[FAIL]%s %s" % (RED, RESET, msg))


def step(msg: str) -> None:
    print("  %s[ .. ]%s %s" % (BLUE, RESET, msg))


def note(msg: str) -> None:
    print("%s%s%s" % (DIM, msg, RESET))


def cmds(lines) -> None:
    for ln in lines:
        col = DIM if ln.strip().startswith("#") else CYAN
        print("      %s%s%s" % (col, ln, RESET))


def die(msg: str, fix=None) -> None:
    print("\n%s%s[prolane] ERROR:%s %s" % (BOLD, RED, RESET, msg))
    if fix:
        cmds(fix)
    raise SystemExit(1)


# --- small process helpers -----------------------------------------------------

def _run(cmd, **kw) -> int:
    return subprocess.run(cmd, **kw).returncode


def _cap(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def _deps_ok(python: str) -> bool:
    return _cap([python, "-c", "import " + ", ".join(CANARY)]).returncode == 0


def _pip_ok(python: str) -> bool:
    return _cap([python, "-m", "pip", "--version"]).returncode == 0


def _venv_ok(python: str) -> bool:
    return _cap([python, "-c", "import venv, ensurepip"]).returncode == 0


def _node_version():
    try:
        v = _cap(["node", "--version"]).stdout.strip().lstrip("v")
        parts = v.split(".")
        return (int(parts[0]), int(parts[1]))
    except (ValueError, IndexError, OSError):
        return None


# --- host detection ------------------------------------------------------------

_FAMILIES = [
    ("debian", {"debian", "ubuntu", "kali", "linuxmint", "raspbian", "pop", "parrot"}, "apt"),
    ("rhel", {"rhel", "centos", "rocky", "almalinux"}, "dnf"),
    ("fedora", {"fedora"}, "dnf"),
    ("arch", {"arch", "manjaro", "endeavouros", "garuda"}, "pacman"),
    ("suse", {"suse", "opensuse", "opensuse-leap", "opensuse-tumbleweed", "sles"}, "zypper"),
    ("alpine", {"alpine"}, "apk"),
]


def _os_release() -> dict:
    data = {}
    p = Path("/etc/os-release")
    if p.exists():
        try:
            for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
                if "=" in line and not line.startswith("#"):
                    key, val = line.split("=", 1)
                    data[key.strip()] = val.strip().strip('"').strip("'")
        except OSError:
            pass
    return data


def _linux_distro():
    d = _os_release()
    did = (d.get("ID", "") or "").lower()
    ids = {did} | set((d.get("ID_LIKE", "") or "").lower().split())
    for fam, keys, pkg in _FAMILIES:
        if ids & keys:
            return d.get("PRETTY_NAME") or did or fam, fam, pkg
    return d.get("PRETTY_NAME") or did or "Linux", "", ""


def _externally_managed() -> bool:
    try:
        import sysconfig
        stdlib = sysconfig.get_paths().get("stdlib")
        return bool(stdlib) and (Path(stdlib) / "EXTERNALLY-MANAGED").exists()
    except Exception:
        return False


def detect_host() -> dict:
    h = {
        "os": platform.system() or "Unknown",
        "arch": platform.machine() or "?",
        "py": platform.python_version(),
        "root": bool(getattr(os, "geteuid", lambda: 1)() == 0),
        "distro": "", "family": "", "pkg": "",
        "extman": _externally_managed(),
        "docker": shutil.which("docker") is not None,
    }
    if h["os"] == "Linux":
        h["distro"], h["family"], h["pkg"] = _linux_distro()
    return h


def print_host(h: dict) -> None:
    hdr("Host")
    label = h["os"] + (" (%s)" % h["distro"] if h["distro"] else "")
    ok("%s, %s, Python %s" % (label, h["arch"], h["py"]))
    if h["root"]:
        warn("running as root - run Prolane as a normal user instead; root-owned files cause permission errors later")
    if h["docker"]:
        note("  (Docker detected: 'docker compose up --build' is an alternative that needs no host Python/Node)")


# --- per-host remediation text (printed, never executed) -----------------------

def hint(h: dict, what: str):
    pkg, osx = h["pkg"], h["os"]
    if what == "python-tools":
        return {
            "apt": ["sudo apt update", "sudo apt install -y python3-venv python3-pip"],
            "dnf": ["sudo dnf install -y python3-pip"],
            "pacman": ["sudo pacman -S --needed python-pip"],
            "zypper": ["sudo zypper install -y python3-pip python3-virtualenv"],
            "apk": ["sudo apk add python3 py3-pip"],
        }.get(pkg, ["Install the python venv + pip packages for your distro, then run again."])
    if what == "node":
        if osx == "Darwin":
            return ["brew install node", "# or use nvm: https://github.com/nvm-sh/nvm"]
        if osx == "Windows":
            return ["winget install OpenJS.NodeJS.LTS", "# or download the LTS installer: https://nodejs.org/"]
        base = list({
            "apt": ["sudo apt install -y nodejs npm"],
            "dnf": ["sudo dnf install -y nodejs npm"],
            "pacman": ["sudo pacman -S --needed nodejs npm"],
            "zypper": ["sudo zypper install -y nodejs npm"],
            "apk": ["sudo apk add nodejs npm"],
        }.get(pkg, ["Install Node.js 18.17+ and npm for your distro."]))
        base.append("# if your distro ships Node < 18.17, use nvm instead: https://github.com/nvm-sh/nvm")
        return base
    if what == "chown":
        if osx == "Windows":
            return ["# Move the project into a folder your user owns (e.g. under your home",
                    "# directory), not a system/protected location, then run again."]
        return ['sudo chown -R "$USER":"$USER" %s' % ROOT,
                "rm -rf %s" % (ROOT / ".venv"),
                "python run.py"]
    return []


def pentest_steps(h: dict):
    api_host = "http://api.prolane.test:8081"
    if h["os"] == "Windows":
        return [
            "# 1. As Administrator, add this line to",
            "#    C:\\Windows\\System32\\drivers\\etc\\hosts",
            "127.0.0.1  prolane.test api.prolane.test",
            "# 2. In web\\.env.local set:",
            "NEXT_PUBLIC_API_ORIGIN=%s" % api_host,
            "# 3. Re-run this launcher    (browse http://prolane.test:8082 through your proxy)",
        ]
    return [
        "# 1. Map the hostnames to localhost (needs sudo):",
        'echo "127.0.0.1  prolane.test api.prolane.test" | sudo tee -a /etc/hosts',
        "# 2. In web/.env.local set:",
        "NEXT_PUBLIC_API_ORIGIN=%s" % api_host,
        "# 3. Re-run this launcher    (browse http://prolane.test:8082 through your proxy)",
    ]


# --- preflight -----------------------------------------------------------------

def preflight(h: dict) -> list:
    """Print a check per requirement. Return a list of (title, fix-lines) blockers
    the launcher cannot fix by itself."""
    hdr("Preflight checks")
    blockers = []

    ok("Python %s (>= 3.11)" % h["py"])

    if os.access(ROOT, os.W_OK):
        ok("project folder is writable")
    else:
        bad("project folder is NOT writable: %s" % ROOT)
        blockers.append(("The project folder is not writable (it was likely cloned or extracted as root).",
                         hint(h, "chown")))

    if not shutil.which("node") or not shutil.which("npm"):
        bad("Node.js / npm not found")
        blockers.append(("Node.js 18.17+ and npm are required (Next.js 14). Install them:", hint(h, "node")))
    else:
        ver = _node_version()
        if ver and ver < MIN_NODE:
            bad("Node.js %d.%d found; 18.17+ required" % ver)
            blockers.append(("Your Node.js is too old (need 18.17+). Upgrade:", hint(h, "node")))
        else:
            ok("Node.js %s" % (".".join(map(str, ver)) if ver else "(version unreadable)"))

    if _deps_ok(sys.executable):
        ok("Python dependencies present")
    elif _pip_ok(sys.executable) and not h["extman"]:
        warn("Python dependencies missing - will pip install them")
    elif _venv_ok(sys.executable):
        warn("Python dependencies missing - will install into a local .venv (%s)"
             % ("externally-managed Python" if h["extman"] else "isolated environment"))
    else:
        bad("cannot install Python dependencies: no usable pip and the venv module is unavailable")
        blockers.append(("Python needs the venv + pip modules to bootstrap. Install them:", hint(h, "python-tools")))

    if not (WEB / "node_modules").exists():
        note("  (web dependencies will be installed on first run)")
    for tgt in (ROOT / "api" / ".env", WEB / ".env.local"):
        if not tgt.exists():
            note("  (%s will be seeded from its .env.example)" % tgt.relative_to(ROOT).as_posix())

    return blockers


# --- provisioning (auto: python deps, web deps, env) ---------------------------

def provision(h: dict) -> str:
    hdr("Provisioning")
    api_py = ensure_python(h)
    ensure_web()
    seed_env()
    check_browser_origin(h)
    return api_py


def ensure_python(h: dict) -> str:
    if _deps_ok(sys.executable):
        ok("Python dependencies already installed")
        return sys.executable
    if not REQ.exists():
        die("api/requirements.txt not found - are you running this from the repo root?")
    if _pip_ok(sys.executable) and not h["extman"]:
        step("installing Python dependencies...")
        if _run([sys.executable, "-m", "pip", "install", "-r", str(REQ)]) == 0 and _deps_ok(sys.executable):
            ok("Python dependencies installed")
            return sys.executable
        warn("direct install did not take (externally-managed Python) - using a local .venv")
    return _install_in_venv(h)


def _install_in_venv(h: dict) -> str:
    venv = ROOT / ".venv"
    vpy = venv / ("Scripts/python.exe" if IS_WIN else "bin/python")
    if not vpy.exists():
        step("creating .venv (isolated environment)...")
        if not os.access(ROOT, os.W_OK):
            die("cannot create .venv - the project folder is not writable:\n    %s" % ROOT, hint(h, "chown"))
        proc = _cap([sys.executable, "-m", "venv", str(venv)])
        if proc.returncode != 0 or not vpy.exists():
            err = ((proc.stderr or "") + (proc.stdout or "")).strip()
            if "Permission denied" in err or "Errno 13" in err:
                die("cannot create .venv - the project folder is not writable:\n    %s" % ROOT, hint(h, "chown"))
            msg = "could not create a virtualenv."
            if err:
                msg += "\n    " + err.splitlines()[-1]
            die(msg, hint(h, "python-tools"))
        ok(".venv created")
    if not _pip_ok(str(vpy)):
        die("the .venv has no pip. Delete the .venv folder and run again.")
    _run([str(vpy), "-m", "pip", "install", "-q", "--upgrade", "pip"])
    step("installing Python dependencies into .venv...")
    if _run([str(vpy), "-m", "pip", "install", "-r", str(REQ)]) != 0 or not _deps_ok(str(vpy)):
        die("failed to install the Python dependencies (check your network), or install manually:",
            ["%s -m pip install -r api/requirements.txt" % vpy])
    ok("Python dependencies installed (.venv)")
    return str(vpy)


def ensure_web() -> None:
    if (WEB / "node_modules").exists():
        ok("web dependencies already installed")
        return
    step("installing web dependencies (first run, may take a minute)...")
    if _run("npm install", cwd=str(WEB), shell=True) != 0:
        die("npm install failed (check your network), or install manually:", ["cd web && npm install"])
    ok("web dependencies installed")


def seed_env() -> None:
    for example, target in [
        (ROOT / "api" / ".env.example", ROOT / "api" / ".env"),
        (WEB / ".env.example", WEB / ".env.local"),
    ]:
        if example.exists() and not target.exists():
            shutil.copyfile(example, target)
            ok("seeded %s" % target.relative_to(ROOT).as_posix())


def _web_env_value(key: str):
    for f in (WEB / ".env.local", WEB / ".env.example"):
        if f.exists():
            for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
                s = line.strip()
                if s.startswith(key + "=") and not s.startswith("#"):
                    return s.split("=", 1)[1].strip().strip('"').strip("'")
    return None


def pentest_ready() -> bool:
    """True when the real-hostname pentest setup is already in place: web/.env.local
    points the browser at a non-localhost host that resolves (the hosts entry exists)."""
    origin = _web_env_value("NEXT_PUBLIC_API_ORIGIN") or ""
    host = origin.split("://", 1)[1].split("/")[0].split(":")[0] if "://" in origin else ""
    if not host or host in ("localhost", "127.0.0.1", "::1"):
        return False
    try:
        socket.gethostbyname(host)
        return True
    except OSError:
        return False


def check_browser_origin(h: dict) -> None:
    """The SPA calls NEXT_PUBLIC_API_ORIGIN from the browser. If that is a custom
    hostname (a pentest setup) that does not resolve, the app will not work until a
    hosts entry is added - so guide the user instead of failing silently."""
    origin = _web_env_value("NEXT_PUBLIC_API_ORIGIN") or ""
    host = origin.split("://", 1)[1].split("/")[0].split(":")[0] if "://" in origin else ""
    if not host or host in ("localhost", "127.0.0.1", "::1"):
        return
    try:
        socket.gethostbyname(host)
        ok("browser API origin %s resolves" % host)
    except OSError:
        warn("web/.env.local points the browser at %s, which does not resolve on this host" % host)
        note("  the app's API calls will fail in the browser until you add a hosts entry (or set it to localhost:8081):")
        cmds(pentest_steps(h))


# --- database reseed -----------------------------------------------------------

def _db_path() -> Path:
    """The database file the API will use (mirrors api/config.py: ROOT / DATABASE_PATH)."""
    name = "prolane.db"
    env = ROOT / "api" / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8", errors="replace").splitlines():
            s = line.strip()
            if s.startswith("DATABASE_PATH=") and not s.startswith("#"):
                name = s.split("=", 1)[1].strip().strip('"').strip("'")
                break
    return ROOT / name


def reseed_db() -> None:
    db = _db_path()
    removed = []
    for p in (db, db.with_name(db.name + "-wal"), db.with_name(db.name + "-shm")):
        if p.exists():
            try:
                p.unlink()
                removed.append(p.name)
            except OSError as exc:
                die("could not delete %s - stop any server still holding it, then retry: %s" % (p.name, exc))
    if removed:
        ok("--reseed: removed %s; a fresh database will be seeded on start" % ", ".join(removed))
    else:
        ok("--reseed: no existing database at %s; a fresh one will be seeded" % db.name)


def free_port(port: int) -> None:
    try:
        if IS_WIN:
            out = subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 "Get-NetTCPConnection -State Listen -LocalPort %d -ErrorAction SilentlyContinue"
                 " | Select-Object -ExpandProperty OwningProcess -Unique" % port],
                capture_output=True, text=True).stdout
            for pid in out.split():
                subprocess.run(["taskkill", "/F", "/T", "/PID", pid.strip()], capture_output=True)
        else:
            out = subprocess.run(
                ["bash", "-c", "lsof -ti tcp:%d 2>/dev/null || fuser %d/tcp 2>/dev/null" % (port, port)],
                capture_output=True, text=True).stdout
            for pid in out.split():
                subprocess.run(["kill", "-9", pid.strip()], capture_output=True)
    except Exception:
        pass


# --- launch --------------------------------------------------------------------

def launch(h: dict, api_py: str, args) -> None:
    hdr("Launching")
    env = dict(os.environ)
    env["PROLANE_NO_BANNER"] = "1"

    step("freeing ports %d/%d if in use..." % (API_PORT, WEB_PORT))
    free_port(API_PORT)
    free_port(WEB_PORT)

    if args.reseed:
        reseed_db()

    api_cmd = [api_py, "-m", "uvicorn", "api.main:app", "--port", str(API_PORT)]

    sys.path.insert(0, str(ROOT))
    from api.banner import render_banner
    runtime = "Local via run.py"
    print(render_banner(
        runtime,
        "http://localhost:%d" % WEB_PORT, "http://localhost:%d" % API_PORT, "Ctrl-C"), flush=True)
    note("  Optional: for a Burp-visible (real-hostname) setup, run  python run.py --pentest")

    flags = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if IS_WIN else {"start_new_session": True}
    try:
        procs = [
            subprocess.Popen(api_cmd, cwd=str(ROOT), env=env, **flags),
            subprocess.Popen("npm run dev", cwd=str(WEB), env=env, shell=True, **flags),
        ]
    except OSError as exc:
        die("could not start the servers: %s" % exc)

    def stop(*_):
        print("\n%s[prolane] stopping...%s" % (DIM, RESET))
        for p in procs:
            try:
                if IS_WIN:
                    subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
                else:
                    os.killpg(os.getpgid(p.pid), signal.SIGTERM)
            except Exception:
                pass
        raise SystemExit(0)

    signal.signal(signal.SIGINT, stop)
    if not IS_WIN:
        signal.signal(signal.SIGTERM, stop)
    try:
        while True:
            for p in procs:
                if p.poll() is not None:
                    print("%s[prolane] a server exited (code %s) - shutting down the other.%s"
                          % (YELLOW, p.returncode, RESET))
                    stop()
            time.sleep(1)
    except KeyboardInterrupt:
        stop()


# --- entrypoint ----------------------------------------------------------------

def main() -> None:
    ap = argparse.ArgumentParser(prog="run.py", description="Prolane launcher")
    ap.add_argument("--reseed", "--fresh", dest="reseed", action="store_true",
                    help="delete the local database before starting so it is re-seeded fresh.")
    ap.add_argument("--check", action="store_true",
                    help="run host detection + preflight checks only, then exit.")
    ap.add_argument("--pentest", action="store_true",
                    help="print the optional real-hostname (Burp-visible) setup steps, then exit.")
    args = ap.parse_args()

    print("%s%sProlane launcher%s" % (BOLD, CYAN, RESET))
    host = detect_host()
    print_host(host)

    if args.pentest:
        if pentest_ready():
            hdr("Pentest setup detected")
            ok("the real-hostname setup is in place - starting Prolane")
            # fall through to the normal launch below
        else:
            hdr("Optional: realistic (Burp-visible) pentest setup")
            note("  Not done automatically. Run these on your host, then re-run this command:")
            cmds(pentest_steps(host))
            note("  See the 'realistic pentest setup' note in the README for details.")
            return

    blockers = preflight(host)
    if blockers:
        hdr("Action needed before Prolane can run")
        for title, fix in blockers:
            bad(title)
            cmds(fix)
        print("\n%sFix the above, then run again:%s  python run.py" % (BOLD, RESET))
        raise SystemExit(1)

    if args.check:
        hdr("Result")
        ok("all preflight checks passed - run 'python run.py' to start Prolane")
        return

    api_py = provision(host)
    launch(host, api_py, args)


if __name__ == "__main__":
    main()

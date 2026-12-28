#!/usr/bin/env python3
# ═══════════════════════════════════════════════════════════════
#   NMAP PRO v2.0 — Network Reconnaissance & Vulnerability Scanner
#   SHADOW HACKERS  ·  Presented by HUSNAIN  ·  Authorized Use Only
#   Pipeline: ARP+Ping Sweep → masscan → nmap deep (-A -sV -O
#             --script vuln) → Banner Grab → Fingerprint → Vuln Report
# ═══════════════════════════════════════════════════════════════

import os, sys, re, json, time, html, shutil, socket, argparse, ipaddress, subprocess, threading
from concurrent.futures import ThreadPoolExecutor, as_completed

IS_WINDOWS = os.name == "nt"
VERSION = "2.0"
FROZEN = getattr(sys, "frozen", False)   # True inside the packaged .exe

# Windows consoles and pipes may default to an encoding that can't print the banner
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

def _bootstrap_deps():
    """Auto-install the Python packages the tool needs, the first time it runs.
    Skip with NMAP_PRO_NO_AUTOINSTALL=1."""
    # In the .exe the packages are bundled, and sys.executable is the .exe itself:
    # running "sys.executable -m pip" there would only start the tool again.
    if FROZEN or os.environ.get("NMAP_PRO_NO_AUTOINSTALL"):
        return
    need = []
    for mod, pkg in (("rich", "rich"), ("scapy", "scapy"), ("nmap", "python-nmap")):
        try:
            __import__(mod)
        except ImportError:
            need.append(pkg)
    if not need:
        return
    print(f"[*] First run: installing Python packages {', '.join(need)} ...", flush=True)
    for args in ([sys.executable, "-m", "pip", "install", "--quiet", *need],
                 [sys.executable, "-m", "pip", "install", "--quiet", "--user", *need],
                 [sys.executable, "-m", "pip", "install", "--quiet", "--break-system-packages", *need]):
        try:
            if subprocess.run(args).returncode == 0:
                print("[+] Packages installed.\n", flush=True)
                return
        except Exception:
            continue
    print("[!] Could not auto-install. Please run:  pip install " + " ".join(need) + "\n", flush=True)

_bootstrap_deps()

try:
    from rich.console import Console, Group
    from rich.table import Table
    from rich.panel import Panel
    from rich.text import Text
    from rich.markup import escape
    from rich.rule import Rule
    from rich.align import Align
    from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn
    from rich.live import Live
    from rich import box
    console = Console(force_terminal=True)
    RICH = True
except ImportError:
    RICH = False

G, R, Y, C, W, M = "\033[92m", "\033[91m", "\033[93m", "\033[96m", "\033[97m", "\033[95m"
D, BOLD = "\033[2m", "\033[1m"
RESET = "\033[0m"

LOGO_TOP = """\
███████╗██╗  ██╗ █████╗ ██████╗  ██████╗ ██╗    ██╗
██╔════╝██║  ██║██╔══██╗██╔══██╗██╔═══██╗██║    ██║
███████╗███████║███████║██║  ██║██║   ██║██║ █╗ ██║
╚════██║██╔══██║██╔══██║██║  ██║██║   ██║██║███╗██║
███████║██║  ██║██║  ██║██████╔╝╚██████╔╝╚███╔███╔╝
╚══════╝╚═╝  ╚═╝╚═╝  ╚═╝╚═════╝  ╚═════╝  ╚══╝╚══╝"""

LOGO_BOTTOM = """\
██╗  ██╗ █████╗  ██████╗██╗  ██╗███████╗██████╗ ███████╗
██║  ██║██╔══██╗██╔════╝██║ ██╔╝██╔════╝██╔══██╗██╔════╝
███████║███████║██║     █████╔╝ █████╗  ██████╔╝███████╗
██╔══██║██╔══██║██║     ██╔═██╗ ██╔══╝  ██╔══██╗╚════██║
██║  ██║██║  ██║╚██████╗██║  ██╗███████╗██║  ██║███████║
╚═╝  ╚═╝╚═╝  ╚═╝ ╚═════╝╚═╝  ╚═╝╚══════╝╚═╝  ╚═╝╚══════╝"""

# Medium block logo for narrower terminals (readable, still hacker-style)
LOGO_TOP_MED = """\
____ _  _ ____ ___  ____ _ _ _
[__  |__| |__| |  \\ |  | | | |
___] |  | |  | |__/ |__| |_|_|"""

LOGO_BOTTOM_MED = """\
_  _ ____ ____ _  _ ____ ____ ____
|__| |__| |    |_/  |___ |__/ [__
|  | |  | |___ | \\_ |___ |  \\ ___]"""

# Plain, always-readable fallback for very narrow terminals
LOGO_SMALL = "===[  S H A D O W   H A C K E R S  ]==="
LOGO_MIN_WIDTH = 60   # the big block logo needs about this many columns
LOGO_MED_WIDTH = 40   # below this, fall back to the one-line text logo

# Neon glow: bright cyan → electric magenta down the logo lines
NEON_TOP = ["#00f0ff", "#19e0ff", "#36d6ff", "#8ab4ff", "#c07bff", "#d26bff"]
NEON_BOTTOM = ["#00ffa3", "#2bf7be", "#56f0d4", "#8fe8e6", "#b6def2", "#d9d6ff"]

def neon_text(art, colors):
    """Colour each line of ASCII art with its own neon shade, for a glowing hacker look."""
    t = Text(justify="center", no_wrap=True)
    lines = art.split("\n")
    for i, line in enumerate(lines):
        t.append(line + ("\n" if i < len(lines) - 1 else ""), style=f"bold {colors[i % len(colors)]}")
    return t

TAGLINE = "Network Recon  ·  Fingerprinting  ·  Vulnerability Analysis"
FEATURES = ["ARP + Ping Discovery", "masscan Port Sweep", "nmap -A + NSE vuln",
            "Banner Grabbing", "Device Fingerprint", "CVE Lookup (NVD)",
            "CCTV / Printer / TV Finder", "UPnP Discovery", "HTML / TXT / JSON",
            "Scan Diff", "CLI Options", "Offline Mode"]

CONF_STYLE = {"Confirmed": "bold green", "Likely": "bold yellow", "Possible": "yellow", "Unknown": "dim"}

SEV_STYLE = {"CRITICAL": "bold white on red", "HIGH": "bold red", "MEDIUM": "bold yellow",
             "LOW": "bold cyan", "INFO": "dim white"}

def status(msg, level="info"):
    icons = {"info": ("[*]", "cyan"), "ok": ("[+]", "green"), "warn": ("[!]", "yellow"),
             "err": ("[-]", "red"), "vuln": ("[!!]", "bold red"), "hack": ("[#]", "magenta")}
    icon, cname = icons[level]
    ts = time.strftime("%H:%M:%S")
    if RICH:
        console.print(f"[dim]{ts}[/dim] [bold {cname}]{icon.replace('[', chr(92) + '[')}[/] {msg}")
    else:
        c = {"cyan": C, "green": G, "yellow": Y, "red": R, "bold red": R, "magenta": M}[cname]
        print(f"{D}{ts}{RESET} {c}{icon}{RESET} {msg}")

def phase(num, title):
    """Section divider printed at the start of every scan phase."""
    if RICH:
        console.print()
        console.print(Rule(f"[bold green] PHASE {num} [/][bold white]· {title} [/]",
                           style="green", align="left"))
    else:
        print(f"\n{G}{BOLD}── PHASE {num} · {title} {'─' * max(0, 50 - len(title))}{RESET}")

def run_with_spinner(label, func, *args, **kwargs):
    """Run a slow blocking task in a background thread while showing a live animated
    spinner with an elapsed-time counter, so the tool never looks frozen. Returns func's result."""
    result, error = {}, {}
    def worker():
        try: result["v"] = func(*args, **kwargs)
        except BaseException as e: error["e"] = e
    th = threading.Thread(target=worker, daemon=True); th.start()
    t0 = time.time()
    if RICH and sys.stdout.isatty():
        frames = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
        with Live(console=console, refresh_per_second=12, transient=True) as live:
            i = 0
            while th.is_alive():
                el = int(time.time() - t0); mm, ss = divmod(el, 60)
                live.update(Text.from_markup(
                    f"   [bold #00f0ff]{frames[i % len(frames)]}[/] [white]{label}[/]  "
                    f"[dim]elapsed {mm}:{ss:02d}[/]"))
                i += 1; time.sleep(0.08)
    else:
        # Not a live terminal (piped / logged): print once, no repeated lines to avoid spam
        print(f"   [~] {label} ...", flush=True)
        th.join()
        print(f"   [+] done in {int(time.time() - t0)}s", flush=True)
    th.join()
    if "e" in error: raise error["e"]
    return result.get("v")

def boot_sequence(enabled=True):
    """Short hacker-style boot animation before the banner. Skipped when output is not a
    real terminal, with --no-intro, or in a non-UTF terminal."""
    if not enabled or not sys.stdout.isatty():
        return
    lines = [
        ("Initializing SHADOW HACKERS engine", "ok"),
        ("Loading recon modules", "ok"),
        ("Arming nmap / masscan / NSE scripts", "ok"),
        ("Linking NVD CVE intelligence feed", "ok"),
        ("Calibrating device fingerprint database", "ok"),
        ("Access granted — welcome, operator", "hack"),
    ]
    col = {"ok": G, "hack": M}
    glyphs = r"01<>/|=+*#"
    for text, lvl in lines:
        if RICH:
            console.print(f"[dim]  [ [/][bold green]■[/][dim] ] [/][white]{text}[/]", end="")
        else:
            sys.stdout.write(f"{D}  [ {G}■{D} ] {W}{text}{RESET}")
        sys.stdout.flush()
        import random
        for _ in range(10):
            sys.stdout.write(" " + random.choice(glyphs)); sys.stdout.flush(); time.sleep(0.012)
        if RICH:
            console.print("  [bold green]OK[/]")
        else:
            print(f"  {G}OK{RESET}")
        time.sleep(0.04)
    print()

def print_banner():
    if RICH:
        logo = Text(justify="center")
        if console.width >= LOGO_MIN_WIDTH:
            logo.append_text(neon_text(LOGO_TOP, NEON_TOP))
            logo.append("\n")
            logo.append_text(neon_text(LOGO_BOTTOM, NEON_BOTTOM))
        elif console.width >= LOGO_MED_WIDTH:
            logo.append_text(neon_text(LOGO_TOP_MED, NEON_TOP))
            logo.append("\n")
            logo.append_text(neon_text(LOGO_BOTTOM_MED, NEON_BOTTOM))
        else:
            logo = Text(LOGO_SMALL, style="bold #00f0ff", justify="center")
        # Feature checklist adapts to the terminal width (3, 2 or 1 column)
        width = console.width
        ncol = 3 if width >= 92 else 2 if width >= 64 else 1
        if ncol == 1:
            # Narrow terminal: one short line instead of the checklist, so the banner stays small
            feats = Text.from_markup(f"[green]✓[/] [white]{len(FEATURES)} modules loaded[/]  "
                                     f"[dim]·  -h for options[/]", justify="center")
        else:
            feats = Table.grid(padding=(0, 3))
            for _ in range(ncol): feats.add_column(no_wrap=True)
            for i in range(0, len(FEATURES), ncol):
                feats.add_row(*[f"[#00ffa3]✓[/] [white]{f}[/]" for f in FEATURES[i:i + ncol]])
        body = Group(
            Align.center(logo),
            Text(""),
            Align.center(Text(TAGLINE, style="bold #d26bff", justify="center")),
            Align.center(Text.from_markup(
                f"[dim]v{VERSION}  ·  [/][bold #00f0ff]Presented by[/] "
                f"[bold #d26bff underline]HUSNAIN[/]")),
            Text(""),
            Align.center(feats),
        )
        console.print(Panel(body, border_style="#00f0ff", box=box.DOUBLE,
                            subtitle="[dim]for authorized security testing only[/]",
                            padding=(1, 2), expand=False))
    else:
        print(f"{C}{BOLD}{LOGO_TOP}{RESET}")
        print(f"{M}{BOLD}{LOGO_BOTTOM}{RESET}")
        print(f"\n{M}{BOLD}{TAGLINE.center(56)}{RESET}")
        print(f"{D}v{VERSION} · {C}Presented by{RESET} {M}{BOLD}HUSNAIN{RESET}")
        print(f"{D}For authorized security testing only{RESET}\n")

# ─────────────────────────── SETUP ───────────────────────────
def is_admin():
    if IS_WINDOWS:
        try:
            import ctypes
            return ctypes.windll.shell32.IsUserAnAdmin() != 0
        except Exception:
            return False
    return os.geteuid() == 0

def require_root():
    if is_admin():
        return
    if IS_WINDOWS:
        status("Administrator rights needed — right-click the terminal and 'Run as administrator'.", "warn")
        sys.exit(1)
    status("Root required — restarting with sudo...", "warn")
    os.execvp("sudo", ["sudo", sys.executable] + sys.argv)

def check_deps():
    missing = []
    for mod, pip in [("scapy", "scapy"), ("nmap", "python-nmap")]:
        try: __import__(mod)
        except ImportError: missing.append(f"pip install {pip}")
    if not shutil.which("nmap"):
        status("'nmap' is required but not found — install it from https://nmap.org/download (Windows) "
               "or 'sudo apt install nmap -y' (Linux)", "err")
        missing.append("nmap")
    for binary, apt in [("masscan", "masscan"), ("arp-scan", "arp-scan")]:
        if not shutil.which(binary):
            note = "not available on Windows; nmap is used instead" if IS_WINDOWS else f"install: sudo apt install {apt} -y"
            status(f"'{binary}' not found (optional) — {note}", "warn")
    if missing:
        for m in missing: status(f"missing: {m}", "err")
        sys.exit(1)

def get_local_info():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80)); ip = s.getsockname()[0]
    except OSError:
        ip = "127.0.0.1"
    finally:
        s.close()
    return ip, str(ipaddress.ip_network(ip + "/24", strict=False))

# ─────────────────── PHASE 1: DEVICE DISCOVERY ───────────────────
def arp_sweep(network):
    from scapy.all import ARP, Ether, srp
    devices = {}
    targets = [str(h) for h in ipaddress.ip_network(network).hosts()]

    def probe(ip):
        ans, _ = srp(Ether(dst="ff:ff:ff:ff:ff:ff") / ARP(pdst=ip), timeout=1.5, verbose=False)
        return (ip, ans[0][1].hwsrc) if ans else None

    with ThreadPoolExecutor(max_workers=128) as ex:
        for r in as_completed([ex.submit(probe, ip) for ip in targets]):
            if r.result(): devices[r.result()[0]] = r.result()[1]

    # arp-scan (if available) — gives more reliable MAC/vendor info
    if shutil.which("arp-scan"):
        try:
            iface = get_iface()
            out = subprocess.run(["arp-scan", "--localnet", "--interface", iface],
                                 capture_output=True, text=True, timeout=60)
            for line in out.stdout.splitlines():
                m = re.match(r"([\d.]+)\s+([0-9a-fA-F:]{17})\s+(.*)", line)
                if m:
                    ip, mac, vendor = m.groups()
                    devices.setdefault(ip, mac)
                    ARP_VENDORS[ip] = vendor.strip()
        except Exception:
            pass
    return sorted(devices.items(), key=lambda x: [int(o) for o in x[0].split(".")])

ARP_VENDORS = {}

def get_iface():
    try:
        out = subprocess.run(["ip", "route"], capture_output=True, text=True).stdout
        m = re.search(r"default via [\d.]+ dev (\S+)", out)
        return m.group(1) if m else "eth0"
    except Exception:
        return "eth0"

def ping_sweep_alive(network):
    """ICMP alive-host double-check (catches devices that ARP may miss)."""
    alive = set()
    def ping(ip):
        cmd = ["ping", "-n", "1", "-w", "1000", ip] if IS_WINDOWS else ["ping", "-c", "1", "-W", "1", ip]
        r = subprocess.run(cmd,
                           capture_output=True)
        if r.returncode == 0: alive.add(ip)
    hosts = [str(h) for h in ipaddress.ip_network(network).hosts()]
    with ThreadPoolExecutor(max_workers=128) as ex:
        list(ex.map(ping, hosts))
    return alive

def is_random_mac(mac):
    """Locally administered MAC = randomized 'private Wi-Fi address' (most modern phones)."""
    try: return bool(int(mac.split(":")[0], 16) & 0x02)
    except (ValueError, AttributeError, IndexError): return False

def get_vendor(mac, ip):
    known = re.sub(r"\s*\(DUP: \d+\)", "", ARP_VENDORS.get(ip, "")).strip()
    if known and not known.lower().startswith("(unknown"): return known
    if mac and is_random_mac(mac): return "Random/private MAC (phone or privacy mode)"
    if not mac or mac == "?" or len(mac) < 8: return "Unknown"
    try:
        import urllib.request
        prefix = mac.replace(":", "").upper()[:6]
        with urllib.request.urlopen(urllib.request.Request(
                f"https://api.macvendors.com/{prefix}",
                headers={"User-Agent": "NmapPro/2.0"}), timeout=5) as r:
            return r.read().decode().strip()
    except Exception:
        return "Lookup failed/offline"

def get_hostname(ip):
    try: return socket.gethostbyaddr(ip)[0]
    except Exception: return "N/A"

# ─────────────────── PHASE 2: masscan TURBO SWEEP ───────────────────
def masscan_sweep(ip):
    """Ultra-fast full 65535-port sweep — then hand only the open ports to nmap."""
    if not shutil.which("masscan"): return None
    try:
        iface_ip, network = get_local_info()
        out = subprocess.run(
            ["masscan", ip, "-p", "1-65535", "--rate=1000",
             "--source-ip", iface_ip, "--wait=3", "--open-only"],
            capture_output=True, text=True, timeout=300)
        ports = sorted(set(int(m.group(1)) for m in
                           re.finditer(r"Discovered open port (\d+)/tcp", out.stdout)))
        return ports
    except Exception:
        return None

# ─────────────────── PHASE 3: nmap DEEP SCAN (-A) ───────────────────
def nmap_deep(ip, target_ports=None, fast=False):
    import nmap
    nm = nmap.PortScanner()
    res = {"ports": [], "os": "Unknown", "os_class": "", "mac": "",
           "scripts": {}, "vulns": [], "trace": [], "hostnames": []}
    port_arg = ",".join(str(p) for p in target_ports) if target_ports else "1-65535"
    # If masscan did the full sweep, nmap only scans the open ports (FAST)
    if target_ports: port_arg = f"-p{port_arg}"
    else: port_arg = "--top-ports 1000" if fast else "-p-"
    args = f"-A -sV -Pn -T4 --script=default,vuln,banner {port_arg}"
    try:
        nm.scan(ip, arguments=args, timeout=1800)
    except nmap.PortScannerError as e:
        status(f"nmap error ({ip}): {e}", "err")
        return res
    if ip not in nm.all_hosts(): return res

    host = nm[ip]
    res["hostnames"] = [h.get("name") for h in host.get("hostname", []) if h.get("name")]
    osmatches = host.get("osmatch", [])
    if osmatches:
        best = osmatches[0]
        res["os"] = f"{best.get('name','?')} ({best.get('accuracy','?')}% accuracy)"
        oc = host.get("os_class", [])
        if oc: res["os_class"] = f"{oc[0].get('osfamily','')} {oc[0].get('osgen','')} [{oc[0].get('type','')}]"
    if host.get("mac"): res["mac"] = host["mac"]

    for proto in host.all_protocols():
        for port in sorted(host[proto].keys()):
            s = host[proto][port]
            if s.get("state") != "open": continue
            entry = {"port": port, "service": s.get("name", "?"),
                     "product": s.get("product", ""), "version": s.get("version", ""),
                     "extrainfo": s.get("extrainfo", ""),
                     "cpe": s.get("cpe", ""), "scripts": dict(s.get("script", {}))}
            res["ports"].append(entry)
            for sname, sout in s.get("script", {}).items():
                if "VULNERABLE" in sout or "CVE-" in sout:
                    res["vulns"].append(f"[NSE] Port {port} [{sname}]: {sout.splitlines()[0]}")
                res["scripts"][f"{port}/{sname}"] = sout[:300]
    return res

# ─────────────────── PHASE 4: BANNER GRABBING ───────────────────
GRAB_PORTS = {21, 22, 23, 25, 80, 110, 143, 443, 445, 3306, 3389, 5900, 8080, 8443, 9100}
def grab_banner(ip, port):
    try:
        s = socket.socket(); s.settimeout(3)
        s.connect((ip, port))
        if port in (443, 8443):
            import ssl
            ctx = ssl.create_default_context(); ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            s = ctx.wrap_socket(s)
            cert = s.getpeercert(binary_form=False)
            if cert:
                return f"TLS: subject={cert.get('subject','?')}"
        s.sendall(b"HEAD / HTTP/1.1\r\nHost: %b\r\n\r\n" % ip.encode())
        data = s.recv(512).decode(errors="ignore").strip()
        return data.split("\r\n")[0][:100] if data else "(empty banner)"
    except Exception as e:
        return f"(no banner: {type(e).__name__})"
    finally:
        try: s.close()
        except Exception: pass

# ─────────────────── PHASE 5: VULN INTELLIGENCE ───────────────────
SERVICE_VULNS = {
    "ftp":     ("FTP — anonymous login / cleartext creds / brute-force risk", "MEDIUM",
                "Use SFTP, disable anonymous access"),
    "telnet":  ("Telnet — cleartext protocol, trivial MITM", "HIGH",
                "Migrate to SSH immediately"),
    "http":    ("HTTP — default creds, outdated CMS, /admin exposure check", "MEDIUM",
                "HTTPS + firmware update"),
    "https":   ("HTTPS — TLS cert/version audit: check for TLSv1.0/1.1 or weak ciphers", "LOW",
                "Enforce TLSv1.2+"),
    "ssh":     ("SSH LAN-exposed — weak password brute-force risk", "LOW",
                "Key auth, root login disable"),
    "smb":     ("SMB — EternalBlue (MS17-010) on SMBv1, null sessions, share exposure", "HIGH",
                "Patch + SMBv1 disable"),
    "microsoft-ds|netbios": ("NetBIOS/SMB legacy — info-leak and NTLM relay risk", "HIGH",
                "Restrict ports 137-139/445 on the firewall"),
    "ms-wbt-server|rdp":    ("RDP — BlueKeep (CVE-2019-0708) on legacy Windows", "HIGH",
                "NLA enable, patch, strong creds"),
    "mysql|mariadb|postgresql": ("DB network-exposed — default/weak creds risk", "MEDIUM",
                "Localhost bind + strong password"),
    "vnc":     ("VNC — weak/absent auth common, cleartext handshake", "HIGH",
                "SSH tunnel + strong password"),
    "rtsp":    ("RTSP camera — default creds, unauthenticated stream leak", "MEDIUM",
                "Change the camera's default password"),
    "upnp":    ("UPnP — port-mapping abuse risk (router)", "MEDIUM",
                "Disable UPnP on the router"),
    "mongodb": ("MongoDB — unauth access = CRITICAL data leak", "CRITICAL",
                "Auth enable + localhost bind"),
    "redis":   ("Redis unauth — RCE via cron/module load possible", "CRITICAL",
                "requirepass + protected-mode yes"),
    "docker|http-proxy": ("Docker API exposed = container escape/root on host", "CRITICAL",
                "Bind the API to localhost"),
    "ipp|printer": ("IPP/Printer — Print-Nightmare family risk, admin webpanel", "MEDIUM",
                    "Firmware update + ACL"),
    "domain|dns": ("DNS open recursion possible — amplification abuse", "LOW",
                   "Restrict recursion"),
}

PORT_HINTS = {445: "EternalBlue MS17-010 (SMBv1)", 3389: "BlueKeep CVE-2019-0708",
              23: "Cleartext MITM", 21: "Anonymous FTP", 5900: "Weak VNC auth",
              6379: "Redis unauth RCE", 2375: "Docker API root RCE"}

DEFAULT_CREDS = {
    "camera":  [("admin", "admin"), ("admin", "12345"), ("admin", "password")],
    "router":  [("admin", "admin"), ("admin", "password"), ("root", "admin")],
    "ssh":     [("root", "toor")],  # check only, no brute-force
}

def analyze_vulns(ip, res, devtype):
    vulns = []
    for p in res["ports"]:
        svc = f"{p['service']}|{p['product']}".lower()
        for key, (desc, sev, advice) in SERVICE_VULNS.items():
            if any(k in svc for k in key.split("|")):
                vulns.append(f"[{sev}] Port {p['port']} ({p['service']}): {desc} → Fix: {advice}")
                break
        if p["port"] in PORT_HINTS:
            vulns.append(f"[INFO] Port {p['port']}: {PORT_HINTS[p['port']]}")
        # CPE-based version hint
        if p.get("cpe"):
            vulns.append(f"[INFO] CPE {p['cpe']} — CVE search: https://nvd.nist.gov/vuln/search/results?query={p['product']}{p['version']}")
    # Banner-based CVE hint
    for p in res["ports"]:
        if p["product"] and p["version"]:
            vulns.append(f"[INFO] {p['product']} {p['version']} — search 'product version exploit' (exploit-db)")
    return vulns

def classify_device(res, vendor, ports):
    o = (res["os"] + " " + res["os_class"] + " " + vendor).lower()
    pset = {p["port"] for p in ports}
    if "apple" in o or "iphone" in o: return "📱 Apple Device"
    if "android" in o: return "🤖 Android Device"
    if any(x in o for x in ["hikvision","dahua","camera","axis"]): return "📷 IP Camera"
    if any(x in o for x in ["router","mikrotik","openwrt","tp-link","cisco","gateway"]): return "🌐 Router/Gateway"
    if any(x in o for x in ["printer","hp ","canon","epson"]) or 9100 in pset or 631 in pset: return "🖨️ Printer"
    if "windows" in o: return "💻 Windows PC"
    if "linux" in o: return "🐧 Linux Machine"
    if 554 in pset or 8000 in pset or 8554 in pset: return "📷 Likely IP Camera (RTSP)"
    if 22 in pset and not pset & {80,443,3389}: return "🖥️ Server/PC (SSH only)"
    return "❓ Unknown/IoT"

# ─────────────────── PHASE 5a: DEVICE IDENTIFICATION (CCTV / PRINTER / IoT) ───────────────────
# Each clue adds points to a device category. The total decides how sure we are:
#   >= 6 → Confirmed   >= 3 → Likely   >= 1 → Possible
CONF_CONFIRMED, CONF_LIKELY = 6, 3

DEVICE_ICONS = {
    "CCTV Camera": "📷", "CCTV Recorder (DVR/NVR)": "📼", "Printer": "🖨️", "Router / Gateway": "🌐",
    "Wi-Fi Access Point": "📶", "NAS / Storage": "🗄️", "Smart TV / LED / Media": "📺",
    "Game Console": "🎮", "Smart Home / IoT": "💡", "VoIP Phone": "☎️", "Phone / Tablet": "📱",
    "Apple Device": "🍎", "Windows PC": "💻", "Linux / Server": "🐧",
}
DEVICE_GROUPS = {"CCTV Camera": "CCTV", "CCTV Recorder (DVR/NVR)": "CCTV", "Printer": "Printers",
                 "Router / Gateway": "Network", "Wi-Fi Access Point": "Network"}

# (regex, category, points, label). Matched against nmap products, OS, MAC vendor,
# hostnames, HTTP Server/title and RTSP replies.
SIGNATURES = [
    # ── CCTV cameras & recorders ──
    (r"hikvision|dnvrs-webs|app-webs|hikvision-webs|\bhik\b", "CCTV Camera", 6, "Hikvision"),
    (r"dahua|\bdh-(ipc|nvr|xvr)", "CCTV Camera", 6, "Dahua"),
    (r"uniview|\bunv\b", "CCTV Camera", 6, "Uniview"),
    (r"axis (network|communications)|\baxis\b.*camera", "CCTV Camera", 6, "Axis"),
    (r"reolink|ezviz|imou|amcrest|lorex|swann|foscam|wyze|vivotek|hanwha|wisenet|samsung techwin|"
     r"geovision|avtech|cp ?plus|tiandy|milesight|annke|zosi|sricam|vstarcam|yoosee|hiseeu|"
     r"tapo c\d|mobotix|pelco|honeywell.*(camera|nvr)|bosch.*(camera|video)", "CCTV Camera", 6, "camera brand"),
    (r"ip ?cam|network camera|web ?cam|netcam|ipcamera|onvif|camera", "CCTV Camera", 5, "camera keyword"),
    (r"\bnvr\b|\bdvr\b|\bxvr\b|netsurveillance|xmeye|xiongmai|video recorder", "CCTV Recorder (DVR/NVR)", 6, "DVR/NVR"),
    (r"rtsp server responded", "CCTV Camera", 4, "live RTSP video service"),
    # ── Printers ──
    (r"laserjet|officejet|deskjet|designjet|pagewide|hp jetdirect|hp .*printer", "Printer", 6, "HP printer"),
    (r"imageclass|imagerunner|i-sensys|pixma|maxify|selphy|canon.*printer", "Printer", 6, "Canon printer"),
    (r"epson|workforce|ecotank", "Printer", 4, "Epson"),
    (r"brother (industries|hl|mfc|dcp)|\bbrother\b", "Printer", 4, "Brother"),
    (r"kyocera|ricoh|xerox|lexmark|konica|bizhub|sharp mx|oki data|pantum|toshiba tec", "Printer", 5, "printer brand"),
    (r"printer|print server|\bpjl\b", "Printer", 3, "printer keyword"),
    (r"\bipp\b", "Printer", 1, "IPP service"),
    (r"hewlett|hp inc", "Printer", 1, "HP vendor"),
    (r"\bcanon\b", "Printer", 2, "Canon vendor"),
    # ── Network gear ──
    (r"is default gateway", "Router / Gateway", 6, "default gateway"),
    (r"mikrotik|routeros|openwrt|dd-wrt|tomato|pfsense|opnsense|fritz!?box|archer|netgear|linksys|"
     r"tenda|totolink|\bzyxel\b|draytek|huawei.*(hg|router|echolife)|zte.*(zxhn|router)|"
     r"internetgatewaydevice|broadband router|\brouter\b", "Router / Gateway", 5, "router"),
    (r"tp-link|d-link|asus|huawei|zte|cisco|juniper", "Router / Gateway", 2, "network vendor"),
    (r"ubiquiti|unifi|aruba|ruckus|access point|\bwap\b|omada|eap\d", "Wi-Fi Access Point", 5, "access point"),
    # ── Other devices ──
    (r"synology|diskstation|qnap|my ?cloud|readynas|truenas|freenas|\bnas\b|storage-misc", "NAS / Storage", 6, "NAS"),
    (r"smart ?tv|tizen|webos|bravia|roku|chromecast|google cast|fire ?tv|android ?tv|apple ?tv|"
     r"media device|airplay|dlna|kodi|plex", "Smart TV / LED / Media", 5, "TV / media"),
    (r"\[tv\]|led ?tv|ecostar|\btcl\b|hisense|haier|skyworth|changhong|vizio|panasonic viera|philips tv|"
     r"samsung.*(tv|series)|lg.*(tv|webos)|mi tv|android tv|google tv", "Smart TV / LED / Media", 6, "TV brand / model"),
    (r"lg electronics|lg innotek", "Smart TV / LED / Media", 2, "LG vendor"),
    (r"mediarenderer|\bdial\b|dlna", "Smart TV / LED / Media", 3, "UPnP media renderer"),
    (r"upnp.*printer|device:printer", "Printer", 5, "UPnP printer"),
    (r"playstation|xbox|nintendo", "Game Console", 6, "game console"),
    (r"espressif|tuya|shelly|sonoff|tasmota|philips hue|yeelight|xiaomi|amazon (echo|technologies)|"
     r"google home|\bnest\b|\bring\b|broadlink|smartthings|\bwiz\b", "Smart Home / IoT", 4, "smart-home"),
    (r"voip|yealink|grandstream|polycom|snom|cisco ip phone|\bsip\b", "VoIP Phone", 4, "VoIP"),
    (r"iphone|ipad|apple ios", "Phone / Tablet", 5, "iPhone/iPad"),
    (r"android", "Phone / Tablet", 4, "Android"),
    (r"random/private mac", "Phone / Tablet", 2, "private Wi-Fi MAC (typical of phones)"),
    (r"\bapple\b|mac ?os|macbook|imac", "Apple Device", 3, "Apple"),
    (r"windows|microsoft-ds|msrpc|ms-wbt-server", "Windows PC", 4, "Windows"),
    (r"linux|ubuntu|debian|centos|fedora|red ?hat|openssh", "Linux / Server", 2, "Linux"),
    (r"\bcups\b", "Linux / Server", 3, "CUPS (a computer sharing printers)"),
]

# Ports that strongly hint at a device type: port → (category, points, label)
PORT_SIGNS = {
    37777: ("CCTV Recorder (DVR/NVR)", 5, "port 37777 (Dahua DVR protocol)"),
    37778: ("CCTV Recorder (DVR/NVR)", 3, "port 37778 (Dahua)"),
    34567: ("CCTV Recorder (DVR/NVR)", 5, "port 34567 (XMEye/Xiongmai DVR)"),
    34599: ("CCTV Recorder (DVR/NVR)", 3, "port 34599 (XMEye)"),
    8000:  ("CCTV Camera", 1, "port 8000 (Hikvision SDK / web)"),
    554:   ("CCTV Camera", 2, "port 554 (RTSP video stream)"),
    8554:  ("CCTV Camera", 2, "port 8554 (RTSP alt)"),
    10554: ("CCTV Camera", 2, "port 10554 (RTSP alt)"),
    1935:  ("CCTV Camera", 1, "port 1935 (RTMP stream)"),
    9100:  ("Printer", 4, "port 9100 (raw JetDirect printing)"),
    515:   ("Printer", 2, "port 515 (LPD printing)"),
    631:   ("Printer", 1, "port 631 (IPP printing)"),
    5000:  ("NAS / Storage", 1, "port 5000 (Synology/UPnP)"),
    5001:  ("NAS / Storage", 1, "port 5001 (Synology HTTPS)"),
    8008:  ("Smart TV / LED / Media", 2, "port 8008 (Chromecast)"),
    8009:  ("Smart TV / LED / Media", 2, "port 8009 (Chromecast)"),
    5060:  ("VoIP Phone", 2, "port 5060 (SIP)"),
    8001:  ("Smart TV / LED / Media", 3, "port 8001 (Samsung Smart TV API)"),
    8002:  ("Smart TV / LED / Media", 3, "port 8002 (Samsung Smart TV API)"),
    1925:  ("Smart TV / LED / Media", 3, "port 1925 (Philips TV API)"),
    1926:  ("Smart TV / LED / Media", 3, "port 1926 (Philips TV API)"),
    8060:  ("Smart TV / LED / Media", 4, "port 8060 (Roku)"),
    7000:  ("Smart TV / LED / Media", 1, "port 7000 (AirPlay)"),
    6668:  ("Smart Home / IoT", 3, "port 6668 (Tuya smart device)"),
    3389:  ("Windows PC", 3, "port 3389 (RDP)"),
    445:   ("Windows PC", 2, "port 445 (SMB)"),
    62078: ("Phone / Tablet", 4, "port 62078 (iPhone sync)"),
}
IOT_PROBE_PORTS = sorted(set(PORT_SIGNS) | {80, 443, 8080, 8081, 8443, 8888})
HTTP_PORTS = [80, 8080, 8000, 8081, 8888, 443, 8443, 5000, 5001]

# nmap OS-class device types → category
NMAP_TYPES = {"webcam": "CCTV Camera", "printer": "Printer", "broadband router": "Router / Gateway",
              "router": "Router / Gateway", "wap": "Wi-Fi Access Point", "storage-misc": "NAS / Storage",
              "media device": "Smart TV / LED / Media", "phone": "Phone / Tablet",
              "game console": "Game Console", "voip phone": "VoIP Phone", "voip adapter": "VoIP Phone"}

def get_gateway():
    try:
        out = subprocess.run(["ip", "route"], capture_output=True, text=True).stdout
        m = re.search(r"default via ([\d.]+)", out)
        return m.group(1) if m else None
    except Exception:
        return None

def probe_ports(ip, ports, timeout=1.5):
    """Quick TCP-connect check of device-identification ports."""
    def check(port):
        try:
            with socket.create_connection((ip, port), timeout=timeout):
                return port
        except OSError:
            return None
    with ThreadPoolExecutor(max_workers=32) as ex:
        return sorted(p for p in ex.map(check, ports) if p)

def http_probe(ip, port, timeout=4):
    """Read the HTTP Server header and page <title> — cameras/printers usually name themselves here."""
    import http.client, ssl
    try:
        if port in (443, 8443, 5001):
            ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
            conn = http.client.HTTPSConnection(ip, port, timeout=timeout, context=ctx)
        else:
            conn = http.client.HTTPConnection(ip, port, timeout=timeout)
        conn.request("GET", "/", headers={"User-Agent": "Mozilla/5.0 NmapPro/2.0"})
        r = conn.getresponse()
        body = r.read(8192).decode(errors="ignore")
        conn.close()
        title = re.search(r"<title[^>]*>(.*?)</title>", body, re.I | re.S)
        parts = [f"server={r.getheader('Server') or ''}", f"title={title.group(1).strip()[:80] if title else ''}"]
        realm = r.getheader("WWW-Authenticate")
        if realm: parts.append(f"auth={realm[:60]}")
        return " ".join(parts)
    except Exception:
        return ""

def rtsp_probe(ip, port=554, timeout=4):
    """Send an RTSP OPTIONS request: a reply means a live video-stream service (camera/DVR)."""
    try:
        with socket.create_connection((ip, port), timeout=timeout) as s:
            s.settimeout(timeout)
            s.sendall(f"OPTIONS rtsp://{ip}:{port}/ RTSP/1.0\r\nCSeq: 1\r\n\r\n".encode())
            data = s.recv(1024).decode(errors="ignore")
        if data.startswith("RTSP/"):
            srv = re.search(r"Server:\s*(.+)", data, re.I)
            return "rtsp server responded" + (f" server={srv.group(1).strip()}" if srv else "")
    except OSError:
        pass
    return ""

def fingerprint_device(ip, res, vendor, gateway=None, active_probe=True, upnp=None):
    """Work out what a device is (CCTV, printer, router...) and how sure we are."""
    # nmap's OS guess is unreliable when the host has no open ports, so it is not used as evidence then
    os_text = f"{res['os']} {res['os_class']}" if res["ports"] else ""
    sources = [("UPnP/SSDP", upnp or ""), ("MAC vendor", vendor or ""), ("OS", os_text),
               ("hostname", " ".join(res.get("hostnames", [])))]
    for p in res["ports"]:
        sources.append((f"port {p['port']} service",
                        f"{p['service']} {p['product']} {p['version']} {p.get('extrainfo', '')} {p.get('banner', '')}"))
        for sname, sout in p.get("scripts", {}).items():
            if sname in ("http-title", "http-server-header", "rtsp-methods", "upnp-info", "banner"):
                sources.append((f"port {p['port']} {sname}", sout[:300]))
    if gateway and ip == gateway:
        sources.append(("routing table", "is default gateway"))

    open_ports = {p["port"] for p in res["ports"]}
    extra = []
    if active_probe:
        extra = [p for p in probe_ports(ip, [p for p in IOT_PROBE_PORTS if p not in open_ports])]
        open_ports |= set(extra)
        for port in [p for p in HTTP_PORTS if p in open_ports][:3]:
            info = http_probe(ip, port)
            if info: sources.append((f"HTTP :{port}", info))
        for port in (554, 8554, 10554):
            if port in open_ports:
                info = rtsp_probe(ip, port)
                if info: sources.append((f"RTSP :{port}", info))

    scores, evidence = {}, {}
    def add(cat, pts, why):
        if why in evidence.setdefault(cat, []): return
        scores[cat] = scores.get(cat, 0) + pts
        evidence[cat].append(why)

    for rx, cat, pts, label in SIGNATURES:
        for src, text in sources:
            m = re.search(rx, text, re.I)
            if m:
                snip = m.group(0).strip()
                add(cat, pts, f"{label}: '{snip if len(snip) <= 40 else snip[:37] + '...'}' in {src}")
                break
    m = re.search(r"\[([^\]]+)\]", res.get("os_class", "")) if res["ports"] else None
    if m and m.group(1).lower() in NMAP_TYPES:
        add(NMAP_TYPES[m.group(1).lower()], 6, f"nmap OS fingerprint says '{m.group(1)}'")
    for port in sorted(open_ports):
        if port in PORT_SIGNS:
            cat, pts, label = PORT_SIGNS[port]
            add(cat, pts, label + (" — found by probe" if port in extra else ""))

    # A recorder is also CCTV: let camera clues support it and vice versa
    if "CCTV Recorder (DVR/NVR)" in scores and "CCTV Camera" in scores:
        if scores["CCTV Recorder (DVR/NVR)"] >= scores["CCTV Camera"]:
            scores["CCTV Recorder (DVR/NVR)"] += scores.pop("CCTV Camera") // 2
            evidence["CCTV Recorder (DVR/NVR)"] += evidence.pop("CCTV Camera")
        else:
            scores["CCTV Camera"] += scores.pop("CCTV Recorder (DVR/NVR)") // 2
            evidence["CCTV Camera"] += evidence.pop("CCTV Recorder (DVR/NVR)")

    if not scores:
        return {"category": None, "confidence": "Unknown", "score": 0, "evidence": [],
                "extra_ports": extra, "alternatives": []}
    best = max(scores, key=scores.get)
    sc = scores[best]
    conf = "Confirmed" if sc >= CONF_CONFIRMED else "Likely" if sc >= CONF_LIKELY else "Possible"
    alts = [f"{c} ({s})" for c, s in sorted(scores.items(), key=lambda x: -x[1]) if c != best and s >= 2][:2]
    return {"category": best, "confidence": conf, "score": sc, "evidence": evidence[best],
            "extra_ports": extra, "alternatives": alts}

def ssdp_discover(timeout=3):
    """UPnP/SSDP discovery: TVs, printers, routers and cameras announce their name and model.
    Returns {ip: "server=... friendlyName=... manufacturer=... model=... deviceType=..."}."""
    import urllib.request
    msg = ("M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: \"ssdp:discover\"\r\n"
           "MX: 2\r\nST: ssdp:all\r\n\r\n").encode()
    found = {}
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
        s.settimeout(0.5)
        s.sendto(msg, ("239.255.255.250", 1900))
        end = time.time() + timeout
        while time.time() < end:
            try:
                data, (ip, _) = s.recvfrom(4096)
            except socket.timeout:
                continue
            text = data.decode(errors="ignore")
            entry = found.setdefault(ip, {"server": set(), "location": set()})
            for key, rx in (("server", r"^server:\s*(.+)$"), ("location", r"^location:\s*(\S+)$")):
                m = re.search(rx, text, re.I | re.M)
                if m: entry[key].add(m.group(1).strip())
        s.close()
    except OSError:
        return {}
    out = {}
    for ip, entry in found.items():
        parts = [f"server={' | '.join(sorted(entry['server']))}"]
        for loc in sorted(entry["location"])[:2]:
            try:
                with urllib.request.urlopen(loc, timeout=3) as r:
                    xml = r.read(65536).decode(errors="ignore")
                for tag in ("friendlyName", "manufacturer", "modelName", "modelNumber", "deviceType"):
                    m = re.search(rf"<{tag}>(.*?)</{tag}>", xml, re.S)
                    if m: parts.append(f"{tag}={html.unescape(m.group(1).strip())[:60]}")
                break
            except Exception:
                continue
        out[ip] = " ".join(parts)
    return out

def device_label(fp, fallback):
    if not fp["category"]:
        return fallback
    return f"{DEVICE_ICONS.get(fp['category'], '❓')} {fp['category']}"

def device_findings(fp, res):
    """Extra advice for CCTV and printers once they are identified (Likely or Confirmed)."""
    cat, out = fp["category"], []
    if fp["confidence"] not in ("Confirmed", "Likely") or not cat:
        return out
    text = " ".join(fp["evidence"]).lower()
    if cat.startswith("CCTV"):
        out.append("[MEDIUM] CCTV device — check for default passwords (admin/admin, admin/12345, blank), "
                   "update firmware, never port-forward it to the internet → Fix: strong password + firmware update")
        if "hikvision" in text:
            out.append("[INFO] Hikvision: check firmware against CVE-2017-7921 (auth bypass) and CVE-2021-36260 "
                       "(command injection) → https://nvd.nist.gov/vuln/detail/CVE-2021-36260")
        if "dahua" in text or "37777" in text:
            out.append("[INFO] Dahua: check firmware against CVE-2021-33044 / CVE-2021-33045 (login bypass) "
                       "→ https://nvd.nist.gov/vuln/detail/CVE-2021-33044")
        if "xmeye" in text or "xiongmai" in text or "34567" in text:
            out.append("[HIGH] XMEye/Xiongmai DVR — known weak/hard-coded credentials and cloud P2P exposure "
                       "→ Fix: change password, disable cloud/P2P, isolate on its own VLAN")
    elif cat == "Printer":
        out.append("[LOW] Printer — raw port 9100/IPP lets anyone on the LAN print or read device info "
                   "→ Fix: set an admin password, update firmware, restrict to trusted hosts")
    return out

# ─────────────────── PHASE 5c: MANAGEMENT ACCESS (admin links + default creds) ───────────────────
# Ports that usually host a device's admin / login page: port -> scheme
WEB_ADMIN_PORTS = {80: "http", 81: "http", 443: "https", 591: "http", 2082: "http", 2083: "https",
                   7547: "http", 8000: "http", 8008: "http", 8080: "http", 8081: "http",
                   8088: "http", 8443: "https", 8888: "http", 9000: "http", 10000: "https",
                   5000: "http", 5001: "https", 37777: "http"}
OTHER_ADMIN = {23: "telnet", 22: "ssh", 21: "ftp", 3389: "rdp", 5900: "vnc"}

def management_urls(ip, ports):
    """Clickable links to a device's admin interface, built from its open ports.
    The web links open in a browser; telnet/ssh/ftp/rdp/vnc links open the matching app."""
    links, seen = [], set()
    for p in sorted(ports, key=lambda x: x["port"]):
        port, svc = p["port"], (p.get("service") or "").lower()
        scheme = WEB_ADMIN_PORTS.get(port)
        if scheme or "http" in svc:
            scheme = scheme or ("https" if "https" in svc or "ssl" in svc else "http")
            default = (scheme == "http" and port == 80) or (scheme == "https" and port == 443)
            url = f"{scheme}://{ip}" + ("" if default else f":{port}")
            if url not in seen:
                seen.add(url); links.append(("Admin page", url))
        elif port in OTHER_ADMIN:
            sch = OTHER_ADMIN[port]
            url = f"{sch}://{ip}" + ("" if port in (23, 22, 21) else f":{port}")
            if url not in seen:
                seen.add(url); links.append((sch.upper(), url))
    return links

# Small, well-known default logins by device kind — a check, not a wordlist. HTTP Basic Auth only.
DEFAULT_CREDS = {
    "Router / Gateway": [("admin", "admin"), ("admin", "password"), ("admin", ""), ("admin", "1234"),
                         ("root", "admin"), ("user", "user"), ("admin", "admin123")],
    "CCTV Camera": [("admin", "admin"), ("admin", "12345"), ("admin", ""), ("admin", "123456"),
                    ("root", "root"), ("admin", "9999")],
    "CCTV Recorder (DVR/NVR)": [("admin", "admin"), ("admin", "12345"), ("admin", ""), ("admin", "123456"),
                                ("root", "xc3511"), ("888888", "888888")],
    "Printer": [("admin", "admin"), ("admin", ""), ("admin", "1234"), ("admin", "password")],
    "Wi-Fi Access Point": [("admin", "admin"), ("admin", "password"), ("admin", "")],
    "_generic": [("admin", "admin"), ("admin", "password"), ("admin", ""), ("root", "root")],
}

def check_default_creds(ip, port, scheme, category, timeout=5):
    """OPT-IN. Try a short list of each device kind's factory-default logins over HTTP Basic Auth,
    one request each, against the user's OWN device. Returns (user, pass) that worked, or None.
    This only detects HTTP Basic Auth logins; form-based logins are not touched (no brute force)."""
    import urllib.request, urllib.error, base64, ssl
    url = f"{scheme}://{ip}:{port}/"
    ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
    # First check that the page actually asks for HTTP Basic Auth
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "NmapPro/2.0"})
        urllib.request.urlopen(req, timeout=timeout, context=ctx)
        return None  # page opened without auth — nothing to try here
    except urllib.error.HTTPError as e:
        if e.code != 401 or "basic" not in (e.headers.get("WWW-Authenticate", "").lower()):
            return None
    except Exception:
        return None
    for user, pw in DEFAULT_CREDS.get(category, DEFAULT_CREDS["_generic"]):
        token = base64.b64encode(f"{user}:{pw}".encode()).decode()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "NmapPro/2.0",
                                                       "Authorization": f"Basic {token}"})
            r = urllib.request.urlopen(req, timeout=timeout, context=ctx)
            if r.status == 200:
                return (user, pw)
        except urllib.error.HTTPError:
            continue
        except Exception:
            return None
        time.sleep(0.3)
    return None

def default_cred_findings(ip, d):
    """Run the default-credential check on a device's web admin ports (only when --check-default-creds)."""
    out = []
    for label, url in d.get("admin_links", []):
        if not url.startswith(("http://", "https://")):
            continue
        scheme, rest = url.split("://", 1)
        port = int(rest.split(":")[1]) if ":" in rest else (443 if scheme == "https" else 80)
        hit = check_default_creds(ip, port, scheme, d.get("category"))
        if hit:
            shown = f"{hit[0]} / {hit[1] or '(blank)'}"
            out.append(f"[CRITICAL] Default login still works on {url} — '{shown}' → "
                       f"Fix: change this password immediately; anyone on the network can log in and take over the device")
    return out

# ─────────────────── PHASE 5b: CVE INTELLIGENCE (NVD) ───────────────────
NVD_URL = "https://services.nvd.nist.gov/rest/json/cves/2.0"
_CVE_CACHE = {}
_NVD_LAST = [0.0]

def _nvd_get(params, api_key=None):
    """One NVD API request, respecting the public rate limit (5 req / 30 s without a key)."""
    import urllib.request, urllib.parse
    delay = 0.7 if api_key else 6.5
    wait = _NVD_LAST[0] + delay - time.time()
    if wait > 0: time.sleep(wait)
    headers = {"User-Agent": "NmapPro/2.0"}
    if api_key: headers["apiKey"] = api_key
    try:
        req = urllib.request.Request(NVD_URL + "?" + urllib.parse.urlencode(params), headers=headers)
        with urllib.request.urlopen(req, timeout=25) as r:
            return json.loads(r.read().decode())
    except Exception:
        return None
    finally:
        _NVD_LAST[0] = time.time()

def _cvss(metrics):
    """Best CVSS v3/v4 score. Old CVEs with only CVSS v2 are skipped: NVD often matches them
    to every version of a product, which gives false alarms."""
    for key in ("cvssMetricV40", "cvssMetricV31", "cvssMetricV30"):
        for m in metrics.get(key, []):
            data = m.get("cvssData", {})
            if data.get("baseScore") is not None:
                return float(data["baseScore"]), (data.get("baseSeverity") or m.get("baseSeverity") or "").upper()
    return 0.0, ""

def _sev_from_score(score):
    return ("CRITICAL" if score >= 9 else "HIGH" if score >= 7 else
            "MEDIUM" if score >= 4 else "LOW" if score > 0 else "INFO")

def nmap_cpe_to_23(cpe):
    """'cpe:/a:openbsd:openssh:8.2p1' -> 'cpe:2.3:a:openbsd:openssh:8.2p1' (only if it has a version)."""
    if not cpe or not cpe.startswith("cpe:/"): return None
    parts = cpe[5:].split()[0].split(":")
    if len(parts) < 4 or not parts[3]: return None
    return "cpe:2.3:" + ":".join(parts[:4])

def _ver_tuple(v):
    m = re.match(r"v?(\d+(?:\.\d+)*)", (v or "").strip())
    return tuple(int(x) for x in m.group(1).split(".")) if m else None

def _cve_applies(desc, version):
    """Rough check of the CVE text against the service version. True/False, or None if unsure.
    'before 9.3p2' / '5.6 and earlier' give an upper bound; a CVE that only names versions
    of a different major release (e.g. 4.8.0 for a 5.4.5 server) is treated as not applying."""
    ours = _ver_tuple(version)
    if not ours: return None
    bounds = [_ver_tuple(x) for x in re.findall(
        r"(?:before|prior to|through|up to|earlier than|<=?)\s+v?(\d+(?:\.\d+)+)", desc, re.I)]
    bounds += [_ver_tuple(x) for x in re.findall(
        r"(\d+(?:\.\d+)+)\S*\s+and\s+(?:earlier|prior|below|older)", desc, re.I)]
    bounds = [b for b in bounds if b]
    if bounds:
        return ours <= max(bounds) or any(b[0] == ours[0] for b in bounds)
    named = [_ver_tuple(x) for x in re.findall(r"\b(\d+\.\d+(?:\.\d+)*)\b", desc)]
    named = [n for n in named if n and n[0] < 1000]
    if named:
        return any(n[0] == ours[0] for n in named)
    return None

def lookup_cves(product, version, cpe=None, api_key=None, limit=5):
    """Known CVEs for a service version, highest CVSS first. Returns [] when offline."""
    cpe23 = nmap_cpe_to_23(cpe)
    if cpe23:
        key, params, method = cpe23, {"virtualMatchString": cpe23, "resultsPerPage": 2000}, "cpe"
    elif product and version:
        q = f"{product} {version}"
        key, params, method = q.lower(), {"keywordSearch": q, "resultsPerPage": 2000}, "keyword"
    else:
        return []
    if key in _CVE_CACHE: return _CVE_CACHE[key]
    data = _nvd_get(params, api_key)
    out = []
    for item in (data or {}).get("vulnerabilities", []):
        c = item.get("cve", {})
        if c.get("vulnStatus") == "Rejected": continue
        score, sev = _cvss(c.get("metrics", {}))
        if not score: continue
        if version and _cve_applies(next((d["value"] for d in c.get("descriptions", [])
                                          if d.get("lang") == "en"), ""), version) is False:
            continue
        desc = next((d["value"] for d in c.get("descriptions", []) if d.get("lang") == "en"), "")
        out.append({"id": c.get("id", "?"), "score": score, "severity": sev or _sev_from_score(score),
                    "summary": desc, "match": method})
    out.sort(key=lambda x: x["score"], reverse=True)
    _CVE_CACHE[key] = out[:limit]
    return _CVE_CACHE[key]

def cve_intel(res, api_key=None):
    """Look up every versioned service on a host. Returns (vuln strings, structured CVE list)."""
    lines, found = [], []
    for p in res["ports"]:
        if not (p.get("cpe") or (p.get("product") and p.get("version"))): continue
        for c in lookup_cves(p.get("product"), p.get("version"), p.get("cpe"), api_key):
            tag = "" if c["match"] == "cpe" else " (keyword match)"
            lines.append(f"[{c['severity']}] Port {p['port']} {p['product']} {p['version']}: "
                         f"{c['id']} (CVSS {c['score']}){tag} — {c['summary'][:110]} "
                         f"→ https://nvd.nist.gov/vuln/detail/{c['id']}")
            found.append(dict(c, port=p["port"], product=p["product"], version=p["version"]))
    return lines, found

# ─────────────────── PHASE 6: REPORTING ───────────────────
def severity_of(v):
    return ("CRITICAL" if "CRITICAL" in v else "HIGH" if "[HIGH]" in v
            else "MEDIUM" if "[MEDIUM]" in v else "LOW" if "[LOW]" in v else "INFO")

def show_device(d):
    if RICH:
        t = Table(box=box.SIMPLE, show_header=False, pad_edge=False)
        t.add_column(style="bold cyan", min_width=12); t.add_column(style="white")
        for k, v in [("IP", d["ip"]), ("MAC", d["mac"]), ("Vendor", d["vendor"]),
                     ("Hostname", ", ".join(d["hostnames"]) or d["hostname"]),
                     ("Device Type", d["type"]), ("OS", d["os"]),
                     ("OS Class", d["os_class"] or "N/A")]:
            t.add_row(k, escape(str(v)))
        conf = d.get("confidence", "Unknown")
        t.add_row("Confidence", f"[{CONF_STYLE.get(conf, 'white')}]{conf}[/]")
        for i, ev in enumerate(d.get("evidence", [])[:5]):
            t.add_row("Evidence" if i == 0 else "", f"[dim]• {escape(ev)}[/]")
        if d.get("alternatives"):
            t.add_row("Could also be", "[dim]" + escape(", ".join(d["alternatives"])) + "[/]")
        if d.get("extra_ports"):
            t.add_row("Probe ports", ", ".join(map(str, d["extra_ports"])))
        for i, (lbl, url) in enumerate(d.get("admin_links", [])):
            t.add_row("Open / manage" if i == 0 else "", f"[link={url}][bold cyan underline]{escape(url)}[/][/]")
        console.print(Panel(t, title=f"[bold bright_green] TARGET {d['ip']} [/]",
                            title_align="left", border_style="green", box=box.ROUNDED, expand=False))
        if d["ports"]:
            pt = Table(title="Open Ports / Services", box=box.ROUNDED, title_style="bold green",
                       title_justify="left", border_style="green", header_style="bold green")
            pt.add_column("Port", style="bold bright_green", justify="right")
            pt.add_column("Service", style="cyan")
            pt.add_column("Product", style="white", overflow="fold")
            pt.add_column("Version", style="yellow", overflow="fold")
            pt.add_column("Banner / NSE", style="dim white", overflow="fold")
            for p in d["ports"]:
                extra = p.get("banner", "") or ("; ".join(p.get("scripts", {}).keys()) or "")
                pt.add_row(f"{p['port']}/tcp", escape(p["service"]), escape(p["product"]),
                           escape(p["version"]), escape(extra[:60]))
            console.print(pt)
        else:
            status("No open TCP ports found (firewalled/stealth device).", "warn")
        if d["vulns"]:
            vt = Table(title=f"Vulnerabilities ({len(d['vulns'])})", box=box.ROUNDED,
                       title_style="bold red", title_justify="left",
                       border_style="red", header_style="bold red")
            vt.add_column("#", style="dim", justify="right")
            vt.add_column("Severity", justify="center", no_wrap=True)
            vt.add_column("Finding", style="white", overflow="fold")
            for i, v in enumerate(d["vulns"], 1):
                sev = severity_of(v)
                vt.add_row(str(i), f"[{SEV_STYLE[sev]}] {sev} [/]",
                           escape(v.replace(f"[{sev}]", "").strip()))
            console.print(vt)
        else:
            status("No obvious vulnerabilities found — device looks hardened. ✔", "ok")
    else:
        print(f"{G}{'─'*70}{RESET}")
        print(f"{G}{BOLD}TARGET {d['ip']}{RESET}")
        for k, v in [("IP", d["ip"]), ("MAC", d["mac"]), ("Vendor", d["vendor"]),
                     ("Type", d["type"]), ("OS", d["os"])]:
            print(f"  {C}{k:12}:{RESET} {W}{v}{RESET}")
        print(f"  {C}{'Confidence':12}:{RESET} {W}{d.get('confidence', 'Unknown')}{RESET}")
        for ev in d.get("evidence", [])[:5]: print(f"  {D}  • {ev}{RESET}")
        for lbl, url in d.get("admin_links", []): print(f"  {C}{'Open':12}:{RESET} {B}{url}{RESET}")
        for p in d["ports"]:
            print(f"  {G}{p['port']:>5}/tcp{RESET}  {p['service']}  {p['product']} {p['version']}")
        for v in d["vulns"]: print(f"  {R}[VULN]{RESET} {v}")
        print()

def save_reports(devices, base):
    txt, js = base + ".txt", base + ".json"
    with open(txt, "w") as f:
        f.write(f"NMAP PRO v{VERSION} — Scan Report  ({time.strftime('%Y-%m-%d %H:%M:%S')})\n"
                f"SHADOW HACKERS · Presented by HUSNAIN\n{'='*75}\n\n")
        for d in devices:
            f.write(f"IP: {d['ip']}  MAC: {d['mac']}  Vendor: {d['vendor']}\n"
                    f"Type: {d['type']}  ({d.get('confidence', 'Unknown')})  OS: {d['os']}  Class: {d['os_class']}\n")
            for ev in d.get("evidence", []): f.write(f"  evidence: {ev}\n")
            for lbl, url in d.get("admin_links", []): f.write(f"  {lbl}: {url}\n")
            for p in d["ports"]:
                f.write(f"  {p['port']}/tcp {p['service']} {p['product']} {p['version']}\n")
            f.write("VULNS:\n")
            for v in d["vulns"]: f.write(f"  {v}\n")
            f.write("-"*75 + "\n\n")
    with open(js, "w") as f:
        json.dump(devices, f, indent=2, default=str)
    return [txt, js]

def give_back_to_user(paths):
    """Reports are written as root under sudo; hand them back to the real user."""
    uid, gid = os.environ.get("SUDO_UID"), os.environ.get("SUDO_GID")
    if IS_WINDOWS or not uid or os.geteuid() != 0: return
    for path in paths:
        try: os.chown(path, int(uid), int(gid or uid))
        except OSError: pass

# ─────────────────── HTML REPORT ───────────────────
HTML_CSS = """
:root{--bg:#0b0f0c;--card:#121a14;--line:#1f2d22;--fg:#d7e3da;--dim:#7f9486;--acc:#39ff88;
--crit:#ff3b5c;--high:#ff7a45;--med:#ffc53d;--low:#40a9ff;--info:#8c9a90}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);
font:14px/1.5 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
.wrap{max-width:1100px;margin:0 auto;padding:24px 16px}
header{border:1px solid var(--line);background:var(--card);border-radius:10px;padding:20px;margin-bottom:20px}
pre.logo{color:var(--acc);margin:0 0 8px;line-height:1.05;font-size:13px}
h1{font-size:18px;margin:0}h2{font-size:15px;margin:0 0 10px;color:var(--acc)}
.dim{color:var(--dim)}.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px;margin-top:16px}
.stat{border:1px solid var(--line);border-radius:8px;padding:10px;text-align:center}
.stat b{display:block;font-size:22px}.card{border:1px solid var(--line);background:var(--card);
border-radius:10px;padding:16px;margin-bottom:16px}
table{width:100%;border-collapse:collapse;margin-top:8px}th,td{text-align:left;padding:6px 8px;
border-bottom:1px solid var(--line);vertical-align:top;word-break:break-word}th{color:var(--dim);font-weight:600}
.kv td:first-child{color:var(--dim);width:130px}.sev{display:inline-block;padding:1px 8px;border-radius:4px;
font-size:12px;font-weight:700;color:#000}.CRITICAL{background:var(--crit);color:#fff}.HIGH{background:var(--high)}
.MEDIUM{background:var(--med)}.LOW{background:var(--low)}.INFO{background:var(--info)}
a{color:var(--acc)}footer{text-align:center;color:var(--dim);margin:24px 0}
.new{color:var(--acc)}.gone{color:var(--crit)}
table.inv td:first-child{white-space:nowrap}
ul.ev{margin:0;padding-left:18px;color:var(--dim)}.conf{font-weight:700}
.conf.Confirmed{color:var(--acc)}.conf.Likely{color:var(--med)}.conf.Possible{color:#d4b106}.conf.Unknown{color:var(--dim)}
"""

def _linkify(text):
    t = html.escape(text)
    return re.sub(r"(https?://[^\s<]+)", r'<a href="\1" target="_blank" rel="noopener">\1</a>', t)

def diff_html(diff):
    if not diff: return ""
    e = html.escape
    rows = []
    for ip in diff["new_devices"]: rows.append(f'<tr><td class="new">+ device</td><td>{e(ip)}</td><td>New device on the network</td></tr>')
    for ip in diff["gone_devices"]: rows.append(f'<tr><td class="gone">− device</td><td>{e(ip)}</td><td>Device no longer seen</td></tr>')
    for ip, ports in diff["new_ports"].items():
        rows.append(f'<tr><td class="new">+ ports</td><td>{e(ip)}</td><td>{e(", ".join(map(str, ports)))}</td></tr>')
    for ip, ports in diff["closed_ports"].items():
        rows.append(f'<tr><td class="gone">− ports</td><td>{e(ip)}</td><td>{e(", ".join(map(str, ports)))}</td></tr>')
    for ip, vs in diff["new_vulns"].items():
        for v in vs: rows.append(f'<tr><td class="new">+ finding</td><td>{e(ip)}</td><td>{_linkify(v)}</td></tr>')
    body = "".join(rows) or '<tr><td colspan="3" class="dim">No changes since the previous scan.</td></tr>'
    return (f'<section class="card"><h2>Changes since previous scan</h2>'
            f'<p class="dim">Compared with {e(diff["old_name"])}</p>'
            f'<table><tr><th>Change</th><th>Host</th><th>Details</th></tr>{body}</table></section>')

def save_html(devices, path, meta, diff=None):
    e = html.escape
    sev_counts = {s: 0 for s in SEV_STYLE}
    for d in devices:
        for v in d["vulns"]: sev_counts[severity_of(v)] += 1
    stats = [("Devices", len(devices)), ("Findings", sum(len(d["vulns"]) for d in devices)),
             ("Critical", sev_counts["CRITICAL"]), ("High", sev_counts["HIGH"]),
             ("Medium", sev_counts["MEDIUM"]), ("Duration", meta.get("duration", "?"))]
    cards = []
    for d in devices:
        kv = "".join(f"<tr><td>{k}</td><td>{e(str(v))}</td></tr>" for k, v in [
            ("MAC", d["mac"]), ("Vendor", d["vendor"]),
            ("Hostname", ", ".join(d["hostnames"]) or d["hostname"]),
            ("Device type", d["type"]), ("Confidence", d.get("confidence", "Unknown")),
            ("OS", d["os"]), ("OS class", d["os_class"] or "N/A")])
        ev = d.get("evidence") or []
        if ev:
            kv += "<tr><td>Evidence</td><td><ul class='ev'>" + "".join(
                f"<li>{e(x)}</li>" for x in ev[:6]) + "</ul></td></tr>"
        if d.get("alternatives"):
            kv += f"<tr><td>Could also be</td><td class='dim'>{e(', '.join(d['alternatives']))}</td></tr>"
        if d.get("admin_links"):
            lk = " ".join(f'<a href="{e(url)}" target="_blank" rel="noopener">{e(url)}</a>'
                          for lbl, url in d["admin_links"])
            kv += f"<tr><td>Open / manage</td><td>{lk}</td></tr>"
        ports = "".join(
            f"<tr><td>{p['port']}/tcp</td><td>{e(p['service'])}</td><td>{e(p['product'])}</td>"
            f"<td>{e(p['version'])}</td><td class='dim'>{e((p.get('banner') or '')[:80])}</td></tr>"
            for p in d["ports"]) or '<tr><td colspan="5" class="dim">No open TCP ports found.</td></tr>'
        order = list(SEV_STYLE)
        vulns = "".join(
            f"<tr><td><span class='sev {severity_of(v)}'>{severity_of(v)}</span></td>"
            f"<td>{_linkify(v.replace('[' + severity_of(v) + ']', '').strip())}</td></tr>"
            for v in sorted(d["vulns"], key=lambda x: order.index(severity_of(x)))
        ) or '<tr><td colspan="2" class="dim">No obvious vulnerabilities found.</td></tr>'
        cards.append(
            f'<section class="card"><h2>{e(d["ip"])} <span class="dim">· {e(d["type"])}</span></h2>'
            f'<table class="kv">{kv}</table>'
            f'<table><tr><th>Port</th><th>Service</th><th>Product</th><th>Version</th><th>Banner</th></tr>{ports}</table>'
            f'<table><tr><th style="width:100px">Severity</th><th>Finding</th></tr>{vulns}</table></section>')
    groups = {"CCTV": 0, "Printers": 1, "Network": 2}
    inv_rows = "".join(
        f"<tr><td>{e(d['ip'])}</td><td>{e(d['type'])}</td>"
        f"<td><span class='conf {e(d.get('confidence', 'Unknown'))}'>{e(d.get('confidence', 'Unknown'))}</span></td>"
        f"<td>{e(d['vendor'])}</td><td class='dim'>{e((d.get('evidence') or ['—'])[0])}</td></tr>"
        for d in sorted(devices, key=lambda d: (groups.get(DEVICE_GROUPS.get(d.get("category")), 3),
                                                ipaddress.ip_address(d["ip"]))))
    n_cctv = sum(1 for d in devices if DEVICE_GROUPS.get(d.get("category")) == "CCTV")
    n_prn = sum(1 for d in devices if d.get("category") == "Printer")
    inventory = (f'<section class="card"><h2>Device inventory · CCTV: {n_cctv} · Printers: {n_prn}</h2>'
                 f'<table class="inv"><tr><th>IP</th><th>Device</th><th>Confidence</th><th>Vendor</th><th>Main evidence</th></tr>'
                 f'{inv_rows}</table></section>') if devices else ""
    stat_html = "".join(f'<div class="stat"><b>{e(str(v))}</b><span class="dim">{k}</span></div>' for k, v in stats)
    doc = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Nmap Pro report</title>
<style>{HTML_CSS}</style></head><body><div class="wrap">
<header><pre class="logo">{e(LOGO_TOP)}
{e(LOGO_BOTTOM)}</pre><h1>Nmap Pro v{VERSION} — Scan Report</h1>
<div class="dim">Presented by HUSNAIN · Network {e(meta.get('network', '?'))} · {e(meta.get('date', ''))}</div>
<div class="stats">{stat_html}</div></header>
{diff_html(diff)}
{inventory}
{''.join(cards)}
<footer>Generated by Nmap Pro · SHADOW HACKERS · For authorized security testing only</footer>
</div></body></html>"""
    with open(path, "w", encoding="utf-8") as f:
        f.write(doc)
    return path

# ─────────────────── SCAN COMPARISON ───────────────────
def load_report(path):
    with open(path) as f:
        data = json.load(f)
    return data["devices"] if isinstance(data, dict) and "devices" in data else data

def compare_reports(old, new, old_name="previous scan"):
    """What changed between two scans: devices, open ports, findings."""
    o = {d["ip"]: d for d in old}; n = {d["ip"]: d for d in new}
    diff = {"old_name": old_name, "new_devices": sorted(set(n) - set(o), key=ipaddress.ip_address),
            "gone_devices": sorted(set(o) - set(n), key=ipaddress.ip_address),
            "new_ports": {}, "closed_ports": {}, "new_vulns": {}}
    for ip in sorted(set(o) & set(n), key=ipaddress.ip_address):
        op = {p["port"] for p in o[ip]["ports"]}; np_ = {p["port"] for p in n[ip]["ports"]}
        if np_ - op: diff["new_ports"][ip] = sorted(np_ - op)
        if op - np_: diff["closed_ports"][ip] = sorted(op - np_)
        nv = [v for v in n[ip]["vulns"] if v not in set(o[ip]["vulns"])]
        if nv: diff["new_vulns"][ip] = nv
    return diff

def show_diff(diff):
    changes = (len(diff["new_devices"]) + len(diff["gone_devices"]) + len(diff["new_ports"])
               + len(diff["closed_ports"]) + len(diff["new_vulns"]))
    if not changes:
        status(f"No changes since {diff['old_name']}.", "ok"); return
    if RICH:
        t = Table(title=f"Changes since {diff['old_name']}", box=box.ROUNDED, border_style="magenta",
                  title_style="bold magenta", title_justify="left", header_style="bold magenta")
        t.add_column("Change", no_wrap=True); t.add_column("Host", style="cyan", no_wrap=True)
        t.add_column("Details", overflow="fold")
        for ip in diff["new_devices"]: t.add_row("[bold green]+ device[/]", ip, "New device on the network")
        for ip in diff["gone_devices"]: t.add_row("[bold red]− device[/]", ip, "Device no longer seen")
        for ip, ps in diff["new_ports"].items(): t.add_row("[bold green]+ ports[/]", ip, ", ".join(map(str, ps)))
        for ip, ps in diff["closed_ports"].items(): t.add_row("[bold red]− ports[/]", ip, ", ".join(map(str, ps)))
        for ip, vs in diff["new_vulns"].items():
            for v in vs: t.add_row("[bold yellow]+ finding[/]", ip, escape(v))
        console.print(t)
    else:
        print(f"{M}Changes since {diff['old_name']}:{RESET}")
        for ip in diff["new_devices"]: print(f"  {G}+ device{RESET}  {ip}")
        for ip in diff["gone_devices"]: print(f"  {R}- device{RESET}  {ip}")
        for ip, ps in diff["new_ports"].items(): print(f"  {G}+ ports{RESET}   {ip}: {ps}")
        for ip, ps in diff["closed_ports"].items(): print(f"  {R}- ports{RESET}   {ip}: {ps}")
        for ip, vs in diff["new_vulns"].items():
            for v in vs: print(f"  {Y}+ finding{RESET} {ip}: {v}")

def show_summary(results, total, crit, high, elapsed):
    med = sum(1 for d in results for v in d["vulns"] if "[MEDIUM]" in v)
    mins, secs = divmod(int(elapsed), 60)
    if RICH:
        console.print()
        st = Table(box=box.ROUNDED, border_style="green", show_header=True,
                   header_style="bold green", title="Scan Summary",
                   title_style="bold bright_green", title_justify="left")
        for col_name in ["Devices", "Findings", "Critical", "High", "Medium", "Duration"]:
            st.add_column(col_name, justify="center")
        st.add_row(f"[bold white]{len(results)}[/]", f"[bold white]{total}[/]",
                   f"[{SEV_STYLE['CRITICAL']}] {crit} [/]", f"[bold red]{high}[/]",
                   f"[bold yellow]{med}[/]", f"[cyan]{mins}m {secs:02d}s[/]")
        console.print(st)
    else:
        print(f"{G}{BOLD}SCAN COMPLETE{RESET} — Devices: {len(results)}  Findings: {total}  "
              f"Critical: {crit}  High: {high}  Medium: {med}  Time: {mins}m {secs:02d}s")

def show_inventory(results):
    """Table of every identified device, grouped: CCTV first, then printers, network gear, the rest."""
    order = {"CCTV": 0, "Printers": 1, "Network": 2}
    rows = sorted(results, key=lambda d: (order.get(DEVICE_GROUPS.get(d.get("category")), 3),
                                          ipaddress.ip_address(d["ip"])))
    cctv = [d for d in results if DEVICE_GROUPS.get(d.get("category")) == "CCTV"]
    printers = [d for d in results if d.get("category") == "Printer"]
    if RICH:
        t = Table(title=f"Device Inventory  ·  CCTV: {len(cctv)}  ·  Printers: {len(printers)}",
                  box=box.ROUNDED, border_style="cyan", title_style="bold cyan",
                  title_justify="left", header_style="bold cyan")
        wide = console.width >= 100
        t.add_column("IP", style="bold white", no_wrap=True); t.add_column("Device", no_wrap=True)
        t.add_column("Confidence", no_wrap=True)
        if wide:
            t.add_column("Vendor", overflow="fold")
            t.add_column("Main evidence", style="dim", overflow="fold")
        for d in rows:
            conf = d.get("confidence", "Unknown")
            row = [d["ip"], escape(d["type"]), f"[{CONF_STYLE.get(conf, 'white')}]{conf}[/]"]
            if wide:
                row += [escape(d["vendor"]), escape((d.get("evidence") or ["—"])[0])]
            t.add_row(*row)
        console.print(t)
    else:
        print(f"{C}Device Inventory — CCTV: {len(cctv)}  Printers: {len(printers)}{RESET}")
        for d in rows:
            print(f"  {d['ip']:15} {d['type']:30} {d.get('confidence', 'Unknown'):10} {d['vendor']}")

# ─────────────────── COMMAND LINE ───────────────────
def parse_args(argv=None):
    ap = argparse.ArgumentParser(
        prog="nmap_pro.py",
        description="Nmap Pro — local network reconnaissance & vulnerability scanner "
                    "(SHADOW HACKERS · Presented by HUSNAIN). Authorized use only.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="examples:\n"
               "  sudo python3 nmap_pro.py                       scan your whole /24 network\n"
               "  sudo python3 nmap_pro.py -t 192.168.1.10        scan one device\n"
               "  sudo python3 nmap_pro.py -t 192.168.1.0/24 --fast\n"
               "  sudo python3 nmap_pro.py --compare old.json     show what changed\n"
               "  python3 nmap_pro.py --diff old.json new.json    compare two saved reports")
    ap.add_argument("-t", "--target", help="IP or CIDR range to scan (default: your local /24 network)")
    ap.add_argument("-x", "--exclude", nargs="+", default=[], metavar="IP", help="IP address(es) to skip")
    ap.add_argument("--fast", action="store_true",
                    help="quick scan: skip masscan, nmap scans only the top 1000 ports")
    ap.add_argument("-p", "--ports", metavar="PORTS",
                    help="scan only these TCP ports, e.g. 80,443,554 or 1-1000 (skips masscan)")
    ap.add_argument("--cctv", action="store_true",
                    help="CCTV hunt: scan only the ports used by cameras and DVR/NVR recorders")
    ap.add_argument("-m", "--menu", action="store_true", help="show the interactive menu")
    ap.add_argument("--no-masscan", action="store_true", help="don't use masscan (nmap scans all ports itself)")
    ap.add_argument("--no-cve", action="store_true", help="skip the CVE lookup from the NVD database")
    ap.add_argument("--check-default-creds", action="store_true",
                    help="try each device's factory-default login over HTTP Basic Auth (your own network only)")
    ap.add_argument("--nvd-api-key", default=os.environ.get("NVD_API_KEY"), metavar="KEY",
                    help="free NVD API key for faster CVE lookups (or set NVD_API_KEY)")
    ap.add_argument("--offline", action="store_true",
                    help="no internet lookups at all (no MAC vendor API, no CVE lookup)")
    ap.add_argument("-o", "--output", default="nmap_pro_report", metavar="NAME",
                    help="report file name without extension (default: nmap_pro_report)")
    ap.add_argument("--compare", metavar="OLD.json", help="compare this scan with a previous JSON report")
    ap.add_argument("--diff", nargs=2, metavar=("OLD.json", "NEW.json"),
                    help="only compare two saved reports (no scan, no root needed)")
    ap.add_argument("--no-intro", action="store_true", help="skip the animated intro")
    ap.add_argument("-v", "--version", action="version", version=f"Nmap Pro v{VERSION}")
    return ap.parse_args(argv)

# Ports used by IP cameras, DVR/NVR recorders and their web panels
CCTV_SCAN_PORTS = [80, 81, 88, 443, 554, 1935, 3702, 8000, 8001, 8080, 8081, 8443,
                   8554, 8899, 9000, 10554, 34567, 34599, 37777, 37778, 49152]

def parse_ports(spec):
    """Turn '80,443,554' or '1-1000' or '80,8000-8100' into a sorted list of ports."""
    ports = set()
    for part in str(spec).replace(" ", "").split(","):
        if not part: continue
        if "-" in part:
            a, b = part.split("-", 1)
            ports.update(range(int(a), int(b) + 1))
        else:
            ports.add(int(part))
    return sorted(p for p in ports if 1 <= p <= 65535)

def interactive_menu(args):
    """A simple numbered menu so the user can pick a scan type without remembering flags.
    Fills in the matching args and returns them. Only shown on a real terminal."""
    opts = [
        ("Full scan", "whole /24 network, all ports (slow, thorough)"),
        ("Fast scan", "whole network, top 1000 ports (quick)"),
        ("CCTV / camera hunt", "find cameras & DVR/NVRs on the network"),
        ("Scan one device", "you type its IP"),
        ("Scan specific ports", "you choose the ports"),
        ("Compare with a previous scan", "show what changed since a saved report"),
        ("Quit", ""),
    ]
    if RICH:
        t = Table(box=box.ROUNDED, border_style="#00f0ff", header_style="bold #00f0ff",
                  title="Choose a scan", title_style="bold #d26bff", title_justify="left")
        t.add_column("#", justify="right", style="bold #00ffa3"); t.add_column("Option", style="bold white")
        t.add_column("What it does", style="dim")
        for i, (name, desc) in enumerate(opts, 1): t.add_row(str(i), name, desc)
        console.print(t)
    else:
        print("\nChoose a scan:")
        for i, (name, desc) in enumerate(opts, 1): print(f"  {i}. {name} — {desc}")
    try:
        choice = input("\n  Enter choice [1-7] (default 2): ").strip() or "2"
    except (EOFError, KeyboardInterrupt):
        print(); sys.exit(0)
    if choice == "7":
        sys.exit(0)
    if choice == "1":
        args.fast = False
    elif choice == "2":
        args.fast = True
    elif choice == "3":
        args.cctv = True
    elif choice == "4":
        args.target = input("  Device IP (e.g. 192.168.1.10): ").strip() or None
        args.fast = True
    elif choice == "5":
        args.ports = input("  Ports (e.g. 80,443,554 or 1-1000): ").strip() or None
    elif choice == "6":
        args.compare = input("  Previous report JSON (e.g. nmap_pro_report.json): ").strip() or None
        args.fast = True
    return args

def resolve_target(target):
    if not target:
        return None
    try:
        return ipaddress.ip_network(target, strict=False)
    except ValueError:
        try:
            return ipaddress.ip_network(socket.gethostbyname(target) + "/32")
        except OSError:
            status(f"Invalid target: {target} (use an IP, a CIDR range or a hostname)", "err")
            sys.exit(2)

# ─────────────────── MAIN PIPELINE ───────────────────
def main(argv=None):
    args = parse_args(argv)
    boot_sequence(not args.no_intro)
    print_banner()

    # Interactive menu: when asked with -m, or when launched with no scan options at all
    picks_a_scan = any([args.target, args.fast, args.ports, args.cctv, args.compare,
                        args.diff, args.no_masscan])
    if (args.menu or not picks_a_scan) and sys.stdin.isatty() and not args.diff:
        args = interactive_menu(args)

    if args.diff:
        show_diff(compare_reports(load_report(args.diff[0]), load_report(args.diff[1]),
                                  os.path.basename(args.diff[0])))
        return

    old_report = None
    if args.compare:
        try:
            old_report = load_report(args.compare)
        except (OSError, ValueError) as e:
            status(f"Can't read {args.compare}: {e}", "err"); sys.exit(2)

    require_root()
    check_deps()
    t0 = time.time()

    my_ip, local_net = get_local_info()
    net = resolve_target(args.target) or ipaddress.ip_network(local_net)
    network = str(net)
    excluded = set(args.exclude)
    forced_ports = None
    if args.cctv:
        forced_ports = CCTV_SCAN_PORTS
    elif args.ports:
        try:
            forced_ports = parse_ports(args.ports)
        except ValueError:
            status(f"Bad --ports value: {args.ports}", "err"); sys.exit(2)
        if not forced_ports:
            status("No valid ports in --ports", "err"); sys.exit(2)
    use_masscan = not (args.fast or args.no_masscan or forced_ports)
    do_cve = not (args.no_cve or args.offline)
    status(f"Scanner IP: [bold]{my_ip}[/]   ·   Target: [bold]{network}[/]" if RICH
           else f"Scanner IP: {my_ip}   ·   Target: {network}", "hack")
    mode = ([("CCTV hunt" if args.cctv else f"ports {args.ports}")] if forced_ports else
            ["fast" if args.fast else "full"]) + (["no-masscan"] if args.no_masscan else []) \
        + (["offline"] if args.offline else []) + (["CVE lookup"] if do_cve else [])
    status("Mode: " + ", ".join(mode), "info")
    gateway = get_gateway()

    # PHASE 1 — Discovery
    phase(1, "Host Discovery (ARP + ICMP sweep)")
    status("Sweeping the network for live devices...", "info")
    found = dict(arp_sweep(network))
    for ip in ping_sweep_alive(network):
        found.setdefault(ip, "?")
    # arp-scan scans the whole local net; keep only hosts inside the chosen target
    status("UPnP/SSDP discovery: asking TVs, printers, cameras and routers to announce themselves...", "info")
    upnp = ssdp_discover()
    for ip in upnp:
        found.setdefault(ip, "?")
    if upnp:
        status(f"{len(upnp)} device(s) answered UPnP/SSDP", "ok")
    found = {ip: mac for ip, mac in found.items()
             if ipaddress.ip_address(ip) in net and ip not in excluded}
    if not found:
        status("No devices found!", "err"); sys.exit(1)
    status(f"{len(found)} live device(s) found", "ok")

    results = []
    targets = sorted(found.items(), key=lambda x: [int(o) for o in x[0].split(".")])
    total_targets = sum(1 for ip, _ in targets if ip != my_ip)
    n = 0
    for ip, mac in targets:
        if ip == my_ip: continue
        n += 1
        vendor = ARP_VENDORS.get(ip, "Unknown (offline)") if args.offline else get_vendor(mac, ip)
        phase(f"2-5 [{n}/{total_targets}]", f"Deep scan {ip}  ({vendor})")

        # PHASE 2 — masscan turbo
        mports = None
        if use_masscan:
            mports = run_with_spinner(f"masscan — full 65535-port sweep on {ip}", masscan_sweep, ip)
            if mports:
                status(f"masscan: {len(mports)} open ports (full 65535 sweep) — nmap will focus on these", "ok")
        # PHASE 3 — nmap -A deep
        scan_ports = forced_ports or (mports if mports else None)
        res = run_with_spinner(f"nmap — service / OS / NSE vuln scan on {ip}",
                               nmap_deep, ip, scan_ports, fast=args.fast)
        # PHASE 4 — banner grab (top ports)
        for p in res["ports"]:
            if p["port"] in GRAB_PORTS:
                p["banner"] = grab_banner(ip, p["port"])

        dtype = classify_device(res, vendor, res["ports"]) if res["ports"] else "❓ Unknown (no open ports)"
        if not res["ports"] and res["os"] != "Unknown":
            res["os"] += "  (rough guess: no open ports)"
        status("Identifying device type (CCTV / printer / router / IoT)...", "info")
        fp = fingerprint_device(ip, res, vendor, gateway, upnp=upnp.get(ip))
        dtype = device_label(fp, dtype)
        conf = fp["confidence"] if fp["category"] else ("Unknown" if dtype.startswith("❓") else "Possible")
        # res["vulns"] = findings reported by nmap's NSE vuln scripts
        vulns = res["vulns"] + analyze_vulns(ip, res, dtype) + device_findings(fp, res)
        admin_links = management_urls(ip, res["ports"])
        cves = []
        if do_cve and res["ports"]:
            status("CVE lookup: checking service versions against the NVD database...", "info")
            cve_lines, cves = cve_intel(res, args.nvd_api_key)
            vulns += cve_lines
            if cves:
                status(f"{len(cves)} known CVE(s) matched", "warn")
        d = {"ip": ip, "mac": mac or res["mac"] or "?", "vendor": vendor,
             "hostname": get_hostname(ip), "hostnames": res["hostnames"],
             "type": dtype, "os": res["os"], "os_class": res["os_class"],
             "ports": res["ports"], "vulns": vulns, "cves": cves,
             "category": fp["category"], "confidence": conf, "evidence": fp["evidence"],
             "alternatives": fp["alternatives"], "extra_ports": fp["extra_ports"],
             "admin_links": admin_links}
        if args.check_default_creds and admin_links:
            status("Checking factory-default logins on this device's admin page...", "info")
            dc = default_cred_findings(ip, d)
            if dc:
                d["vulns"] = dc + d["vulns"]
                status(f"{len(dc)} device(s) still using a default password!", "vuln")
        results.append(d)
        show_device(d)

    # PHASE 6 — Summary + Report
    phase(6, "Summary & Reports")
    elapsed = time.time() - t0
    total = sum(len(d["vulns"]) for d in results)
    crit = sum(1 for d in results for v in d["vulns"] if "CRITICAL" in v)
    high = sum(1 for d in results for v in d["vulns"] if "[HIGH]" in v)
    show_summary(results, total, crit, high, elapsed)
    show_inventory(results)
    diff = None
    if old_report is not None:
        diff = compare_reports(old_report, results, os.path.basename(args.compare))
        show_diff(diff)
    files = save_reports(results, args.output)
    mins, secs = divmod(int(elapsed), 60)
    files.append(save_html(results, args.output + ".html",
                           {"network": network, "date": time.strftime("%Y-%m-%d %H:%M:%S"),
                            "duration": f"{mins}m {secs:02d}s"}, diff))
    give_back_to_user(files)
    status("Reports saved: " + "  ".join(files), "ok")
    if crit or high:
        status("CRITICAL/HIGH findings detected — patch these first (fix advice is in the report).", "vuln")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print()
        status("Scan aborted by user.", "warn"); sys.exit(0)
    finally:
        # Double-clicked .exe: keep the window open so the results can be read
        if FROZEN and IS_WINDOWS and len(sys.argv) == 1 and sys.stdin and sys.stdin.isatty():
            try:
                input("\n  Press Enter to close...")
            except (EOFError, KeyboardInterrupt):
                pass

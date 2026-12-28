# Nmap Pro — Shadow Hackers

<p align="center">
  <img src="assets/banner.svg" alt="Nmap Pro banner and interactive scan menu" width="820">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.8+-00f0ff?logo=python&logoColor=white" alt="Python 3.8+">
  <img src="https://img.shields.io/badge/Platform-Linux%20%7C%20Windows-d26bff" alt="Linux and Windows">
  <img src="https://img.shields.io/badge/License-MIT-00ffa3" alt="MIT License">
</p>

**Presented by HUSNAIN**

**Find every device on your network, learn what it is, and see what is vulnerable, all with one command.**

[Overview](#overview) · [Installation](#installation) · [Usage](#usage) · [How it works](#how-it-works) · [Features](#features)

## Overview

Nmap Pro is a local network reconnaissance and vulnerability scanner for Linux (Kali Linux recommended) and Windows.
It finds every device on your network (PCs, phones, CCTV cameras, DVRs, printers, smart/LED TVs, routers, smart-home gadgets), works out what each one is, scans its ports and services, matches software versions against known CVEs, and writes a report with advice on how to fix what it finds.

> ⚠️ **For authorized security testing only.** Scan only networks you own or have written permission to test. Unauthorized scanning may be illegal where you live.

## Features

- **Host discovery:** ARP sweep (scapy + `arp-scan`), ICMP ping sweep and UPnP/SSDP discovery. Devices with no open ports are found too.
- **Fast port sweep:** `masscan` across all 65535 TCP ports
- **Deep scan:** `nmap -A -sV` with the `default`, `vuln` and `banner` NSE scripts
- **Banner grabbing** on common service ports
- **Device identification with confidence levels.** For CCTV cameras, DVR/NVR recorders, printers, smart/LED TVs, routers, access points, NAS boxes, game consoles, VoIP phones and smart-home devices, it shows:
  - a confidence level: **Confirmed**, **Likely** or **Possible**
  - the evidence it used (brand in the web page or UPnP name, MAC vendor, nmap OS fingerprint, telltale ports such as 37777 for Dahua or 9100 for printers, a live RTSP video stream)
  - what else the device could be
- **CCTV-specific checks:** default-password warnings and known Hikvision / Dahua / XMEye firmware issues
- **CVE lookup:** service versions are matched against the NIST NVD database (CVSS v3/v4), filtered to the versions that actually apply
- **Admin / management links:** for every device the report gives a clickable link to its login page (`http://192.168.1.1`), plus Telnet/SSH/FTP/RDP/VNC links where those are open
- **Default-password check (opt-in, `--check-default-creds`):** tries each device's factory-default login over HTTP Basic Auth and flags any that still work — on your own network only
- **Vulnerability analysis:** NSE findings and known risky services (EternalBlue, BlueKeep, open Redis/MongoDB/Docker…), each with a fix
- **Reports:** an HTML report you can open in a browser, a readable `.txt` report and a full `.json` report
- **Scan comparison:** see new devices, newly opened or closed ports, and new findings since the last scan
- **Command-line options:** choose a target, run a quick scan, exclude hosts, scan offline
- **Interactive menu:** run it with no options for a simple numbered menu (full scan, fast scan, CCTV hunt, single device, specific ports, compare)
- **CCTV hunt mode (`--cctv`)** and **custom-port scans (`-p 80,443,554`)**
- **Live progress spinner** during the slow nmap/masscan steps, so it never looks frozen
- **Runs on Linux and Windows,** with a readable neon banner, an animated hacker-style intro and auto-installed Python packages

## Installation

You need Python 3.8+, `nmap`, and root / Administrator rights. `masscan` and `arp-scan` are optional but recommended on Linux.

### Kali Linux / Debian / Ubuntu

```bash
sudo apt update && sudo apt install -y git
git clone https://github.com/husnain-hacker10/nmap_pro.git
cd nmap_pro
./install.sh
./run.sh
```

### Arch Linux / Manjaro

```bash
sudo pacman -S --needed git
git clone https://github.com/husnain-hacker10/nmap_pro.git
cd nmap_pro
./install.sh
./run.sh
```

`install.sh` detects `apt` or `pacman`, installs `nmap`, `masscan` and `arp-scan`, and puts the Python packages in a local `venv` folder.

<details>
<summary>Manual installation on Linux</summary>

```bash
# Kali / Debian / Ubuntu
sudo apt install -y nmap masscan arp-scan python3 python3-venv python3-pip

# Arch / Manjaro
sudo pacman -S --needed nmap masscan arp-scan python python-pip

# Then, inside the nmap_pro folder
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
sudo ./venv/bin/python nmap_pro.py
```

</details>

### Windows

**Easiest way, no Python needed:** install [Nmap](https://nmap.org/download.html) with Npcap, then download **[nmap_pro.exe](https://github.com/husnain-hacker10/nmap_pro/releases/latest/download/nmap_pro.exe)** and run it. The EXE is not code-signed, so SmartScreen or an antivirus may show a warning.

**Or run it from source.** Open PowerShell and install the requirements:

```powershell
winget install Git.Git
winget install Python.Python.3.12
winget install Insecure.Nmap
```

Then open a **new** terminal with **Run as administrator**:

```powershell
git clone https://github.com/husnain-hacker10/nmap_pro.git
cd nmap_pro
.\run.bat
```

- The Python packages install themselves on the first run.
- Scanning needs [Npcap](https://npcap.com/#download). Install it if Nmap's setup did not.
- `masscan` and `arp-scan` are not used on Windows; nmap does the port scanning.
- Windows support is new. If something breaks, please open an [issue](https://github.com/husnain-hacker10/nmap_pro/issues).

## Usage

On Linux, `./run.sh` accepts the same options, e.g. `./run.sh --fast`.

```bash
sudo ./venv/bin/python nmap_pro.py                         # open the interactive menu
sudo ./venv/bin/python nmap_pro.py -t 192.168.1.10         # scan one device
sudo ./venv/bin/python nmap_pro.py -t 192.168.1.0/24 --fast
sudo ./venv/bin/python nmap_pro.py -x 192.168.1.1 192.168.1.5   # skip some hosts
sudo ./venv/bin/python nmap_pro.py --compare nmap_pro_report.json -o today
./venv/bin/python nmap_pro.py --diff old.json new.json     # compare two saved reports (no root needed)
sudo ./venv/bin/python nmap_pro.py --cctv                  # hunt for CCTV cameras / DVRs
sudo ./venv/bin/python nmap_pro.py -p 80,443,554           # scan only these ports
sudo ./venv/bin/python nmap_pro.py --check-default-creds   # also test for factory-default passwords
```

On Windows, run the same commands from an **Administrator** terminal, e.g. `python nmap_pro.py --fast`, or use `run.bat`.

| Option | What it does |
|---|---|
| *(no options)* | Show the interactive menu to pick a scan |
| `-m, --menu` | Force the interactive menu |
| `-t, --target` | IP, CIDR range or hostname to scan (default: your local /24 network) |
| `-p, --ports` | Scan only these TCP ports, e.g. `80,443,554` or `1-1000` |
| `--cctv` | CCTV hunt: scan only camera / DVR-NVR ports |
| `-x, --exclude` | IP address(es) to skip |
| `--fast` | Quick scan: skip masscan, nmap scans only the top 1000 ports |
| `--no-masscan` | Don't use masscan (nmap scans all ports itself) |
| `--no-cve` | Skip the CVE lookup |
| `--check-default-creds` | Try each device's factory-default login over HTTP Basic Auth (your own network only) |
| `--no-intro` | Skip the animated intro |
| `--nvd-api-key KEY` | Free [NVD API key](https://nvd.nist.gov/developers/request-an-api-key) for faster CVE lookups (or set `NVD_API_KEY`) |
| `--offline` | No internet lookups at all (no MAC vendor API, no CVE lookup) |
| `-o, --output NAME` | Report file name without extension (default: `nmap_pro_report`) |
| `--compare OLD.json` | Compare this scan with a previous JSON report |
| `--diff OLD.json NEW.json` | Only compare two saved reports, without scanning |
| `-v, --version` | Show the version |

When it finishes, three reports are saved in the current folder:

| File | Contents |
|---|---|
| `nmap_pro_report.html` | Report to open in a browser: device inventory, ports, findings, changes |
| `nmap_pro_report.txt` | Readable summary for each device |
| `nmap_pro_report.json` | Full raw results, for `--compare`, scripts or further analysis |

> The reports describe your network. They are listed in `.gitignore` so you don't upload them to GitHub by mistake.

## How it works

```mermaid
flowchart TD
    A[Find devices: ARP, ping, UPnP] --> B[Find open ports: masscan or nmap]
    B --> C[Deep scan: nmap services, OS, vuln scripts]
    C --> D[Grab banners and probe web / RTSP ports]
    D --> E[Identify the device and rate confidence]
    E --> F[Match versions with NVD CVEs]
    F --> G[Write HTML, TXT and JSON reports]
```

1. **Find devices.** ARP, ping and UPnP/SSDP requests reveal what is connected, including devices with no open ports.
2. **Find open ports.** A full scan uses `masscan` on all 65535 TCP ports. A fast scan lets nmap check the top 1000, and `--cctv` or `-p` checks only the chosen ports.
3. **Deep scan.** nmap detects services, versions and the operating system, and runs its `default`, `vuln` and `banner` scripts.
4. **Identify.** Clues such as the MAC vendor, web page title, UPnP name and open ports are scored. The total gives **Confirmed**, **Likely** or **Possible**.
5. **Check for weaknesses.** Risky services are flagged with a fix, and software versions are looked up in the NIST NVD database.
6. **Report.** Everything is saved as HTML, TXT and JSON, ready to compare with your next scan.

## Confidence levels

| Level | Meaning |
|---|---|
| **Confirmed** | Strong evidence, such as the brand or model named by the device itself, an nmap OS fingerprint, or several clues that agree |
| **Likely** | Good evidence, such as a camera-maker MAC address or a DVR-specific port |
| **Possible** | Only a weak hint, such as a single port that other devices also use |

## Severity levels

| Level | Meaning |
|---|---|
| **CRITICAL** | Unauthenticated access or remote code execution is likely (e.g. open Redis, MongoDB, Docker API, CVSS 9+) |
| **HIGH** | Serious and commonly exploited (e.g. Telnet, SMBv1, RDP, VNC, CVSS 7–8.9) |
| **MEDIUM** | Risky exposure that should be hardened (e.g. FTP, HTTP admin panels, CCTV defaults) |
| **LOW** | Minor or hardening recommendation |
| **INFO** | Extra context, such as CVE search links |

CVE matches come from the NVD database and are based on the version a service reports. Always check that a CVE really applies to the device before acting on it.

## Support the project

If Nmap Pro helped you, a ⭐ helps other people find it. Bug reports and ideas are welcome in [Issues](https://github.com/husnain-hacker10/nmap_pro/issues).

## License

Released under the [MIT License](LICENSE). You may use, modify and share this project freely, as long as the copyright notice stays with it.

## Disclaimer

This tool is for education and authorized security assessments only. The author is not responsible for any misuse or damage caused by it.

---

**Shadow Hackers** · Presented by **HUSNAIN**

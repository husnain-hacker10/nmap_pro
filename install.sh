#!/usr/bin/env bash
# Nmap Pro — one-command installer for Linux (Kali/Debian/Ubuntu and Arch)
# Installs the system tools and Python packages the scanner needs.
set -e

GREEN='\033[92m'; YELLOW='\033[93m'; RED='\033[91m'; NC='\033[0m'
say() { echo -e "${GREEN}[+]${NC} $1"; }
warn() { echo -e "${YELLOW}[!]${NC} $1"; }

echo -e "${GREEN}"
cat <<'BANNER'
  SHADOW HACKERS — Nmap Pro installer
  Presented by HUSNAIN
BANNER
echo -e "${NC}"

# 1. System tools
if command -v apt >/dev/null 2>&1; then
    say "Installing system tools (nmap, masscan, arp-scan)..."
    SUDO=""; [ "$(id -u)" -ne 0 ] && SUDO="sudo"
    $SUDO apt update -y
    $SUDO apt install -y nmap masscan arp-scan python3 python3-pip python3-venv
elif command -v pacman >/dev/null 2>&1; then
    say "Installing system tools with pacman (nmap, masscan, arp-scan)..."
    SUDO=""; [ "$(id -u)" -ne 0 ] && SUDO="sudo"
    $SUDO pacman -S --needed --noconfirm nmap masscan arp-scan python python-pip
else
    warn "No apt or pacman found. Install nmap, masscan and arp-scan with your package manager."
fi

# 2. Python packages (in a virtual environment, to respect PEP 668 on Kali)
say "Creating a Python virtual environment in ./venv ..."
python3 -m venv venv
./venv/bin/pip install --quiet --upgrade pip
./venv/bin/pip install --quiet -r requirements.txt

say "Done!"
echo
echo -e "Run the scanner with:"
echo -e "    ${GREEN}sudo ./venv/bin/python nmap_pro.py${NC}"
echo -e "or:"
echo -e "    ${GREEN}./run.sh${NC}"

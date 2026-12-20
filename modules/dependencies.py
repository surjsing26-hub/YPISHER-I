"""Check runtime requirements without installing unreviewed packages."""

import os
import importlib.metadata
import importlib.util
import shutil
import subprocess
import sys


def check_dependencies():
    rich_installed = importlib.util.find_spec("rich") is not None
    try:
        rich_version = importlib.metadata.version("rich")
    except importlib.metadata.PackageNotFoundError:
        rich_version = "Missing"
    checks = [
        ("Python 3", sys.executable, True, sys.version.split()[0]),
        ("Rich", sys.executable if rich_installed else None, True, rich_version),
        ("PHP CLI", shutil.which("php"), True, "Required for the local demo server"),
        ("Cloudflared", shutil.which("cloudflared"), False, "Not used; public tunnels are disabled"),
    ]
    results = []
    for label, executable, required, detail in checks:
        version = detail
        if executable and label == "PHP CLI":
            try:
                completed = subprocess.run(
                    [executable, "-v"], capture_output=True, text=True, timeout=5, check=False
                )
                version = completed.stdout.splitlines()[0] if completed.stdout else "Detected"
            except (OSError, subprocess.TimeoutExpired):
                version = "Detected; version check failed"
        results.append({
            "name": label,
            "installed": bool(executable),
            "required": required,
            "detail": version if executable else ("Missing" if required else detail),
        })
    return results


def install_required(confirmed=False):
    missing = [item["name"] for item in check_dependencies() if item["required"] and not item["installed"]]
    if not missing:
        return "Rich and PHP CLI are installed."
    if not confirmed:
        return "Missing: {}. On Kali/Debian, run ./install.sh to install PHP CLI.".format(
            ", ".join(missing)
        )
    if sys.platform != "linux" or not shutil.which("apt-get"):
        raise RuntimeError(
            "Automatic installation is supported only through apt on Debian/Kali. "
            "Install PHP CLI with your operating system package manager."
        )
    apt = shutil.which("apt-get")
    packages = []
    if "Rich" in missing:
        packages.append("python3-rich")
    if "PHP CLI" in missing:
        packages.append("php-cli")
    command = [apt, "install", "-y"] + packages
    if hasattr(os, "geteuid") and os.geteuid() != 0:
        sudo = shutil.which("sudo")
        if not sudo:
            raise RuntimeError("Run ./install.sh with sudo access to install PHP CLI.")
        command.insert(0, sudo)
    try:
        completed = subprocess.run(command, check=False, timeout=300)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError("PHP CLI installation could not complete.") from exc
    remaining = [item["name"] for item in check_dependencies() if item["required"] and not item["installed"]]
    if completed.returncode != 0 or remaining:
        raise RuntimeError("Dependency installation failed. Still missing: {}.".format(", ".join(remaining)))
    return "Required system dependencies installed successfully."

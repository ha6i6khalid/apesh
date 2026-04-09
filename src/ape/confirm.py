"""Confirmation mechanism for apesh."""

import re
import sys
import termios
import tty

from .console import console

HIGH_RISK_PATTERNS = [
    r"rm\s+(-[rf]+\s+|--recursive|--force)",
    r"rm\s+-[a-z]*r[a-z]*",
    r"find\s+.*-delete",
    r"git\s+push\s+.*--force",
    r"git\s+reset\s+--hard",
    r"chmod\s+777",
    r"chown\s+-R",
    r"sudo\s+",
    r"curl\s+.*\|\s*(sh|bash)",
    r"wget\s+.*\|\s*(sh|bash)",
    r">\s*/etc/",
    r">\s*/usr/",
    r">\s*/bin/",
]


def is_high_risk(command: str) -> bool:
    """Check if a command is high-risk."""
    for pattern in HIGH_RISK_PATTERNS:
        if re.search(pattern, command, re.IGNORECASE):
            return True
    return False


def confirm_command(command: str, auto_mode: bool = False) -> bool:
    """Show command and wait for user confirmation.

    Returns True if confirmed, False if cancelled.
    """
    high_risk = is_high_risk(command)

    # In auto mode, only confirm high-risk commands
    if auto_mode and not high_risk:
        console.print(f"\n   [command]$ {command}[/command]\n")
        return True

    # Show command
    if high_risk:
        console.print(f"\n   [warning][!] HIGH RISK:[/warning] [command]$ {command}[/command]")
    else:
        console.print(f"\n   [command]$ {command}[/command]")

    console.print("\n   [Enter to confirm / n or Esc to cancel] ", end="")

    try:
        # Use raw terminal input to detect single keypress
        fd = sys.stdin.fileno()
        old_settings = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            ch = sys.stdin.read(1)
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)

        # Check the key pressed
        if ch in ("\r", "\n", "y", "Y"):
            console.print()  # Newline after keypress
            return True
        elif ch in ("n", "N", "\x1b"):  # n, N, or Esc
            console.print("\nCancelled")
            return False
        else:
            console.print("\nCancelled")
            return False
    except (EOFError, KeyboardInterrupt):
        console.print("\nCancelled")
        return False

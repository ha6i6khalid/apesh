"""CLI entry point for apesh."""

import os
import sys
from pathlib import Path

import typer
from dotenv import load_dotenv
from rich.table import Table

# Load .env file from project root or ~/.ape/
load_dotenv(Path.home() / ".ape" / ".env")
load_dotenv()

__version__ = "0.0.1"

config_app = typer.Typer(help="Manage configuration")


# --- config subcommands ---

@config_app.command("show")
def config_show() -> None:
    """Show current config"""
    from .config import get_config
    from .console import console

    cfg = get_config()
    display = cfg.to_display_dict()

    table = Table(title="apesh config")
    table.add_column("Key", style="cyan")
    table.add_column("Value")
    for k, v in display.items():
        table.add_row(k, str(v))
    console.print(table)


@config_app.command("api_key")
def config_api_key(value: str = typer.Argument(..., help="API key value")) -> None:
    """Set API key"""
    from .config import get_config
    from .console import console

    cfg = get_config()
    cfg.api_key = value
    cfg.save()
    console.print("[success]api_key updated[/success]")


@config_app.command("api_base")
def config_api_base(value: str = typer.Argument(..., help="API base URL")) -> None:
    """Set API base URL"""
    from .config import get_config
    from .console import console

    cfg = get_config()
    cfg.base_url = value
    cfg.save()
    console.print("[success]base_url updated[/success]")


@config_app.command("model")
def config_model(value: str = typer.Argument(..., help="Model name")) -> None:
    """Set model"""
    from .config import get_config
    from .console import console

    cfg = get_config()
    cfg.model = value
    cfg.save()
    console.print("[success]model updated[/success]")


# --- helper functions ---

def handle_record_cmd(cmd: str, exit_code: int, duration_ms: int) -> None:
    """Handle the internal --record-cmd flag."""
    if cmd.startswith("ape ") or cmd == "ape":
        return
    from .history import record_shell_cmd
    record_shell_cmd(cmd, os.getcwd(), exit_code, duration_ms)


def run_fix_command(auto_mode: bool) -> None:
    from .agent import run_fix
    run_fix(auto_mode)


def run_new_command() -> None:
    from .session import create_new_session
    from .console import console
    session_id = create_new_session()
    console.print(f"New session created: {session_id}")


def run_init_command() -> None:
    from .shell_hook import install_hook
    from .console import console
    success, message = install_hook()
    if success:
        console.print(f"[success]{message}[/success]")
    else:
        from .console import err_console
        err_console.print(f"[error]{message}[/error]")
        sys.exit(1)


def run_uninit_command() -> None:
    from .shell_hook import uninstall_hook
    from .console import console
    success, message = uninstall_hook()
    if success:
        console.print(f"[success]{message}[/success]")
    else:
        from .console import err_console
        err_console.print(f"[error]{message}[/error]")
        sys.exit(1)


def run_agent_command(input_text: str, auto_mode: bool) -> None:
    from .agent import run_agent
    run_agent(input_text, auto_mode)


def main() -> None:
    """Main entry point for ape CLI.

    Manually routes between the config subcommand (typer) and the main
    agent logic. This avoids the Click/typer limitation where variadic
    arguments conflict with subcommand routing.
    """
    args = sys.argv[1:]

    # Route to config subcommand first (typer handles its own --help)
    if args and args[0] == "config":
        config_app(args[1:], standalone_mode=True)
        return

    # --version
    if "--version" in args:
        print(f"ape {__version__}")
        return

    # --help
    if "--help" in args or "-h" in args:
        print(
            "Usage: ape [OPTIONS] [INPUT...]\n"
            "\n"
            "  A lightweight terminal AI assistant - AI in your shell, not another shell\n"
            "\n"
            "Options:\n"
            "  --version  Show version and exit\n"
            "  --auto     Auto-execute mode\n"
            "  --help     Show this message and exit\n"
            "\n"
            "Commands:\n"
            "  config     Manage configuration (show | api_key | api_base | model)\n"
        )
        return

    # Parse options
    auto_mode = False
    record_cmd = None
    exit_code = 0
    duration = 0
    positional: list[str] = []

    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--auto":
            auto_mode = True
        elif arg == "--record-cmd" and i + 1 < len(args):
            i += 1
            record_cmd = args[i]
        elif arg == "--exit-code" and i + 1 < len(args):
            i += 1
            exit_code = int(args[i])
        elif arg == "--duration" and i + 1 < len(args):
            i += 1
            duration = int(args[i])
        else:
            positional.append(arg)
        i += 1

    # Handle internal --record-cmd
    if record_cmd is not None:
        handle_record_cmd(record_cmd, exit_code, duration)
        return

    input_text = " ".join(positional).strip()

    # Handle special commands
    if input_text in ("", "fix"):
        run_fix_command(auto_mode)
    elif input_text == "new":
        run_new_command()
    elif input_text == "init":
        run_init_command()
    elif input_text == "uninit":
        run_uninit_command()
    else:
        run_agent_command(input_text, auto_mode)


if __name__ == "__main__":
    main()

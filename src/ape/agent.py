"""Agent loop for apesh."""

import os

from rich.markdown import Markdown

from .console import console, err_console
from .config import get_config
from .confirm import confirm_command
from .executor import execute_command
from .history import (
    format_history_for_context,
    get_last_failed_command,
    get_recent_history,
    record_ape_conversation,
)
from .llm import (
    build_system_prompt,
    extract_text_response,
    extract_tool_calls,
    has_tool_calls,
    send_message,
)


def run_agent(user_input: str, auto_mode: bool = False) -> None:
    """Run the agent loop for a user request."""
    config = get_config()
    cwd = os.getcwd()

    # Get history context
    history = get_recent_history(10)
    history_context = format_history_for_context(history)

    # Build system prompt
    system = build_system_prompt(cwd, history_context)

    # Initialize conversation
    messages = [{"role": "user", "content": user_input}]
    tool_calls_log = []
    final_response = ""

    turn = 0
    while turn < config.max_turns:
        turn += 1

        try:
            response = send_message(messages, system)
        except Exception as e:
            err_console.print(f"Error communicating with LLM: {e}", style="error")
            return

        # Extract text response
        text = extract_text_response(response)
        if text:
            console.print(Markdown(text))
            final_response = text

        # Check for tool calls
        if not has_tool_calls(response):
            break

        # Get the assistant message for OpenAI format
        assistant_message = response.choices[0].message

        # Build assistant message with tool_calls
        assistant_msg = {"role": "assistant", "content": assistant_message.content}
        if assistant_message.tool_calls:
            assistant_msg["tool_calls"] = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments,
                    },
                }
                for tc in assistant_message.tool_calls
            ]
        messages.append(assistant_msg)

        # Process tool calls
        tool_calls = extract_tool_calls(response)
        user_cancelled = False

        for tc in tool_calls:
            if tc["name"] == "shell":
                command = tc["input"].get("command", "")

                # Confirm before execution
                if not confirm_command(command, auto_mode):
                    # User cancelled - record and exit the agent loop
                    tool_calls_log.append(
                        {
                            "tool": "shell",
                            "command": command,
                            "exit_code": -1,
                            "stdout": "User cancelled command execution",
                            "stderr": "",
                        }
                    )
                    user_cancelled = True
                    break

                # Execute command
                result = execute_command(command)

                # Show output
                if result.stdout:
                    console.print(result.stdout, style="dimmed", end="")
                if result.stderr:
                    err_console.print(result.stderr, style="error", end="")

                # Build result content
                result_content = []
                if result.stdout:
                    result_content.append(f"stdout:\n{result.stdout}")
                if result.stderr:
                    result_content.append(f"stderr:\n{result.stderr}")
                result_content.append(f"exit_code: {result.exit_code}")

                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc["id"],
                        "content": "\n".join(result_content),
                    }
                )

                # Log tool call
                tool_calls_log.append(
                    {
                        "tool": "shell",
                        "command": command,
                        "exit_code": result.exit_code,
                        "stdout": result.stdout[:500] if result.stdout else "",
                        "stderr": result.stderr[:500] if result.stderr else "",
                    }
                )

        # Exit agent loop if user cancelled
        if user_cancelled:
            break

    # Record conversation
    record_ape_conversation(user_input, final_response, tool_calls_log)


def run_fix(auto_mode: bool = False) -> None:
    """Run the fix command to fix the last failed command."""
    last_failed = get_last_failed_command()

    if not last_failed:
        console.print("No failed command found.")
        return

    cmd = last_failed.get("cmd", "")
    exit_code = last_failed.get("exit_code", 1)
    cwd = last_failed.get("cwd", os.getcwd())

    console.print(f"Last failed command detected: {cmd} (exit code: {exit_code})")

    # Build fix request
    fix_prompt = (
        f"Please help me fix the last failed command.\n"
        f"Command: {cmd}\n"
        f"Working directory: {cwd}\n"
        f"Exit code: {exit_code}\n\n"
        f"Please analyse the cause and execute the fix."
    )

    run_agent(fix_prompt, auto_mode)

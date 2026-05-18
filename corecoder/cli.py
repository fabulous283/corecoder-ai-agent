"""Interactive REPL - the user-facing terminal interface."""

import sys
import os
import argparse

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from prompt_toolkit import prompt as pt_prompt
from prompt_toolkit.history import FileHistory
from prompt_toolkit.key_binding import KeyBindings

from .agent import Agent
from .llm import LLM, LiteLLM
from .config import Config
from .session import save_session, load_session, list_sessions
from . import __version__

console = Console()


def _parse_args():
    p = argparse.ArgumentParser(
        prog="corecoder",
        description="Minimal AI coding agent. Works with any OpenAI-compatible LLM.",
    )
    p.add_argument("-m", "--model", help="Model name (default: $CORECODER_MODEL or gpt-4o)")
    p.add_argument("--base-url", help="API base URL (default: $OPENAI_BASE_URL)")
    p.add_argument("--api-key", help="API key (default: $OPENAI_API_KEY)")
    p.add_argument("-p", "--prompt", help="One-shot prompt (non-interactive mode)")
    p.add_argument("-r", "--resume", metavar="ID", help="Resume a saved session")
    p.add_argument("-v", "--version", action="version", version=f"%(prog)s {__version__}")
    return p.parse_args()


def main():
    args = _parse_args()
    config = Config.from_env()

    # CLI args override env vars
    if args.model:
        config.model = args.model
    if args.base_url:
        config.base_url = args.base_url
    if args.api_key:
        config.api_key = args.api_key

    if not config.api_key:
        console.print("[red bold]No API key found.[/]")
        console.print(
            "Set one of: OPENAI_API_KEY, DEEPSEEK_API_KEY, or CORECODER_API_KEY\n"
            "\nExamples:\n"
            "  # OpenAI\n"
            "  export OPENAI_API_KEY=sk-...\n"
            "\n"
            "  # DeepSeek\n"
            "  export OPENAI_API_KEY=sk-... OPENAI_BASE_URL=https://api.deepseek.com\n"
            "\n"
            "  # Ollama (local)\n"
            "  export OPENAI_API_KEY=ollama OPENAI_BASE_URL=http://localhost:11434/v1 CORECODER_MODEL=qwen2.5-coder\n"
        )
        sys.exit(1)

    llm_cls = LiteLLM if config.provider == "litellm" else LLM
    llm = llm_cls(
        model=config.model,
        api_key=config.api_key,
        base_url=config.base_url,
        temperature=config.temperature,
        max_tokens=config.max_tokens,
    )
    agent = Agent(llm=llm, max_context_tokens=config.max_context_tokens)
    agent.approval_callback = _approval_prompt

    # resume saved session
    if args.resume:
        loaded = load_session(args.resume)
        if loaded:
            agent.messages, loaded_model = loaded
            # restore the model from the saved session unless overridden by CLI
            if not args.model:
                agent.llm.model = loaded_model
                config.model = loaded_model
            console.print(f"[green]Resumed session: {args.resume} (model: {agent.llm.model})[/green]")
        else:
            console.print(f"[red]Session '{args.resume}' not found.[/red]")
            sys.exit(1)

    # one-shot mode
    if args.prompt:
        _run_once(agent, args.prompt)
        return

    # interactive REPL
    _repl(agent, config)


def _run_once(agent: Agent, prompt: str):
    """Non-interactive: run one prompt and exit."""
    def on_token(tok):
        print(tok, end="", flush=True)

    def on_tool(name, kwargs):
        console.print(f"\n[dim]> {name}({_brief(kwargs)})[/dim]")

    agent.chat(prompt, on_token=on_token, on_tool=on_tool)
    print()


def _repl(agent: Agent, config: Config):
    """Interactive read-eval-print loop."""
    console.print(Panel(
        f"[bold]CoreCoder[/bold] v{__version__}\n"
        f"Model: [cyan]{config.model}[/cyan]"
        + (f"  Base: [dim]{config.base_url}[/dim]" if config.base_url else "")
        + "\nType [bold]/help[/bold] for commands, [bold]Ctrl+C[/bold] to cancel, [bold]quit[/bold] to exit.",
        border_style="blue",
    ))

    hist_path = os.path.expanduser("~/.corecoder_history")
    history = FileHistory(hist_path)

    # Enter submits, Escape+Enter inserts a newline (for pasting code blocks etc.)
    kb = KeyBindings()

    @kb.add("enter")
    def _submit(event):
        event.current_buffer.validate_and_handle()

    @kb.add("escape", "enter")
    def _newline(event):
        event.current_buffer.insert_text("\n")

    while True:
        try:
            user_input = pt_prompt(
                "You > ",
                history=history,
                multiline=True,
                key_bindings=kb,
                prompt_continuation="...  ",
            ).strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\nBye!")
            break

        if not user_input:
            continue

        # built-in commands
        if user_input.lower() in ("quit", "exit", "/quit", "/exit"):
            break
        if user_input == "/help":
            _show_help()
            continue
        if user_input == "/reset":
            agent.reset()
            console.print("[yellow]Conversation reset.[/yellow]")
            continue
        if user_input == "/tokens":
            from .context import estimate_tokens
            p = agent.llm.total_prompt_tokens
            c = agent.llm.total_completion_tokens
            ctx = estimate_tokens(agent.messages)
            artifacts = len(agent.context.artifact_store.list())
            cache = agent.prompt_cache.summary()
            line = (
                f"API tokens: [cyan]{p}[/cyan] prompt + [cyan]{c}[/cyan] completion = [bold]{p+c}[/bold] total\n"
                f"Estimated context: [cyan]{ctx}[/cyan] tokens; artifacts: [cyan]{artifacts}[/cyan]\n"
                f"Stable prompt tokens: [cyan]{cache['stable_prompt_tokens']}[/cyan]; cache hash: [cyan]{cache['cacheable_prompt_hash']}[/cyan]"
            )
            cost = agent.llm.estimated_cost
            if cost is not None:
                line += f"  (~${cost:.4f})"
            console.print(line)
            continue
        if user_input == "/permissions":
            console.print(agent.workspace_policy.describe())
            console.print(f"Approval policy: [cyan]{agent.command_policy.approval_policy}[/cyan]")
            console.print("Approval categories: write/network/install may require confirmation; destructive is blocked.")
            console.print(agent.firewall.describe())
            continue
        if user_input == "/skills" or user_input.startswith("/skills "):
            _handle_skills_command(agent, user_input)
            continue
        if user_input == "/trace":
            if not agent.current_trace:
                console.print("[dim]No current run trace.[/dim]")
            else:
                console.print(agent.current_trace.summary())
            continue
        if user_input == "/runs":
            from .runtime import list_runs
            runs = list_runs()
            if not runs:
                console.print("[dim]No runs found.[/dim]")
            for run in runs:
                console.print(f"  [cyan]{run['run_id']}[/cyan] tools={run['tool_calls']} risks={run['risks']}")
            continue
        if user_input.startswith("/export-run"):
            from .runtime import export_run
            run_id = user_input[len("/export-run"):].strip()
            if not run_id:
                console.print("[red]Usage: /export-run <id>[/red]")
            else:
                console.print(export_run(run_id))
            continue
        if user_input == "/memory" or user_input.startswith("/memory "):
            _handle_memory_command(agent, user_input)
            continue
        if user_input == "/model" or user_input.startswith("/model "):
            new_model = user_input[7:].strip() if user_input.startswith("/model ") else ""
            if new_model:
                agent.llm.model = new_model
                config.model = new_model
                console.print(f"Switched to [cyan]{new_model}[/cyan]")
            else:
                console.print(f"Current model: [cyan]{config.model}[/cyan]")
            continue
        if user_input == "/compact":
            from .context import estimate_tokens
            before = estimate_tokens(agent.messages)
            compressed = agent.context.maybe_compress(agent.messages, agent.llm)
            after = estimate_tokens(agent.messages)
            if compressed:
                console.print(f"[green]Compressed: {before} → {after} tokens ({len(agent.messages)} messages)[/green]")
            else:
                console.print(f"[dim]Nothing to compress ({before} tokens, {len(agent.messages)} messages)[/dim]")
            continue
        if user_input == "/save":
            sid = save_session(agent.messages, config.model)
            console.print(f"[green]Session saved: {sid}[/green]")
            console.print(f"Resume with: corecoder -r {sid}")
            continue
        if user_input == "/diff":
            from .tools.edit import _changed_files
            if not _changed_files:
                console.print("[dim]No files modified this session.[/dim]")
            else:
                console.print(f"[bold]Files modified this session ({len(_changed_files)}):[/bold]")
                for f in sorted(_changed_files):
                    console.print(f"  [cyan]{f}[/cyan]")
            continue
        if user_input == "/sessions":
            sessions = list_sessions()
            if not sessions:
                console.print("[dim]No saved sessions.[/dim]")
            else:
                for s in sessions:
                    console.print(f"  [cyan]{s['id']}[/cyan] ({s['model']}, {s['saved_at']}) {s['preview']}")
            continue

        # call the agent
        streamed: list[str] = []

        def on_token(tok):
            streamed.append(tok)
            print(tok, end="", flush=True)

        def on_tool(name, kwargs):
            console.print(f"\n[dim]> {name}({_brief(kwargs)})[/dim]")

        try:
            response = agent.chat(user_input, on_token=on_token, on_tool=on_tool)
            if streamed:
                print()  # newline after streamed tokens
            else:
                # response wasn't streamed (came after tool calls)
                console.print(Markdown(response))
        except KeyboardInterrupt:
            console.print("\n[yellow]Interrupted.[/yellow]")
        except Exception as e:
            console.print(f"\n[red]Error: {e}[/red]")


def _show_help():
    console.print(Panel(
        "[bold]Commands:[/bold]\n"
        "  /help          Show this help\n"
        "  /reset         Clear conversation history\n"
        "  /model         Show current model\n"
        "  /model <name>  Switch model mid-conversation\n"
        "  /tokens        Show token usage\n"
        "  /permissions   Show workspace and command safety policy\n"
        "  /skills        Show/search skills and lessons\n"
        "  /trace         Show current run trace summary\n"
        "  /runs          List recent runs\n"
        "  /export-run ID Export one run as markdown\n"
        "  /memory        Show/search/add/clear memory\n"
        "  /compact       Compress conversation context\n"
        "  /diff          Show files modified this session\n"
        "  /save          Save session to disk\n"
        "  /sessions      List saved sessions\n"
        "  quit           Exit CoreCoder\n"
        "\n"
        "[bold]Input:[/bold]\n"
        "  Enter          Submit message\n"
        "  Esc+Enter      Insert newline (for pasting code)",
        title="CoreCoder Help",
        border_style="dim",
    ))


def _brief(kwargs: dict, maxlen: int = 80) -> str:
    s = ", ".join(f"{k}={repr(v)[:40]}" for k, v in kwargs.items())
    return s[:maxlen] + ("..." if len(s) > maxlen else "")


def _handle_memory_command(agent: Agent, command: str):
    rest = command[len("/memory"):].strip()
    if not rest:
        memories = agent.memory_store.recent()
        if not memories:
            console.print("[dim]No memories.[/dim]")
        for memory in memories:
            console.print(f"[cyan]{memory.type}[/cyan] {memory.content}")
        return
    if rest == "clear":
        agent.memory_store.clear()
        console.print("[yellow]Memory cleared.[/yellow]")
        return
    if rest.startswith("search "):
        query = rest[len("search "):].strip()
        for memory in agent.memory_store.search(query):
            console.print(f"[cyan]{memory.type}[/cyan] {memory.content}")
        return
    if rest.startswith("add "):
        from .memory import MemoryItem

        text = rest[len("add "):].strip()
        agent.memory_store.add(MemoryItem(type="user_preference", content=text, source="manual"))
        console.print("[green]Memory added.[/green]")
        return
    console.print("[red]Usage: /memory [search <q>|add <text>|clear][/red]")


def _handle_skills_command(agent: Agent, command: str):
    rest = command[len("/skills"):].strip()
    if rest.startswith("search "):
        query = rest[len("search "):].strip()
        results = agent.skill_router.route_explained(query, limit=5)
        for result in results:
            console.print(f"[cyan]{result.skill.name}[/cyan] score={result.score} {result.reason}")
        return
    if rest.startswith("lessons "):
        name = rest[len("lessons "):].strip()
        lessons = agent.skill_lesson_store.get(name)
        if not lessons:
            console.print("[dim]No lessons.[/dim]")
        for lesson in lessons:
            console.print(f"[cyan]{lesson.skill_name}[/cyan] {lesson.content} ({lesson.source})")
        return
    console.print("[bold]Skills:[/bold]")
    for skill in agent.skills:
        selected = any(result.skill.name == skill.name for result in agent.last_selected_skills)
        marker = "*" if selected else " "
        console.print(f"{marker} [cyan]{skill.name}[/cyan] tools={','.join(skill.tools)}")
        console.print(f"  {skill.prompt}")
        if skill.lessons:
            console.print(f"  lessons: {'; '.join(skill.lessons[:3])}")


def _approval_prompt(request):
    from .safety import ApprovalDecision

    console.print("[yellow bold]Approval required[/yellow bold]")
    console.print(f"Tool: [cyan]{request.tool}[/cyan]")
    console.print(f"Category: [cyan]{request.category}[/cyan] Risk: [cyan]{request.risk_level}[/cyan]")
    console.print(f"Reason: {request.reason}")
    if "command" in request.arguments:
        console.print(f"Command: {request.arguments['command']}")
    answer = input("Approve? [y/N] ").strip().lower()
    return ApprovalDecision(approved=answer in {"y", "yes"}, reason="approved by user" if answer in {"y", "yes"} else "rejected by user")

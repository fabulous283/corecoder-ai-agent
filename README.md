# CoreCoder

CoreCoder is a lightweight AI coding agent that runs in the terminal. It connects to OpenAI-compatible models or LiteLLM providers, then uses tool calling to inspect code, edit files, run commands, manage context, and keep task traces.

This repository is useful both as a runnable coding assistant and as a compact reference implementation of an agent loop similar to Claude Code-style tools.

## Features

- Agent loop with streaming model output and multi-round tool calling
- Local tools for file reading, exact-match editing, file search, content search, shell commands, and artifact access
- Safety checks for workspace access, sensitive files, dangerous commands, high-risk command approval, and prompt-injection-like tool output
- Layered context compression for long conversations and large tool outputs
- Session save/resume, run tracing, token counting, and rough cost estimation
- Lightweight skill routing, memory extraction, and role-based sub-agents
- pytest test suite covering tools, safety, context, memory, sessions, LiteLLM, and sub-agent permissions

## Tech Stack

Python 3.10+, OpenAI SDK, LiteLLM optional backend, JSON Schema, Rich, prompt_toolkit, pytest.

## Install

```bash
python -m pip install -e .
```

For development:

```bash
python -m pip install -e ".[dev]"
```

Optional provider/token-count extras:

```bash
python -m pip install -e ".[litellm,tiktoken]"
```

## Configuration

CoreCoder reads configuration from environment variables or a `.env` file.

```bash
export OPENAI_API_KEY=your-key
export CORECODER_MODEL=gpt-4o
corecoder
```

Use any OpenAI-compatible API by setting `OPENAI_BASE_URL`:

```bash
export OPENAI_API_KEY=your-key
export OPENAI_BASE_URL=https://api.deepseek.com
export CORECODER_MODEL=deepseek-chat
corecoder
```

Use LiteLLM for non-OpenAI-compatible providers:

```bash
export CORECODER_PROVIDER=litellm
export CORECODER_MODEL=anthropic/claude-3-haiku
corecoder
```

## Usage

Interactive mode:

```bash
corecoder
```

One-shot mode:

```bash
corecoder -p "summarize this project from source code"
```

Common REPL commands:

```text
/help          Show commands
/model         Show or switch model
/tokens        Show token usage and estimated cost
/permissions   Show workspace and command policy
/skills        Show selected skills
/trace         Show current run trace
/runs          List recent runs
/memory        Show/search/add/clear memory
/compact       Compress conversation context
/diff          Show files modified this session
/save          Save session
/sessions      List saved sessions
/reset         Clear conversation
quit           Exit
```

## Architecture

```text
corecoder/
  cli.py                 Terminal REPL and commands
  agent.py               Agent loop, tool execution, safety checks
  llm.py                 OpenAI-compatible and LiteLLM clients
  context.py             Context compression and artifact externalization
  runtime.py             Structured tool results and run traces
  session.py             Session persistence and redaction
  prompt.py              System prompt generation
  config.py              Environment-based configuration
  tools/                 Built-in tool implementations
  safety/                Workspace, command, approval, audit, redaction policies
  skills/                Skill registry, routing, lessons
  memory/                JSONL memory store and reflection
  agents/                Role-based sub-agent tool policies
  cache/                 Prompt and project cache metadata
```

## Safety Model

CoreCoder is designed to keep local automation controlled:

- File tools are limited to the current workspace by default.
- Sensitive paths such as `.env`, `.git`, private keys, token files, and password files are denied.
- Destructive commands are blocked.
- Network, install, shell-control, and write-like commands require approval in strict mode.
- Environment variables containing keys, tokens, secrets, or passwords are removed from shell execution.
- Suspicious untrusted tool output can block later high-risk tool calls.

## Run Tests

```bash
python -m pytest -q
```

## License

MIT

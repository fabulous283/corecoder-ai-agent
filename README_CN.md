# CoreCoder

CoreCoder 是一个运行在终端中的轻量级 AI Coding Agent。它可以接入 OpenAI-compatible 模型或 LiteLLM Provider，通过工具调用完成代码阅读、文件编辑、命令执行、上下文压缩、会话保存和任务追踪。

这个项目既可以作为可运行的编码助手，也可以作为学习 Claude Code/Codex 类 Agent 架构的精简实现。

## 核心能力

- 支持流式输出和多轮工具调用的 Agent Loop
- 内置文件读取、精确编辑、文件搜索、内容搜索、Shell 执行和 Artifact 读取等工具
- 支持工作区访问控制、敏感文件拦截、危险命令识别、高风险命令审批和 Prompt 注入风险检测
- 支持长上下文压缩和大工具输出外置存储
- 支持会话保存/恢复、运行 Trace、Token 统计和成本估算
- 支持轻量级技能路由、记忆提取和角色化子 Agent
- 使用 pytest 覆盖工具、安全、上下文、记忆、会话、LiteLLM 和子 Agent 权限等模块

## 技术栈

Python 3.10+、OpenAI SDK、LiteLLM、JSON Schema、Rich、prompt_toolkit、pytest。

## 安装

```bash
python -m pip install -e .
```

开发环境：

```bash
python -m pip install -e ".[dev]"
```

可选扩展：

```bash
python -m pip install -e ".[litellm,tiktoken]"
```

## 配置

CoreCoder 支持从环境变量或 `.env` 文件读取配置。

```bash
export OPENAI_API_KEY=your-key
export CORECODER_MODEL=gpt-4o
corecoder
```

接入 OpenAI-compatible API：

```bash
export OPENAI_API_KEY=your-key
export OPENAI_BASE_URL=https://api.deepseek.com
export CORECODER_MODEL=deepseek-chat
corecoder
```

使用 LiteLLM：

```bash
export CORECODER_PROVIDER=litellm
export CORECODER_MODEL=anthropic/claude-3-haiku
corecoder
```

## 使用方式

交互模式：

```bash
corecoder
```

单次任务：

```bash
corecoder -p "从源码分析这个项目"
```

常用命令：

```text
/help          查看帮助
/model         查看或切换模型
/tokens        查看 Token 用量和成本估算
/permissions   查看权限策略
/skills        查看技能路由
/trace         查看当前运行 Trace
/runs          查看历史运行记录
/memory        查看、搜索、添加或清空记忆
/compact       压缩上下文
/diff          查看本轮修改文件
/save          保存会话
/sessions      查看已保存会话
/reset         清空当前会话
quit           退出
```

## 项目结构

```text
corecoder/
  cli.py                 终端 REPL 和命令处理
  agent.py               Agent Loop、工具执行和安全检查
  llm.py                 OpenAI-compatible 和 LiteLLM 客户端
  context.py             上下文压缩和 Artifact 外置
  runtime.py             结构化工具结果和运行 Trace
  session.py             会话保存和脱敏
  prompt.py              系统提示词生成
  config.py              环境变量配置
  tools/                 内置工具
  safety/                工作区、命令、审批、审计和脱敏策略
  skills/                技能注册、路由和经验沉淀
  memory/                JSONL 记忆存储和反思提取
  agents/                子 Agent 角色权限
  cache/                 Prompt 和项目缓存元数据
```

## 安全机制

- 默认限制文件工具只能访问当前工作区。
- 拦截 `.env`、`.git`、私钥、token、secret、password 等敏感路径。
- 阻止破坏性命令。
- 严格模式下，网络、安装、写入和复杂 Shell 命令需要人工审批。
- Shell 执行时会移除包含 key、token、secret、password 的环境变量。
- 发现疑似 Prompt 注入内容后，会阻止后续高风险工具调用。

## 运行测试

```bash
python -m pytest -q
```

## License

MIT

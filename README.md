# petey

[![CI](https://github.com/ssweens/petey/workflows/CI/badge.svg)](https://github.com/ssweens/petey/actions)
[![PyPI version](https://badge.fury.io/py/petey.svg)](https://badge.fury.io/py/petey)
[![Python versions](https://img.shields.io/pypi/pyversions/petey.svg)](https://pypi.org/project/petey/)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](https://opensource.org/licenses/Apache-2.0)

OpenAI-compatible mock LLM server for testing applications without real API calls.

## Features

- **Dual Operating Modes**:
  - Queue mode: Pre-queue deterministic responses for testing
  - Parrot mode: Dynamic request parsing for interactive use
- **Full OpenAI API compatibility**:
  - `POST /v1/chat/completions` - Chat completions
  - `GET /v1/models` - Model discovery
- **Streaming SSE support**: Real Server-Sent Events streaming
- **Tool calling**: Single and parallel tool execution
- **Reasoning support**: Extended thinking content
- **Simple CLI**: Run as standalone server

## Installation

### From PyPI (Recommended)

```bash
pip install petey
```

### From Source

```bash
git clone https://github.com/ssweens/petey.git
cd petey
pip install -e .
```

### Development Installation

```bash
git clone https://github.com/ssweens/petey.git
cd petey
pip install -e ".[dev]"
```

## Quick Start

### Standalone Server

```bash
# Start with parrot mode (intelligent response parsing)
petey --parrot

# Custom host/port
petey --host 0.0.0.0 --port 8888 --parrot

# Enable debug logging
petey --parrot --debug
```

### In Python Code

```python
from petey import MockLLM

# Queue mode for deterministic testing
mock = MockLLM()
await mock.start()

mock.add_text_response("Hello, world!")
mock.add_tool_call("search", {"query": "test"})

# Use mock.base_url in your client
# ...

await mock.stop()

# Parrot mode for dynamic responses
async with MockLLM(parrot_mode=True) as mock:
    # Requests are parsed and responded to automatically
    pass
```

## Parrot Mode

Parrot mode intelligently parses JSON tool requests:

```json
// Single tool
{"tool": "search", "args": {"query": "test"}}

// Parallel tools
{"tools": [
    {"tool": "search", "args": {"query": "test"}},
    {"tool": "analyze", "args": {"data": "..."}}
]}

// Plain text
"Any plain text is echoed back"
```

## API Endpoints

### GET /v1/models

Returns available mock models:

```json
{
  "object": "list",
  "data": [
    {
      "id": "mock-gpt-4",
      "object": "model",
      "created": 1234567890,
      "owned_by": "mock"
    }
  ]
}
```

### POST /v1/chat/completions

OpenAI-compatible chat completions with streaming support.

## Development

### Running Tests

```bash
pytest
```

### Code Formatting

```bash
black petey/
```

### Type Checking

```bash
mypy petey/
```

## Contributing

We welcome contributions! Please see [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

### Security

If you discover a security vulnerability, please see our [Security Policy](.github/SECURITY.md) for reporting guidelines.

## License

Apache 2.0 - see [LICENSE](LICENSE) for details.

## Changelog

See [CHANGELOG.md](CHANGELOG.md) for version history.
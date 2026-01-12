# Examples

This directory contains examples of how to use petey in different scenarios.

## Running Examples

Make sure you have petey installed in development mode:

```bash
uv sync --dev
```

Then run any example:

```bash
uv run python examples/basic_queue.py
uv run python examples/parrot_mode.py
uv run python examples/streaming.py
uv run python examples/context_manager.py
```

## Examples

- **basic_queue.py**: Shows how to use petey with pre-queued deterministic responses
- **parrot_mode.py**: Demonstrates dynamic response parsing with parrot mode
- **streaming.py**: Example of streaming Server-Sent Events responses
- **context_manager.py**: Shows how to use petey as a context manager

## Integration with Testing Frameworks

These examples can be easily adapted for use with pytest or other testing frameworks:

```python
import pytest
from petey import MockLLM

@pytest.fixture
async def mock_llm():
    async with MockLLM() as mock:
        mock.add_text_response("Test response")
        yield mock

async def test_my_client(mock_llm):
    # Test your OpenAI client code here
    pass
```
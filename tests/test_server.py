"""Basic tests for petey server."""
import pytest
import httpx
from petey import MockLLM


@pytest.mark.asyncio
async def test_server_starts():
    """Test that server starts and stops cleanly."""
    async with MockLLM() as mock:
        assert mock.base_url.startswith("http://")
        assert mock.actual_port is not None


@pytest.mark.asyncio
async def test_models_endpoint():
    """Test that /v1/models endpoint returns model list."""
    async with MockLLM() as mock:
        async with httpx.AsyncClient() as client:
            resp = await client.get(f"{mock.base_url}/models")
            assert resp.status_code == 200
            data = resp.json()
            assert data["object"] == "list"
            assert len(data["data"]) > 0
            assert "mock-gpt" in data["data"][0]["id"]


@pytest.mark.asyncio
async def test_text_response():
    """Test queued text response."""
    async with MockLLM() as mock:
        mock.add_text_response("Hello, world!")

        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{mock.base_url}/chat/completions",
                json={
                    "messages": [{"role": "user", "content": "Hi"}],
                    "stream": False
                }
            )
            assert resp.status_code == 200
            data = resp.json()
            assert data["choices"][0]["message"]["content"] == "Hello, world!"


@pytest.mark.asyncio
async def test_parrot_mode_echo():
    """Test parrot mode echoes plain text."""
    async with MockLLM(parrot_mode=True) as mock:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{mock.base_url}/chat/completions",
                json={
                    "messages": [{"role": "user", "content": "Hello"}],
                    "stream": False
                }
            )
            assert resp.status_code == 200
            data = resp.json()
            assert data["choices"][0]["message"]["content"] == "Hello"


@pytest.mark.asyncio
async def test_parrot_mode_single_tool():
    """Test parrot mode parses single tool call."""
    async with MockLLM(parrot_mode=True) as mock:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{mock.base_url}/chat/completions",
                json={
                    "messages": [{"role": "user", "content": '{"tool": "search", "args": {"query": "test"}}'}],
                    "stream": False,
                    "tools": [
                        {
                            "type": "function",
                            "function": {
                                "name": "search",
                                "description": "Search",
                                "parameters": {}
                            }
                        }
                    ]
                }
            )
            assert resp.status_code == 200
            data = resp.json()
            assert data["choices"][0]["message"]["tool_calls"] is not None
            assert data["choices"][0]["message"]["tool_calls"][0]["function"]["name"] == "search"


@pytest.mark.asyncio
async def test_streaming_response():
    """Test streaming text response."""
    async with MockLLM() as mock:
        mock.add_streaming_response("Hello streaming!")

        async with httpx.AsyncClient() as client:
            async with client.stream(
                "POST",
                f"{mock.base_url}/chat/completions",
                json={
                    "messages": [{"role": "user", "content": "Hi"}],
                    "stream": True
                }
            ) as resp:
                assert resp.status_code == 200
                chunks = []
                async for line in resp.aiter_lines():
                    if line.startswith("data: "):
                        chunk_data = line[6:]
                        if chunk_data != "[DONE]":
                            chunks.append(chunk_data)

                assert len(chunks) > 0


@pytest.mark.asyncio
async def test_tool_call_response():
    """Test queued tool call response."""
    async with MockLLM() as mock:
        mock.add_tool_call("search", {"query": "test query"})

        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{mock.base_url}/chat/completions",
                json={
                    "messages": [{"role": "user", "content": "Search for test"}],
                    "stream": False
                }
            )
            assert resp.status_code == 200
            data = resp.json()
            assert data["choices"][0]["message"]["tool_calls"] is not None
            tool_call = data["choices"][0]["message"]["tool_calls"][0]
            assert tool_call["function"]["name"] == "search"


@pytest.mark.asyncio
async def test_reset_clears_responses():
    """Test that reset clears queued responses."""
    async with MockLLM() as mock:
        mock.add_text_response("First")
        mock.add_text_response("Second")
        assert mock.remaining_responses == 2

        mock.reset()
        assert mock.remaining_responses == 0

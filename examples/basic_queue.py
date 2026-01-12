"""
Basic example of using petey with queue mode for deterministic testing.
"""
import asyncio
import httpx
from petey import MockLLM


async def basic_queue_example():
    """Example of using petey with pre-queued responses."""
    mock = MockLLM()
    await mock.start()
    
    # Queue some responses
    mock.add_text_response("Hello! How can I help you today?")
    mock.add_tool_call("search", {"query": "python async programming"})
    mock.add_text_response("I found some great resources about async programming!")
    
    # Use the mock with httpx (like you would with OpenAI)
    async with httpx.AsyncClient() as client:
        # First request - simple text response
        response = await client.post(
            f"{mock.base_url}/v1/chat/completions",
            json={
                "model": "mock-gpt-4",
                "messages": [{"role": "user", "content": "Hello!"}]
            }
        )
        print("Response 1:", response.json())
        
        # Second request - tool call
        response = await client.post(
            f"{mock.base_url}/v1/chat/completions",
            json={
                "model": "mock-gpt-4",
                "messages": [{"role": "user", "content": "Search for async programming"}]
            }
        )
        print("Response 2:", response.json())
        
        # Third request - another text response
        response = await client.post(
            f"{mock.base_url}/v1/chat/completions",
            json={
                "model": "mock-gpt-4",
                "messages": [{"role": "user", "content": "What did you find?"}]
            }
        )
        print("Response 3:", response.json())
    
    await mock.stop()


if __name__ == "__main__":
    asyncio.run(basic_queue_example())
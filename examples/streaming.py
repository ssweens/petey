"""
Example of streaming responses from petey.
"""
import asyncio
import httpx
from petey import MockLLM


async def streaming_example():
    """Example of streaming responses with queue mode."""
    mock = MockLLM()
    await mock.start()
    
    # Queue a streaming response
    mock.add_text_response("This is a streaming response that comes in chunks.")
    
    async with httpx.AsyncClient() as client:
        async with client.stream(
            "POST",
            f"{mock.base_url}/v1/chat/completions",
            json={
                "model": "mock-gpt-4",
                "messages": [{"role": "user", "content": "Stream me a response"}],
                "stream": True
            }
        ) as response:
            print("Streaming response:")
            async for line in response.aiter_lines():
                if line.startswith("data: ") and not line.endswith("[DONE]"):
                    print(f"  {line[6:]}")  # Remove "data: " prefix
    
    await mock.stop()


if __name__ == "__main__":
    asyncio.run(streaming_example())
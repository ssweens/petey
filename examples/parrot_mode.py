"""
Example of using petey with parrot mode for dynamic responses.
"""
import asyncio
import httpx
from petey import MockLLM


async def parrot_mode_example():
    """Example of using petey with dynamic parrot mode."""
    async with MockLLM(parrot_mode=True) as mock:
        async with httpx.AsyncClient() as client:
            # Plain text - will be echoed back
            response = await client.post(
                f"{mock.base_url}/v1/chat/completions",
                json={
                    "model": "mock-gpt-4",
                    "messages": [{"role": "user", "content": "Hello world!"}]
                }
            )
            print("Plain text response:", response.json())
            
            # JSON single tool call
            response = await client.post(
                f"{mock.base_url}/v1/chat/completions",
                json={
                    "model": "mock-gpt-4",
                    "messages": [{"role": "user", "content": '{"tool": "search", "args": {"query": "test"}}'}]
                }
            )
            print("Single tool response:", response.json())
            
            # JSON parallel tools
            response = await client.post(
                f"{mock.base_url}/v1/chat/completions",
                json={
                    "model": "mock-gpt-4",
                    "messages": [{"role": "user", "content": '{"tools": [{"tool": "search", "args": {"query": "python"}}, {"tool": "analyze", "args": {"data": "results"}}]}'}]
                }
            )
            print("Parallel tools response:", response.json())


if __name__ == "__main__":
    asyncio.run(parrot_mode_example())
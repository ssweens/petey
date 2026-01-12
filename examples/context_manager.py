"""
Example of using petey as a context manager for easier setup/teardown.
"""
import asyncio
import httpx
from petey import MockLLM


async def context_manager_example():
    """Example using MockLLM as a context manager."""
    
    # Queue mode with context manager
    async with MockLLM() as mock:
        # Add some responses
        mock.add_text_response("I'm running in a context manager!")
        mock.add_tool_call("calculate", {"expression": "2 + 2"})
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{mock.base_url}/v1/chat/completions",
                json={
                    "model": "mock-gpt-4",
                    "messages": [{"role": "user", "content": "Hello context!"}]
                }
            )
            print("Response:", response.json())
    
    print("Mock server automatically stopped")


if __name__ == "__main__":
    asyncio.run(context_manager_example())
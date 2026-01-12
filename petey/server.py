"""Mock LLM provider using aiohttp for testing."""
import asyncio
import json
import logging
from typing import Any, Optional

from aiohttp import web

logger = logging.getLogger(__name__)


class MockLLM:
    """
    Mock LLM provider for testing without real API calls.

    Runs a real HTTP server that clients can connect to,
    allowing tests to run offline and deterministically.
    """

    def __init__(self, host: str = "127.0.0.1", port: int = 0, parrot_mode: bool = False):
        """
        Initialize mock LLM.

        Args:
            host: Host to bind to
            port: Port to listen on (0 = dynamic allocation)
            parrot_mode: If True, dynamically parse prompts for tool requests
        """
        self.host = host
        self.port = port
        self.actual_port: Optional[int] = None
        self._parrot_mode = parrot_mode
        self._responses: list[dict[str, Any] | str] = []
        self._request_count = 0
        self._parrot_call_counter = 0
        self._app: Optional[web.Application] = None
        self._runner: Optional[web.AppRunner] = None
        self._site: Optional[web.TCPSite] = None

    def add_text_response(
        self,
        content: str,
        *,
        finish_reason: str = "stop",
        reasoning: Optional[str] = None
    ) -> None:
        """
        Queue a text completion response as SSE streaming.

        Args:
            content: The text content to return
            finish_reason: Completion finish reason (stop, length, etc.)
            reasoning: Optional reasoning content to stream before/with text
        """
        self._responses.append(("__text__", content, finish_reason, reasoning))
        logger.info(f"Queued text response: {content[:50]}... (reasoning: {bool(reasoning)})")

    def add_tool_call(
        self,
        tool_name: str,
        params: dict[str, Any],
        *,
        tool_call_id: Optional[str] = None,
        reasoning: Optional[str] = None,
    ) -> None:
        """
        Queue a tool call response as SSE streaming.

        Args:
            tool_name: Name of the tool to call
            params: Tool parameters
            tool_call_id: Optional tool call ID
            reasoning: Optional reasoning content to stream before tool call
        """
        if tool_call_id is None:
            tool_call_id = f"call_mock_{len(self._responses)}"

        self._responses.append(("__tool_call__", tool_name, params, tool_call_id, reasoning))
        logger.info(f"Queued tool call: {tool_name}({params}) reasoning={bool(reasoning)}")

    def add_parallel_tool_calls(
        self,
        tool_calls: list[tuple[str, dict[str, Any]]],
    ) -> None:
        """
        Queue multiple tool calls in a single assistant message (parallel execution).

        This simulates the OpenAI API pattern where a single assistant response
        can contain multiple tool_calls that should be executed in parallel.

        Args:
            tool_calls: List of (tool_name, params) tuples

        Example:
            mock_llm.add_parallel_tool_calls([
                ("glob", {"pattern": "**/*.py"}),
                ("grep", {"pattern": "TODO"}),
            ])
        """
        calls_with_ids = []
        for i, (tool_name, params) in enumerate(tool_calls):
            tool_call_id = f"call_parallel_{len(self._responses)}_{i}"
            calls_with_ids.append((tool_name, params, tool_call_id))

        self._responses.append(("__parallel_tool_calls__", calls_with_ids))
        tool_names = [name for name, _, _ in calls_with_ids]
        logger.info(f"Queued parallel tool calls: {tool_names}")

    def add_streaming_response(self, content: str) -> None:
        """
        Queue a streaming SSE response.

        Args:
            content: The text content to stream
        """
        # Store as string marker for streaming
        self._responses.append(f"__stream__{content}")
        logger.info(f"Queued streaming response: {content[:50]}...")

    def add_raw_sse_response(
        self,
        chunks: list[str],
        *,
        include_done: bool = True,
    ) -> None:
        """
        Queue a raw SSE response with pre-serialized JSON chunks.

        Args:
            chunks: List of JSON strings (no data: prefix) to emit as SSE
            include_done: Whether to append a [DONE] marker
        """
        self._responses.append(("__raw_sse__", chunks, include_done))
        logger.info(f"Queued raw SSE response: {len(chunks)} chunks")

    def _parse_parrot_request(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> tuple[str, Any]:
        """
        Parse messages to detect tool requests in parrot mode.

        Args:
            messages: OpenAI messages array
            tools: OpenAI tools array from request

        Returns:
            Tuple of (response_type, response_data)
            - ("text", content) for text responses
            - ("tool_call", (name, params, id)) for single tool
            - ("parallel_tools", [(name, params, id), ...]) for parallel

        Raises:
            ValueError: If tool name not in tool definitions
        """
        if not messages:
            return ("text", "")

        # Check if the last message is a tool result - if so, return text to complete the turn
        last_message_obj = messages[-1]
        if last_message_obj.get("role") == "tool":
            logger.info("Parrot mode: detected tool result message, returning text completion")
            return ("text", "")

        # Get last user message
        last_message = last_message_obj.get("content", "")
        if not isinstance(last_message, str):
            return ("text", str(last_message) if last_message else "")

        # Build map of available tool names
        available_tools = {
            tool.get("function", {}).get("name"): tool
            for tool in tools
            if tool.get("type") == "function"
        }

        # Try JSON parsing
        try:
            parsed = json.loads(last_message)
        except (json.JSONDecodeError, ValueError):
            # Not JSON, treat as plain text
            return ("text", last_message)

        # Check for single tool format: {"tool": "name", "args": {...}}
        if isinstance(parsed, dict) and "tool" in parsed:
            tool_name = parsed.get("tool")
            if tool_name not in available_tools:
                available = sorted(available_tools.keys())
                raise ValueError(
                    f"Invalid tool name '{tool_name}'. Available tools: {available}"
                )
            params = parsed.get("args", {})
            tool_call_id = f"call_parrot_{self._parrot_call_counter}"
            self._parrot_call_counter += 1
            return ("tool_call", (tool_name, params, tool_call_id))

        # Check for parallel tools format: {"tools": [{"tool": "name", "args": {...}}, ...]}
        if isinstance(parsed, dict) and "tools" in parsed:
            tool_list = parsed.get("tools", [])
            if not isinstance(tool_list, list):
                return ("text", last_message)

            calls_with_ids = []
            for tool_spec in tool_list:
                if not isinstance(tool_spec, dict) or "tool" not in tool_spec:
                    continue

                tool_name = tool_spec.get("tool")
                if tool_name not in available_tools:
                    available = sorted(available_tools.keys())
                    raise ValueError(
                        f"Invalid tool name '{tool_name}'. Available tools: {available}"
                    )
                params = tool_spec.get("args", {})
                tool_call_id = f"call_parrot_{self._parrot_call_counter}"
                self._parrot_call_counter += 1
                calls_with_ids.append((tool_name, params, tool_call_id))

            if calls_with_ids:
                return ("parallel_tools", calls_with_ids)

        # Not a tool request, treat as plain text
        return ("text", last_message)

    async def _handle_text_response(
        self,
        request: web.Request,
        content: str,
        finish_reason: str,
        stream_requested: bool,
        reasoning: Optional[str] = None,
    ) -> web.Response:
        """
        Handle text response (streaming or non-streaming).

        Args:
            request: aiohttp request object (needed for streaming)
            content: Text content to return
            finish_reason: Completion finish reason (stop, length, etc.)
            stream_requested: Whether SSE streaming is requested
            reasoning: Optional reasoning content

        Returns:
            Response object (JSON or SSE)
        """
        if not stream_requested:
            # Non-streaming JSON response
            return web.json_response({
                "id": "mock-response",
                "object": "chat.completion",
                "created": 1234567890,
                "model": "mock-model",
                "choices": [{
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": content,
                    },
                    "finish_reason": finish_reason
                }],
                "usage": {
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "total_tokens": 0,
                    "input_tokens": 0,
                    "output_tokens": 0
                }
            })

        # SSE Streaming response
        response = web.StreamResponse()
        response.content_type = "text/event-stream"
        response.headers["Cache-Control"] = "no-cache"
        response.headers["Connection"] = "keep-alive"
        await response.prepare(request)

        # Reasoning chunk (if present)
        if reasoning:
            reasoning_chunk = {
                "id": "mock-response",
                "object": "chat.completion.chunk",
                "created": 1234567890,
                "model": "mock-model",
                "choices": [{
                    "index": 0,
                    "delta": {
                        "role": "assistant",
                        "content": "",
                        "reasoning": reasoning,
                        "reasoning_details": [{"type": "reasoning.text", "text": reasoning}]
                    },
                    "finish_reason": None
                }]
            }
            await response.write(f"data: {json.dumps(reasoning_chunk)}\n\n".encode())

        # Text content chunk
        text_chunk = {
            "id": "mock-response",
            "object": "chat.completion.chunk",
            "created": 1234567890,
            "model": "mock-model",
            "choices": [{
                "index": 0,
                "delta": {
                    "role": "assistant",
                    "content": content,
                },
                "finish_reason": None
            }]
        }
        await response.write(f"data: {json.dumps(text_chunk)}\n\n".encode())

        # Finish chunk
        finish = {
            "id": "mock-response",
            "object": "chat.completion.chunk",
            "created": 1234567890,
            "model": "mock-model",
            "choices": [{
                "index": 0,
                "delta": {},
                "finish_reason": finish_reason
            }],
            "usage": {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "input_tokens": 0,
                "output_tokens": 0
            }
        }
        await response.write(f"data: {json.dumps(finish)}\n\n".encode())
        await response.write(b"data: [DONE]\n\n")
        await response.write_eof()
        return response

    async def _handle_tool_call_response(
        self,
        request: web.Request,
        tool_name: str,
        params: dict[str, Any],
        tool_call_id: str,
        stream_requested: bool,
        reasoning: Optional[str] = None,
    ) -> web.Response:
        """
        Handle single tool call response (streaming or non-streaming).

        Args:
            request: aiohttp request object (needed for streaming)
            tool_name: Name of the tool being called
            params: Tool parameters
            tool_call_id: Tool call ID
            stream_requested: Whether SSE streaming is requested
            reasoning: Optional reasoning content to stream before tool call

        Returns:
            Response object (JSON or SSE)
        """
        if not stream_requested:
            # Non-streaming JSON response with tool call
            return web.json_response({
                "id": "mock-response",
                "object": "chat.completion",
                "created": 1234567890,
                "model": "mock-model",
                "choices": [{
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [{
                            "index": 0,
                            "id": tool_call_id,
                            "type": "function",
                            "function": {
                                "name": tool_name,
                                "arguments": json.dumps(params),
                            }
                        }]
                    },
                    "finish_reason": "tool_calls"
                }],
                "usage": {
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "total_tokens": 0,
                    "input_tokens": 0,
                    "output_tokens": 0
                }
            })

        # SSE Streaming response
        response = web.StreamResponse()
        response.content_type = "text/event-stream"
        response.headers["Cache-Control"] = "no-cache"
        response.headers["Connection"] = "keep-alive"
        await response.prepare(request)

        if reasoning:
            reasoning_chunk = {
                "id": "mock-response",
                "object": "chat.completion.chunk",
                "created": 1234567890,
                "model": "mock-model",
                "choices": [{
                    "index": 0,
                    "delta": {
                        "role": "assistant",
                        "content": "",
                        "reasoning": reasoning,
                        "reasoning_details": [{"type": "reasoning.text", "text": reasoning}]
                    },
                    "finish_reason": None
                }]
            }
            await response.write(f"data: {json.dumps(reasoning_chunk)}\n\n".encode())

        # Tool call delta chunk
        tool_delta = {
            "id": "mock-response",
            "object": "chat.completion.chunk",
            "created": 1234567890,
            "model": "mock-model",
            "choices": [{
                "index": 0,
                "delta": {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [{
                        "index": 0,
                        "id": tool_call_id,
                        "type": "function",
                        "function": {
                            "name": tool_name,
                            "arguments": json.dumps(params),
                        }
                    }]
                },
                "finish_reason": None
            }]
        }
        await response.write(f"data: {json.dumps(tool_delta)}\n\n".encode())

        # Finish chunk
        finish = {
            "id": "mock-response",
            "object": "chat.completion.chunk",
            "created": 1234567890,
            "model": "mock-model",
            "choices": [{
                "index": 0,
                "delta": {},
                "finish_reason": "tool_calls"
            }],
            "usage": {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "input_tokens": 0,
                "output_tokens": 0
            }
        }
        await response.write(f"data: {json.dumps(finish)}\n\n".encode())
        await response.write(b"data: [DONE]\n\n")
        await response.write_eof()
        return response

    async def _handle_parallel_tool_calls_response(
        self,
        request: web.Request,
        calls_with_ids: list[tuple[str, dict[str, Any], str]],
        stream_requested: bool,
    ) -> web.Response:
        """
        Handle parallel tool calls response (streaming or non-streaming).

        Args:
            request: aiohttp request object (needed for streaming)
            calls_with_ids: List of (tool_name, params, tool_call_id) tuples
            stream_requested: Whether SSE streaming is requested

        Returns:
            Response object (JSON or SSE)
        """
        # Build tool_calls array
        tool_calls_array = []
        for i, (tool_name, params, tool_call_id) in enumerate(calls_with_ids):
            tool_calls_array.append({
                "index": i,
                "id": tool_call_id,
                "type": "function",
                "function": {
                    "name": tool_name,
                    "arguments": json.dumps(params),
                }
            })

        if not stream_requested:
            # Non-streaming JSON response with multiple tool calls
            return web.json_response({
                "id": "mock-response",
                "object": "chat.completion",
                "created": 1234567890,
                "model": "mock-model",
                "choices": [{
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": tool_calls_array
                    },
                    "finish_reason": "tool_calls"
                }],
                "usage": {
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "total_tokens": 0,
                    "input_tokens": 0,
                    "output_tokens": 0
                }
            })

        # SSE Streaming response
        response = web.StreamResponse()
        response.content_type = "text/event-stream"
        response.headers["Cache-Control"] = "no-cache"
        response.headers["Connection"] = "keep-alive"
        await response.prepare(request)

        # Parallel tool calls delta chunk
        tool_delta = {
            "id": "mock-response",
            "object": "chat.completion.chunk",
            "created": 1234567890,
            "model": "mock-model",
            "choices": [{
                "index": 0,
                "delta": {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": tool_calls_array
                },
                "finish_reason": None
            }]
        }
        await response.write(f"data: {json.dumps(tool_delta)}\n\n".encode())

        # Finish chunk
        finish = {
            "id": "mock-response",
            "object": "chat.completion.chunk",
            "created": 1234567890,
            "model": "mock-model",
            "choices": [{
                "index": 0,
                "delta": {},
                "finish_reason": "tool_calls"
            }],
            "usage": {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "input_tokens": 0,
                "output_tokens": 0
            }
        }
        await response.write(f"data: {json.dumps(finish)}\n\n".encode())
        await response.write(b"data: [DONE]\n\n")
        await response.write_eof()
        return response

    async def _handle_raw_sse_response(
        self,
        request: web.Request,
        chunks: list[str],
        stream_requested: bool,
        include_done: bool = True,
    ) -> web.Response:
        """
        Handle raw SSE response with pre-serialized JSON chunks.

        Args:
            request: aiohttp request object (needed for streaming)
            chunks: JSON strings to emit as SSE events
            stream_requested: Whether SSE streaming is requested
            include_done: Whether to append a [DONE] marker
        """
        if not stream_requested:
            return web.json_response(
                {"error": "Raw SSE responses require stream=true"},
                status=400,
            )

        response = web.StreamResponse()
        response.content_type = "text/event-stream"
        response.headers["Cache-Control"] = "no-cache"
        response.headers["Connection"] = "keep-alive"
        await response.prepare(request)

        for chunk in chunks:
            await response.write(f"data: {chunk}\n\n".encode())

        if include_done:
            await response.write(b"data: [DONE]\n\n")

        await response.write_eof()
        return response

    async def _handle_models(self, request: web.Request) -> web.Response:
        """Handle GET /v1/models - return available mock models."""
        return web.json_response({
            "object": "list",
            "data": [
                {
                    "id": "mock-gpt-4",
                    "object": "model",
                    "created": 1234567890,
                    "owned_by": "mock",
                    "capabilities": {
                        "tools": True,
                        "vision": False
                    }
                },
                {
                    "id": "mock-gpt-3.5-turbo",
                    "object": "model",
                    "created": 1234567890,
                    "owned_by": "mock",
                    "capabilities": {
                        "tools": True,
                        "vision": False
                    }
                }
            ]
        })

    async def _handle_chat_completion(self, request: web.Request) -> web.Response:
        """Handle POST /v1/chat/completions request."""
        self._request_count += 1

        # Log request details for debugging
        body = None
        raw_body = None
        try:
            body = await request.json()
            messages = body.get('messages', [])
            logger.info(f"Request #{self._request_count}: {len(messages)} messages, "
                       f"{len(self._responses)} responses queued")
            if messages:
                last_msg = messages[-1]
                content_preview = str(last_msg.get('content', ''))[:100]
                logger.info(f"  Last message role={last_msg.get('role')}, content={content_preview}")
        except Exception as e:
            try:
                raw_body = await request.text()
                body = json.loads(raw_body) if raw_body else {}
            except Exception:
                body = {}
            logger.debug(f"Failed to log request details: {e}")

        stream_requested = False
        if isinstance(body, dict):
            stream_requested = bool(body.get("stream", False))
        if not stream_requested:
            raw_preview = ""
            if raw_body:
                raw_preview = raw_body[:500]
            elif isinstance(body, dict):
                raw_preview = json.dumps(body)[:500]
            logger.debug(
                "MockLLM request #%s missing stream=true content_type=%s body=%s",
                self._request_count,
                request.headers.get("Content-Type"),
                raw_preview,
            )

        # Check if we have responses queued (queue mode takes precedence)
        if not self._responses and not self._parrot_mode:
            logger.error(f"No responses queued for request #{self._request_count}")
            return web.json_response(
                {"error": "No mock responses configured"},
                status=500,
            )

        # PARROT MODE: If no responses but parrot mode enabled, parse and respond
        if not self._responses and self._parrot_mode:
            messages = body.get("messages", []) if isinstance(body, dict) else []
            tools = body.get("tools", []) if isinstance(body, dict) else []

            try:
                response_type, response_data = self._parse_parrot_request(messages, tools)
            except ValueError as e:
                # Tool validation failed - return OpenAI error format
                logger.warning(f"Parrot mode tool validation error: {e}")
                return web.json_response(
                    {
                        "error": {
                            "message": str(e),
                            "type": "invalid_request_error",
                            "code": "invalid_tool",
                        }
                    },
                    status=400,
                )

            if response_type == "text":
                logger.info(f"Parrot mode: echoing text response #{self._request_count}")
                return await self._handle_text_response(request, response_data, "stop", stream_requested)
            elif response_type == "tool_call":
                name, params, tid = response_data
                logger.info(f"Parrot mode: returning tool call #{self._request_count}: {name}")
                return await self._handle_tool_call_response(request, name, params, tid, stream_requested)
            elif response_type == "parallel_tools":
                tool_names = [name for name, _, _ in response_data]
                logger.info(f"Parrot mode: returning parallel tool calls #{self._request_count}: {tool_names}")
                return await self._handle_parallel_tool_calls_response(request, response_data, stream_requested)

            return web.json_response(
                {"error": "Unknown parrot response type"},
                status=500,
            )

        # QUEUE MODE: Pop next response (FIFO)
        response_data = self._responses.pop(0)

        # Handle text responses (SSE streaming)
        if isinstance(response_data, tuple) and response_data[0] == "__text__":
            if len(response_data) == 4:
                _, content, finish_reason, reasoning = response_data
            else:
                _, content, finish_reason = response_data
                reasoning = None

            logger.info(f"Returning {'streaming' if stream_requested else 'non-stream'} text #{self._request_count}")
            return await self._handle_text_response(request, content, finish_reason, stream_requested, reasoning)

        # Handle tool call responses (SSE streaming)
        if isinstance(response_data, tuple) and response_data[0] == "__tool_call__":
            if len(response_data) == 5:
                _, tool_name, params, tool_call_id, reasoning = response_data
            else:
                _, tool_name, params, tool_call_id = response_data
                reasoning = None
            logger.info(f"Returning {'streaming' if stream_requested else 'non-stream'} tool call #{self._request_count}: {tool_name}")
            return await self._handle_tool_call_response(
                request,
                tool_name,
                params,
                tool_call_id,
                stream_requested,
                reasoning,
            )

        # Handle parallel tool calls (multiple tools in one assistant message)
        if isinstance(response_data, tuple) and response_data[0] == "__parallel_tool_calls__":
            _, calls_with_ids = response_data
            tool_names = [name for name, _, _ in calls_with_ids]
            logger.info(f"Returning {'streaming' if stream_requested else 'non-stream'} parallel tool calls #{self._request_count}: {tool_names}")
            return await self._handle_parallel_tool_calls_response(request, calls_with_ids, stream_requested)

        # Handle text streaming responses
        if isinstance(response_data, str) and response_data.startswith("__stream__"):
            content = response_data.replace("__stream__", "")
            logger.info(f"Returning {'streaming' if stream_requested else 'non-stream'} response #{self._request_count}")

            if not stream_requested:
                return web.json_response({
                    "id": "mock-response",
                    "object": "chat.completion",
                    "created": 1234567890,
                    "model": "mock-model",
                    "choices": [{
                        "index": 0,
                        "message": {
                            "role": "assistant",
                            "content": content,
                        },
                        "finish_reason": "stop"
                    }],
                    "usage": {
                        "prompt_tokens": 0,
                        "completion_tokens": 0,
                        "total_tokens": 0,
                        "input_tokens": 0,
                        "output_tokens": 0
                    }
                })

            response = web.StreamResponse()
            response.content_type = "text/event-stream"
            response.headers["Cache-Control"] = "no-cache"
            response.headers["Connection"] = "keep-alive"
            await response.prepare(request)

            # Send chunks
            chunks = content.split()
            for chunk in chunks:
                delta = {
                    "id": f"chatcmpl-mock-{self._request_count}",
                    "object": "chat.completion.chunk",
                    "created": 1234567890,
                    "model": "test-model",
                    "choices": [
                        {
                            "index": 0,
                            "delta": {"content": chunk + " "},
                            "finish_reason": None,
                        }
                    ],
                }
                await response.write(f"data: {json.dumps(delta)}\n\n".encode())
                await asyncio.sleep(0.01)  # Small delay between chunks

            # Send final chunk
            final_delta = {
                "id": f"chatcmpl-mock-{self._request_count}",
                "object": "chat.completion.chunk",
                "created": 1234567890,
                "model": "test-model",
                "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
            }
            await response.write(f"data: {json.dumps(final_delta)}\n\n".encode())
            await response.write(b"data: [DONE]\n\n")
            await response.write_eof()
            return response

        # Handle raw SSE responses
        if isinstance(response_data, tuple) and response_data[0] == "__raw_sse__":
            if len(response_data) == 3:
                _, chunks, include_done = response_data
            else:
                _, chunks = response_data
                include_done = True
            logger.info(f"Returning raw SSE response #{self._request_count}")
            return await self._handle_raw_sse_response(
                request,
                chunks,
                stream_requested,
                include_done,
            )

        # Regular JSON response
        logger.info(f"Returning JSON response #{self._request_count}")
        return web.json_response(response_data)

    async def start(self) -> str:
        """Start the mock HTTP server.

        Returns:
            The actual base URL of the server
        """
        self._app = web.Application()
        self._app.router.add_post("/v1/chat/completions", self._handle_chat_completion)
        self._app.router.add_get("/v1/models", self._handle_models)

        self._runner = web.AppRunner(self._app)
        await self._runner.setup()

        self._site = web.TCPSite(self._runner, self.host, self.port)
        await self._site.start()

        # Get the actual port (important if port=0 was used)
        if self._site._server:
            sock = self._site._server.sockets[0]
            self.actual_port = sock.getsockname()[1]
        else:
            self.actual_port = self.port

        logger.info(f"MockLLM server started at {self.base_url}")
        return self.base_url

    async def stop(self) -> None:
        """Stop the mock HTTP server."""
        if self._site:
            await self._site.stop()
            self._site = None
        if self._runner:
            await self._runner.cleanup()
            self._runner = None
        self._app = None

        logger.info("MockLLM server stopped")

    def reset(self) -> None:
        """Clear all queued responses."""
        self._responses.clear()
        self._request_count = 0
        logger.info("MockLLM responses cleared")

    @property
    def base_url(self) -> str:
        """Get the base URL of the mock server."""
        port = self.actual_port if self.actual_port is not None else self.port
        return f"http://{self.host}:{port}/v1"

    @property
    def remaining_responses(self) -> int:
        """Get count of remaining queued responses."""
        return len(self._responses)

    @property
    def request_count(self) -> int:
        """Get total number of requests handled."""
        return self._request_count

    async def __aenter__(self):
        """Async context manager entry."""
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        # Check for unused responses
        if self._responses and exc_type is None:
            logger.warning(
                f"MockLLM: {len(self._responses)} unused responses remaining. "
                "Did you forget to call them?"
            )

        await self.stop()

"""Command-line interface for petey mock server."""
import argparse
import asyncio
import logging
import sys

from petey.server import MockLLM


async def main_async():
    parser = argparse.ArgumentParser(
        description="Run petey mock LLM server",
        prog="petey"
    )
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind to (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8080, help="Port to listen on (default: 8080)")
    parser.add_argument(
        "--parrot",
        action="store_true",
        help="Enable parrot mode (intelligent response parsing)",
    )
    parser.add_argument("--debug", action="store_true", help="Enable debug logging")

    args = parser.parse_args()

    if args.debug:
        logging.basicConfig(level=logging.DEBUG)
    else:
        logging.basicConfig(level=logging.INFO)

    logger = logging.getLogger(__name__)

    try:
        async with MockLLM(host=args.host, port=args.port, parrot_mode=args.parrot) as mock:
            logger.info(f"petey server running at: {mock.base_url}")
            print(f"petey running at: {mock.base_url}")
            print(f"Parrot mode: {'ON' if args.parrot else 'OFF'}")
            print("Available endpoints:")
            print(f"  POST {mock.base_url}/chat/completions")
            print(f"  GET  {mock.base_url}/models")
            print("\nPress Ctrl+C to stop")

            while True:
                await asyncio.sleep(1)
    except KeyboardInterrupt:
        print("\nShutting down...")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Server error: {e}", exc_info=True)
        sys.exit(1)


def main():
    """Entry point for CLI."""
    asyncio.run(main_async())


if __name__ == "__main__":
    main()

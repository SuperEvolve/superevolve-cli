"""Frozen desktop entry point. Worker configuration still travels via stdin."""
import sys


def main():
    # Windows uses the local code page for pipes, including redirected --help and JSON.
    if sys.platform == "win32":
        for stream in (sys.stdout, sys.stderr):
            if stream is not None and not stream.isatty():
                stream.reconfigure(encoding="utf-8")
    if sys.argv[1:2] == ["--se-worker-presence"]:
        from superevolve.presence import main as presence
        return presence(sys.argv[2:])
    if sys.argv[1:] == ["--se-worker-bridge"]:
        import asyncio
        import json

        from superevolve.bridge import worker
        return asyncio.run(worker(json.load(sys.stdin)))
    from superevolve.cli import run
    return run()


if __name__ == "__main__":
    sys.exit(main())

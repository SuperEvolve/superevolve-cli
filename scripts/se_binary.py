"""Frozen desktop entry point. Worker configuration still travels via stdin."""
import sys


def main():
    # Windows NUL can report isatty() even when its code page cannot encode --help.
    if sys.platform == "win32":
        for stream in (sys.stdout, sys.stderr):
            if stream is not None:
                stream.reconfigure(encoding="utf-8")
    if sys.argv[1:2] == ["--se-worker-presence"]:
        from superevolve.presence import main as presence
        return presence(sys.argv[2:])
    if sys.argv[1:] == ["--se-worker-bridge"]:
        import asyncio
        import json

        from superevolve.bridge import worker
        return asyncio.run(worker(json.load(sys.stdin)))
    if sys.argv[1:] == ["--se-worker-telemetry"]:
        from superevolve.telemetry import main as telemetry
        return telemetry()
    if sys.argv[1:] == ["--se-worker-panel"]:
        from superevolve.panel import main as panel
        return panel()
    from superevolve.cli import run
    return run()


if __name__ == "__main__":
    sys.exit(main())

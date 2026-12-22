"""Create a localized sample from the read-only SE preview."""
import argparse
import json
import subprocess
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("request", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("sample", type=Path)
    parser.add_argument("--title", required=True)
    parser.add_argument("--driver", required=True)
    parser.add_argument("--cli", default="se")
    args = parser.parse_args()
    if args.output.exists() or args.sample.exists():
        parser.error("Choose unused output paths")
    raw = subprocess.check_output([
        args.cli, "benchmark", "author", "start", "--requirements", "@" + str(args.request.resolve(strict=True)),
        "--title", args.title, "--driver", args.driver, "--dry-run", "--json",
    ])
    language = json.loads(raw)["language"]
    if language not in ("zh", "en"):
        parser.error("Unsupported preview language")
    subprocess.run([args.cli, "benchmark", "init", str(args.sample), "--language", language], check=True)
    with args.output.open("xb") as destination:
        destination.write(raw)


if __name__ == "__main__":
    main()

"""Create a localized sample from the read-only SE preview."""
import argparse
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
    subprocess.run([
        args.cli, "benchmark", "author", "start", "--requirements", "@" + str(args.request.resolve(strict=True)),
        "--title", args.title, "--driver", args.driver, "--dry-run", "--json",
        "--output", str(args.output), "--sample-dir", str(args.sample),
    ], check=True)


if __name__ == "__main__":
    main()

"""Choose task language and evaluation policy before handing the job to the service."""
import argparse
import json
import re
from pathlib import Path

from ..errors import invalid_input
from ..i18n import LOCALE_DIR, _, spoken

# BeginDatasetUploadRequest.name in the contract.
DATASET_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{1,62}$")
TERMS = json.loads((LOCALE_DIR / "zh/benchmark.json").read_text(encoding="utf-8"))


def ensure_publishable(directory: Path) -> None:
    """A local replay stays local even when imported from a nested Git directory."""
    resolved = directory.resolve()
    roots = {directory, *directory.parents, resolved, *resolved.parents}
    if any((parent / ".se-acceptance").is_file() for parent in roots) or any(directory.glob("*/.se-acceptance")):
        raise invalid_input(_("Internal acceptance data cannot be registered as a benchmark. Run the acceptance checks locally."))


def language_flag(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--language", choices=["zh", "en"], help=_("language for task instructions; defaults to the request language, then the system language"))


def purpose_flag(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--purpose", choices=["regression", "comparison", "evolution"],
                        help=_("regression and comparison use all tasks; evolution keeps a held-out test set"))


def task_language(text: str, choice: str | None) -> str:
    if choice:
        return choice
    if re.search(TERMS["zh"] + r"|in Chinese\b", text, re.IGNORECASE):
        return "zh"
    if re.search(TERMS["en"] + r"|in English\b", text, re.IGNORECASE):
        return "en"
    if re.search(r"[\u4e00-\u9fff]", text):
        return "zh"
    if re.search(r"[a-zA-Z]{2,}\s+[a-zA-Z]{2,}", text):
        return "en"
    return spoken()


def select_split(args: argparse.Namespace, text: str, directory: Path | None = None) -> None:
    # Never rewrite an existing partition or silently drop a holdout for mixed intents.
    if args.auto_split is not None or getattr(args, "base_version", None) is not None:
        return
    if directory is not None and (directory / "splits.json").is_file():
        return
    purpose = args.purpose
    if not purpose:
        positive, excluded = re.subn(TERMS["no_holdout"] + r"|\b(?:without|no|do not need) (?:an? )?(?:independent )?(?:holdout|acceptance set)\b", "", text, flags=re.IGNORECASE)
        if re.search(TERMS["evolution"] + r"|\b(evol(?:ve|ution)|holdout|acceptance)\b", positive, re.IGNORECASE):
            purpose = "evolution"
        elif excluded or re.search(TERMS["regression"] + r"|\b(regression|comparison|no split)\b", text, re.IGNORECASE):
            purpose = "regression"
    if purpose in ("regression", "comparison"):
        args.auto_split = "train=1"
    elif purpose == "evolution":
        args.auto_split = "train=0.6,dev=0.2,test=0.2"

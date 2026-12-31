"""superevolve_sdk: the Python thin client of SuperEvolve's public API.

Async, on httpx. `Client` sends the contract's requests to the service that serves them; `models`
are the contract's schemas (attrs classes, `from_dict`/`to_dict`, an unknown field kept in
`additional_properties`, a status or type any string); the helpers follow the streams, upload
packages and wait for runs, reading through failures that pass (`Patience`).
"""

from . import models
from ._contract import ERROR_CODES, SERVICE_NAMES, SERVICES, Service
from .acceptances import download_accepted_bundle, wait_for_acceptance
from .authoring import download_draft_task
from .client import ENGINE_NAMES, SDK_VERSION, Client, Retry, user_agent
from .datasets import download_dataset
from .errors import ApiConnectionError, ApiError, ConfigError, IntegrityError
from .pack import pack_directory
from .packages import agent_packages_pointer, download_agent_packages
from .runs import wait_for_eval_run
from .sse import ServerEvent, follow, server_events
from .streams import Streamed, follow_authoring_events, follow_results
from .upload import (
    DownloadedHarness,
    UploadProgress,
    download_harness_archive,
    download_plaza_agent_archive,
    push_harness_version,
    sha256_of,
    upload_dataset,
    upload_harness_candidate,
)
from .waiting import Patience

__all__ = [
    "ENGINE_NAMES",
    "ERROR_CODES",
    "SDK_VERSION",
    "SERVICES",
    "SERVICE_NAMES",
    "ApiConnectionError",
    "ApiError",
    "Client",
    "ConfigError",
    "DownloadedHarness",
    "IntegrityError",
    "Patience",
    "Retry",
    "ServerEvent",
    "Service",
    "Streamed",
    "UploadProgress",
    "agent_packages_pointer",
    "download_accepted_bundle",
    "download_agent_packages",
    "download_dataset",
    "download_draft_task",
    "download_harness_archive", "download_plaza_agent_archive",
    "follow",
    "follow_authoring_events",
    "follow_results",
    "models",
    "pack_directory",
    "push_harness_version",
    "server_events",
    "sha256_of",
    "upload_dataset",
    "upload_harness_candidate",
    "user_agent",
    "wait_for_acceptance",
    "wait_for_eval_run",
]

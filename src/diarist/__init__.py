"""Diarist: a local-first memory layer for AI agents."""

from .api import FetchResult, ForgetResult, Project, RecordResult, Vault, VaultStatus
from .errors import (
    DiaristError,
    EncryptionError,
    LifecycleError,
    RecoveryRequiredError,
    RepositoryError,
    ValidationError,
    VaultBusyError,
)
from .models import Memory
from .safety import SecretDetectedError

__version__ = "2.0.0"

__all__ = [
    "Vault",
    "VaultStatus",
    "Memory",
    "FetchResult",
    "ForgetResult",
    "Project",
    "RecordResult",
    "DiaristError",
    "EncryptionError",
    "LifecycleError",
    "RecoveryRequiredError",
    "RepositoryError",
    "ValidationError",
    "VaultBusyError",
    "SecretDetectedError",
]

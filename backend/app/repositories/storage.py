"""Resume file storage seam (SPEC 5.1, 18).

Abstract ``Storage`` with a local-filesystem implementation for this phase.
A private Supabase Storage bucket (with signed temporary URLs) is a later
phase; ``SupabaseStorage`` below marks that seam.
"""
import os
from abc import ABC, abstractmethod

# Default local store: backend/storage (gitignored). Resolved relative to this
# file so it does not depend on the process working directory.
_DEFAULT_BASE_DIR = os.path.normpath(
    os.path.join(os.path.dirname(__file__), "..", "..", "storage")
)


class Storage(ABC):
    @abstractmethod
    def save(self, key: str, data: bytes) -> str: ...

    @abstractmethod
    def read(self, path: str) -> bytes: ...


class LocalStorage(Storage):
    def __init__(self, base_dir: str = _DEFAULT_BASE_DIR) -> None:
        self._base_dir = base_dir

    def save(self, key: str, data: bytes) -> str:
        path = os.path.join(self._base_dir, key)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)
        return path

    def read(self, path: str) -> bytes:
        with open(path, "rb") as f:
            return f.read()


class SupabaseStorage(Storage):
    """Seam for a later phase: a private Supabase Storage bucket for resumes
    (SPEC 5.1, 18), serving signed temporary URLs instead of filesystem paths.
    Not implemented this phase.
    """

    def save(self, key: str, data: bytes) -> str:
        raise NotImplementedError("SupabaseStorage is a later phase")

    def read(self, path: str) -> bytes:
        raise NotImplementedError("SupabaseStorage is a later phase")

"""In-memory ownership of the original bytes for one session."""

from uuid import uuid4


class SessionResources:
    def __init__(self, owner: str) -> None:
        self._owner = owner
        self._uploads: dict[str, bytes] = {}

    @property
    def size_bytes(self) -> int:
        return sum(len(content) for content in self._uploads.values())

    def acquire(self, owner: str, content: bytes) -> str:
        self._check_owner(owner)
        handle = uuid4().hex
        self._uploads[handle] = content
        return handle

    def read(self, owner: str, handle: str) -> bytes:
        self._check_owner(owner)
        return self._uploads[handle]

    def release(self, owner: str, handle: str) -> None:
        self._check_owner(owner)
        del self._uploads[handle]

    def _check_owner(self, owner: str) -> None:
        if owner != self._owner:
            raise PermissionError("This upload is unavailable to the current session.")

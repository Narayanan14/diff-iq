"""In-memory ownership of original uploads and active reads for one session."""

from collections.abc import Iterator
from contextlib import contextmanager
from threading import RLock
from uuid import uuid4


class SessionResources:
    def __init__(self, owner: str) -> None:
        self._owner = owner
        self._uploads: dict[str, bytes] = {}
        self._pins: dict[str, tuple[bytes, int]] = {}
        self._lock = RLock()

    @property
    def size_bytes(self) -> int:
        with self._lock:
            return sum(map(len, self._uploads.values())) + sum(
                len(content)
                for handle, (content, _) in self._pins.items()
                if handle not in self._uploads
            )

    def acquire(self, owner: str, content: bytes) -> str:
        self._check_owner(owner)
        with self._lock:
            handle = uuid4().hex
            self._uploads[handle] = content
            return handle

    def read(self, owner: str, handle: str) -> bytes:
        self._check_owner(owner)
        with self._lock:
            return self._uploads[handle]

    @contextmanager
    def pin(self, owner: str, handle: str) -> Iterator[bytes]:
        """Keep the admitted original alive and accounted for until the reader exits."""
        self._check_owner(owner)
        with self._lock:
            content = self._uploads[handle]
            _, count = self._pins.get(handle, (content, 0))
            self._pins[handle] = (content, count + 1)
        try:
            yield content
        finally:
            with self._lock:
                _, count = self._pins[handle]
                if count == 1:
                    del self._pins[handle]
                else:
                    self._pins[handle] = (content, count - 1)

    def release(self, owner: str, handle: str) -> None:
        self._check_owner(owner)
        with self._lock:
            del self._uploads[handle]

    def _check_owner(self, owner: str) -> None:
        if owner != self._owner:
            raise PermissionError("This upload is unavailable to the current session.")

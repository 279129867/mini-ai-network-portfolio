from __future__ import annotations

import shutil
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


ROOT = Path(__file__).resolve().parents[1]
LOCAL_TMP = ROOT / ".tmp"


@contextmanager
def local_tempdir() -> Iterator[Path]:
    """Temporary directory inside the workspace (sandbox-friendly)."""
    LOCAL_TMP.mkdir(parents=True, exist_ok=True)
    # create a normal directory; tempfile.TemporaryDirectory sets restrictive
    # permissions that can make cleanup fail under Windows sandboxes
    path = LOCAL_TMP / f"test-{uuid.uuid4().hex}"
    path.mkdir()
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)

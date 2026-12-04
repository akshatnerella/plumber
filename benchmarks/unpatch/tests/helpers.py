import os
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

HERE = Path(__file__).parent
FIX = HERE / "fixtures"
FAKE = str(HERE / "fake_claude.py")


def copy_tiny() -> Path:
    tmp = Path(tempfile.mkdtemp())
    shutil.copytree(FIX / "tiny", tmp / "tiny")
    return tmp / "tiny"


@contextmanager
def fake_agent(action: str | Path | None = None):
    env = {"CLAUDE_BIN": FAKE}
    if action is not None:
        env["FAKE_CLAUDE_ACTION"] = str(action if Path(str(action)).is_absolute() else FIX / "actions" / action)
    with mock.patch.dict(os.environ, env):
        os.environ.pop("FAKE_CLAUDE_EXIT", None)
        yield

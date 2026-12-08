# Touches only a test file: the sibling still fails, but there is no guard to remove.
from pathlib import Path

Path("tests").mkdir(exist_ok=True)
n = len(list(Path("tests").glob("test_*.py")))
Path(f"tests/test_repro_{n}.py").write_text("def test_placeholder():\n    assert True\n")

"""Run the synthetic evaluation scenarios and write docs/EVAL.md."""
import os
import sys
from pathlib import Path

os.environ.setdefault("JWT_SECRET_KEY", "evaluation-only-secret-key-with-32-plus-characters")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.evaluation.scenarios import run_all, to_markdown  # noqa: E402

results = run_all()
markdown = to_markdown(results)
target = Path(__file__).resolve().parents[2] / "docs" / "EVAL.md"
target.write_text(markdown, encoding="utf-8")
print(markdown)
sys.exit(0 if all(r["passed"] for r in results) else 1)

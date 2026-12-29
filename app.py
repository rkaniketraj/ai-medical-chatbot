"""Launch the MedTriage AI Gradio app."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from medtriage.config import Settings
from medtriage.ui import build_app


def main() -> None:
    settings = Settings.from_env()
    settings.exports_dir.mkdir(parents=True, exist_ok=True)
    settings.index_dir.mkdir(parents=True, exist_ok=True)
    demo = build_app(settings)
    demo.launch(server_name=settings.server_name, server_port=settings.server_port)


if __name__ == "__main__":
    main()

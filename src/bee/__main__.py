"""``python -m bee``. Absolute import so PyInstaller can use this file as its entry point."""

from bee.app import main

raise SystemExit(main())

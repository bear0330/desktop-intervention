import sys
from pathlib import Path

from BackgroundLauncher import BackgroundLauncher
from desktop_intervention.Entrypoint import main


if __name__ == "__main__":
    executable = Path(sys.executable).resolve()
    if executable.stem == "desktop-intervention-background":
        raise SystemExit(BackgroundLauncher(executable.parent).run(sys.argv[1:] or ["api"]))

    main()

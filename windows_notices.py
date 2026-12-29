"""Collect runtime notices alongside the Windows executable before archiving."""
from importlib.metadata import distribution
from pathlib import Path
import shutil
import sys


def main():
    target = Path("dist/ETS2Radio/Notices")
    target.mkdir(exist_ok=True)
    runtime = Path(sys.base_prefix)
    shutil.copyfile(runtime / "LICENSE.txt", target / "Python.txt")
    for file in (runtime / "tcl").rglob("*"):
        if file.is_file() and file.name.lower().startswith(("license", "copying")):
            shutil.copyfile(file, target / ("Tcl-Tk-" + "-".join(file.relative_to(runtime / "tcl").parts)))
    for pkg in ("pywin32", "pyinstaller"):
        for item in distribution(pkg).files or ():
            if item.name.lower().startswith(("license", "copying")):
                shutil.copyfile(item.locate(), target / (pkg + "-" + item.name))
    print("Notices", sorted(p.name for p in target.iterdir()))


if __name__ == "__main__":
    main()

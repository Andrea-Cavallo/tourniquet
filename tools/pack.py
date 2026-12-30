"""Packs the built executable with its licenses. Run after blood build: python tools/pack.py <target>"""
from pathlib import Path
import os
import shutil
import subprocess
import sys

target = sys.argv[1]
exe = Path("tourniquet.exe" if os.name == "nt" else "tourniquet")
version = subprocess.run([exe.resolve(), "--version"], capture_output=True, text=True, check=True).stdout.strip()
assert f'version: "{version}"' in Path("package.blood").read_text(encoding="utf8"), f"package.blood is not at {version}"

name = f"tourniquet-{version}-{target}"
folder = Path("dist") / name
shutil.rmtree("dist", ignore_errors=True)
folder.mkdir(parents=True)
for file in (exe, "LICENSE", "README.md", "CHANGELOG.md"):
    shutil.copy2(file, folder)
shutil.copytree("licenses", folder / "licenses")
print(shutil.make_archive(f"dist/{name}", "zip" if os.name == "nt" else "gztar", "dist", name))
shutil.rmtree(folder)

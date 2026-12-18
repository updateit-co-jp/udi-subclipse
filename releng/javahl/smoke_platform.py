"""Run an isolated JavaHL smoke test on the matching Windows or macOS host."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from preflight_native import MAC_CPU, WINDOWS, verify


def jni_for(target, directory):
    if target == WINDOWS:
        files = [p for p in directory.iterdir() if p.name.lower() == "libsvnjavahl-1.dll"]
    else:
        files = [p for p in directory.iterdir()
                 if p.name in {"libsvnjavahl-1.dylib", "libsvnjavahl-1.jnilib"}]
    if len(files) != 1:
        raise ValueError("expected exactly one staged JavaHL JNI file")
    return files[0]


def launch(target, version, api, directory):
    if sys.platform != ("win32" if target == WINDOWS else "darwin"):
        raise ValueError(f"{target} must run on its target operating system")
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("expected a numeric JavaHL version, e.g. 1.15.0")
    home = os.environ.get("JAVA_HOME")
    if not home:
        raise ValueError("set JAVA_HOME to the target JDK 21")
    java = Path(home).resolve(strict=True) / "bin" / ("java.exe" if target == WINDOWS else "java")
    api, directory = api.resolve(strict=True), directory.resolve(strict=True)
    if not java.is_file() or not api.is_file() or api.suffix.lower() != ".jar":
        raise ValueError("expected a JDK and a JavaHL API JAR")
    if any(os.pathsep in str(p) or re.search(r"[\0-\x1f]", str(p)) for p in (api, directory)):
        raise ValueError("ambiguous class or library path")
    verify(target, directory)
    jni = jni_for(target, directory)
    source = Path(__file__).resolve().with_name("JavaHLSmoke.java")
    with tempfile.TemporaryDirectory(prefix="javahl-") as temp:
        root = Path(temp).resolve()
        empty = root / "empty"
        empty.mkdir()
        # Do not inherit JVM arguments, DYLD overrides or a developer's library PATH.
        env = {k: os.environ[k] for k in ("LANG", "LC_ALL") if k in os.environ}
        env.update({k: str(root) for k in ("HOME", "TMPDIR", "TEMP", "TMP")})
        if target == WINDOWS:
            if not os.environ.get("SystemRoot"):
                raise ValueError("missing Windows SystemRoot")
            system = Path(os.environ["SystemRoot"])
            env.update(SystemRoot=str(system), WINDIR=str(system), USERPROFILE=str(root),
                       APPDATA=str(root), LOCALAPPDATA=str(root),
                       PATH=os.pathsep.join(map(str, (directory, system / "System32", system))))
        else:
            # Relocatable install names are required by the static preflight.
            env["PATH"] = "/usr/bin:/bin"
        subprocess.run([str(java), "-XX:-UsePerfData", f"-Duser.home={root}",
                        f"-Djava.io.tmpdir={root}", f"-Djava.library.path={empty}",
                        f"-Dsubversion.native.library={jni}", "--class-path", str(api),
                        str(source), version, str(api), str(jni), str(directory), str(root),
                        target], env=env, cwd=root, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=(WINDOWS, *MAC_CPU))
    parser.add_argument("version")
    parser.add_argument("api", type=Path)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        launch(args.target, args.version, args.api, args.directory)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{args.target}: {error}\n")

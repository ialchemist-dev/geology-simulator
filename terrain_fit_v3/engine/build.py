#!/usr/bin/env python3
"""
On-demand C++17 builder for the SPACE 1.0 + Roering Nonlinear Diffusion shared library.

Compiles `space_lem.cpp` into an out-of-tree content-hashed build directory
(`$SPACE_LEM_BUILD_DIR` or `<system temp>/space_lem_release_build`) so zero
compiled binaries are ever written inside `release_src/`.
"""

from pathlib import Path
import hashlib
import os
import platform
import shutil
import subprocess
import sys
import tempfile


ENGINE_DIR = Path(__file__).resolve().parent
SRC_CPP = ENGINE_DIR / "space_lem.cpp"


def _default_compiler() -> str:
    env_cxx = os.environ.get("CXX")
    if env_cxx:
        return env_cxx
    if platform.system() == "Darwin" and Path("/usr/bin/clang++").exists():
        return "/usr/bin/clang++"
    for cand in ("clang++", "g++", "c++"):
        found = shutil.which(cand)
        if found:
            return found
    raise RuntimeError("No C++17 compiler found (tried $CXX, clang++, g++, c++).")


def _lib_suffix() -> str:
    sys_name = platform.system()
    if sys_name == "Darwin":
        return ".dylib"
    if sys_name == "Windows":
        return ".dll"
    return ".so"


def get_source_sha256() -> str:
    return hashlib.sha256(SRC_CPP.read_bytes()).hexdigest()


def ensure_library(force_rebuild: bool = False, strict_warnings: bool = False) -> Path:
    """Compile `space_lem.cpp` if missing or forced; return path to compiled shared library."""
    src_sha = get_source_sha256()[:12]
    build_root = Path(
        os.environ.get("SPACE_LEM_BUILD_DIR")
        or (Path(tempfile.gettempdir()) / "space_lem_release_build")
    ).resolve()
    build_root.mkdir(parents=True, exist_ok=True)
    lib_path = build_root / f"libspace_lem_{src_sha}{_lib_suffix()}"

    if lib_path.exists() and not force_rebuild:
        return lib_path

    cxx = _default_compiler()
    tmp_out = build_root / f".tmp_libspace_lem_{src_sha}_{os.getpid()}{_lib_suffix()}"
    cmd = [
        cxx,
        "-O3",
        "-std=c++17",
        "-Wall",
        "-Wextra",
        "-fno-math-errno",
        "-shared",
        "-fPIC",
        str(SRC_CPP),
        "-o",
        str(tmp_out),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        if tmp_out.exists():
            tmp_out.unlink()
        raise RuntimeError(
            f"C++17 compilation failed (rc={proc.returncode}):\n{proc.stderr}"
        )
    if strict_warnings and (proc.stderr.strip() or proc.stdout.strip()):
        if tmp_out.exists():
            tmp_out.unlink()
        raise RuntimeError(
            f"Compiler emitted warnings under strict_warnings=True:\n{proc.stderr}\n{proc.stdout}"
        )
    os.replace(tmp_out, lib_path)
    return lib_path


def main() -> int:
    force = "--force" in sys.argv
    strict = "--strict-warnings" in sys.argv
    lib = ensure_library(force_rebuild=force, strict_warnings=strict)
    print(f"Built {lib} (src sha256={get_source_sha256()[:12]})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

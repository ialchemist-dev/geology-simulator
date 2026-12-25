#!/usr/bin/env python3
"""
Out-of-tree C++17 + OpenMP builder for `space_lem_v2_fv.cpp` (CP116-B / PERM_4A-1).

Compiles standalone Voronoi-Delaunay Finite-Volume `space_lem_v2_fv.cpp` into
`$SPACE_LEM_V2_FV_BUILD_DIR` (default `/tmp/space_lem_v2_fv_build`) with
content-hashed filename `libspace_lem_v2_fv_<sha12>.dylib` (or `.so`),
strictly enforcing `-Wall -Wextra -Werror -fno-math-errno -fno-fast-math`
and zero compiled binaries inside the workspace package.
"""

from __future__ import annotations

from pathlib import Path
import hashlib
import os
import platform
import shutil
import subprocess
import sys


PKG_DIR = Path(__file__).resolve().parent
SRC_CPP = PKG_DIR / "space_lem_v2_fv.cpp"

LIBOMP_INCLUDE_CANDIDATES = (
    "/opt/homebrew/opt/libomp/include",
    "/usr/local/opt/libomp/include",
)
LIBOMP_LIB_CANDIDATES = (
    "/opt/homebrew/opt/libomp/lib",
    "/usr/local/opt/libomp/lib",
)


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


def _find_libomp() -> tuple[str, str]:
    inc_dir = os.environ.get("LIBOMP_INCLUDE")
    lib_dir = os.environ.get("LIBOMP_LIB")
    if not inc_dir:
        for cand in LIBOMP_INCLUDE_CANDIDATES:
            if (Path(cand) / "omp.h").is_file():
                inc_dir = cand
                break
    if not lib_dir:
        for cand in LIBOMP_LIB_CANDIDATES:
            if (Path(cand) / "libomp.dylib").is_file() or (Path(cand) / "libomp.so").is_file():
                lib_dir = cand
                break
    if not inc_dir or not lib_dir:
        raise RuntimeError(
            "OpenMP runtime (libomp) not found; set LIBOMP_INCLUDE and LIBOMP_LIB."
        )
    return inc_dir, lib_dir


def get_source_sha256(src_cpp: Path = SRC_CPP) -> str:
    return hashlib.sha256(Path(src_cpp).read_bytes()).hexdigest()


def build_command(src_cpp: Path, out_lib: Path) -> list[str]:
    cxx = _default_compiler()
    sys_name = platform.system()
    cmd = [
        cxx,
        "-O3",
        "-std=c++17",
        "-Wall",
        "-Wextra",
        "-Werror",
        "-fno-math-errno",
        "-fno-fast-math",
        "-shared",
        "-fPIC",
    ]
    if sys_name == "Darwin":
        inc_dir, lib_dir = _find_libomp()
        cmd.extend([
            "-Xpreprocessor",
            "-fopenmp",
            f"-I{inc_dir}",
            f"-L{lib_dir}",
            "-lomp",
            f"-Wl,-rpath,{lib_dir}",
        ])
    else:
        cmd.append("-fopenmp")
    cmd.extend([str(src_cpp), "-o", str(out_lib)])
    return cmd


def ensure_library_v2_fv(
    force_rebuild: bool = False,
    build_dir: Path | str | None = None,
    src_cpp: Path = SRC_CPP,
) -> Path:
    """Compile `space_lem_v2_fv.cpp` out-of-tree with `-Wall -Wextra -Werror -fno-fast-math`."""
    src_cpp = Path(src_cpp).resolve()
    if not src_cpp.is_file():
        raise FileNotFoundError(f"space_lem_v2_fv.cpp missing: {src_cpp}")
    src_sha = get_source_sha256(src_cpp)[:12]
    if build_dir is not None:
        build_root = Path(build_dir).resolve()
    else:
        env_dir = os.environ.get("SPACE_LEM_V2_FV_BUILD_DIR")
        build_root = Path(env_dir).resolve() if env_dir else (Path("/tmp") / "space_lem_v2_fv_build")
    if PKG_DIR.resolve() in (build_root, *build_root.parents):
        raise RuntimeError(
            f"Refusing in-tree build directory inside package: {build_root}"
        )
    build_root.mkdir(parents=True, exist_ok=True)
    lib_path = build_root / f"libspace_lem_v2_fv_{src_sha}{_lib_suffix()}"

    if lib_path.is_file() and not force_rebuild:
        return lib_path

    tmp_out = build_root / f".tmp_libspace_lem_v2_fv_{src_sha}_{os.getpid()}{_lib_suffix()}"
    cmd = build_command(src_cpp, tmp_out)
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        if tmp_out.exists():
            tmp_out.unlink()
        raise RuntimeError(
            f"C++17 OpenMP compilation failed (rc={proc.returncode}):\n"
            f"CMD: {' '.join(cmd)}\nSTDERR:\n{proc.stderr}\nSTDOUT:\n{proc.stdout}"
        )
    if proc.stderr.strip() or proc.stdout.strip():
        if tmp_out.exists():
            tmp_out.unlink()
        raise RuntimeError(
            f"Compiler emitted non-empty diagnostics under strict zero-warning check:\n"
            f"STDERR:\n{proc.stderr}\nSTDOUT:\n{proc.stdout}"
        )
    os.chmod(tmp_out, 0o755)
    os.replace(tmp_out, lib_path)
    return lib_path


def main() -> int:
    force = "--force" in sys.argv
    build_dir = None
    for i, a in enumerate(sys.argv[1:], 1):
        if a == "--build-dir" and i + 1 < len(sys.argv):
            build_dir = sys.argv[i + 1]
    lib = ensure_library_v2_fv(force_rebuild=force, build_dir=build_dir)
    lib_sha = hashlib.sha256(lib.read_bytes()).hexdigest()
    print(f"Built {lib} (src_sha256={get_source_sha256()[:12]}, lib_sha256={lib_sha[:12]})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

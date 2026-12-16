"""Local builds and subprocess boundaries. The harness never installs dependencies."""

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".local"
LEAN = ROOT / "lean"
ORACLE = LEAN / ".lake/build/bin" / ("policy-oracle.exe" if os.name == "nt" else "policy-oracle")
PIN = "9a34cb44b9c0cc6d73d0bf2f2f7ff1112678df1c"
TOOLCHAIN = "leanprover/lean4:v4.35.0"


def run(*argv, cwd=ROOT, stdin=None) -> str:
    tmp = LOCAL / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    env = {
        **os.environ,
        "PYTHONDONTWRITEBYTECODE": "1",
        "GIT_OPTIONAL_LOCKS": "0",
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_TERMINAL_PROMPT": "0",
        "ELAN_OFFLINE": "1",
        "LAKE_NO_CACHE": "1",
        "DOTNET_CLI_TELEMETRY_OPTOUT": "1",
        "DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE": "1",
        "DOTNET_NOLOGO": "1",
        "DOTNET_CLI_HOME": str(LOCAL / "dotnet-home"),
        "TMP": str(tmp),
        "TEMP": str(tmp),
        "TMPDIR": str(tmp),
    }
    proc = subprocess.run(
        argv,
        cwd=cwd,
        env=env,
        input=stdin,
        capture_output=True,
        timeout=300,
        check=False,
        encoding="utf-8",
        errors="strict",
    )
    if proc.returncode:
        detail = (proc.stdout + proc.stderr).strip()[-1800:]
        raise RuntimeError(f"{Path(argv[0]).name} exited {proc.returncode}\n{detail}")
    return proc.stdout.strip()


def batch(argv: list, cases: list) -> list:
    return json.loads(run(*argv, stdin=json.dumps(cases, allow_nan=False)))


def check_checkout(agt: Path) -> None:
    top = Path(run("git", "rev-parse", "--show-toplevel", cwd=agt))
    if not top.samefile(agt) or run("git", "rev-parse", "HEAD", cwd=agt) != PIN:
        raise ValueError(f"Expected the AGT checkout root at {PIN}")
    if run("git", "status", "--porcelain=v1", "--untracked-files=normal", cwd=agt):
        raise ValueError("AGT must have a clean Git working tree")


def build_lean() -> None:
    if (LEAN / "lean-toolchain").read_text().strip() != TOOLCHAIN:
        raise ValueError("Wrong Lean toolchain pin")
    if not run("lake", "--version", cwd=LEAN).endswith("(Lean version 4.35.0)"):
        raise ValueError(f"Expected a locally installed {TOOLCHAIN}")
    run("lake", "build", cwd=LEAN)
    if not ORACLE.is_file():
        raise FileNotFoundError("Missing compiled policy-oracle")


def check_typescript(agt: Path) -> int:
    """Git ignores dist. Recompile away from the checkout and compare every emitted JS file."""
    ts = agt / "agent-governance-typescript"
    compiler = ts / "node_modules/@typescript/native/bin/tsc"
    if not compiler.is_file():
        raise FileNotFoundError("The pinned TypeScript checkout needs its cached compiler")
    LOCAL.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=LOCAL, prefix="verify-ts-") as out:
        run(
            "node",
            compiler,
            "--project",
            ts / "tsconfig.json",
            "--outDir",
            out,
            "--pretty",
            "false",
        )
        files = {p.relative_to(out) for p in Path(out).rglob("*.js")}
        dist = ts / "dist"
        if Path("policy.js") not in files or files != {
            p.relative_to(dist) for p in dist.rglob("*.js")
        }:
            raise ValueError("The built TypeScript file set differs from the pinned sources")
        for name in sorted(files):
            if (dist / name).read_bytes() != (Path(out) / name).read_bytes():
                raise ValueError(f"TypeScript build mismatch in {name}")
        return len(files)


def dotnet_runner(agt: Path, required: bool) -> list | None:
    """Build into a private artifacts directory, even for the referenced upstream project."""
    if not shutil.which("dotnet") or not run("dotnet", "--list-sdks"):
        if required:
            raise RuntimeError("A .NET SDK is required but unavailable")
        return None

    project = ROOT / "runners/dotnet/DotNetRunner.csproj"
    artifacts = LOCAL / "dotnet-artifacts"
    run(
        "dotnet",
        "build",
        project,
        "--configuration",
        "Release",
        "--artifacts-path",
        artifacts,
        f"-p:AgtRoot={agt}",
        f"-p:RestoreConfigFile={project.with_name('NuGet.Config')}",
    )
    binaries = list((artifacts / "bin/DotNetRunner").glob("*/DotNetRunner.dll"))
    if len(binaries) != 1:
        raise RuntimeError("Expected exactly one .NET runner assembly")
    return ["dotnet", binaries[0]]

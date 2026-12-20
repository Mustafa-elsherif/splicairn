import importlib.util
import os
import shutil
import subprocess
from pathlib import Path

import pytest

PACKAGING = Path(__file__).resolve().parents[1] / "packaging"
WHEEL = "splicairn-9.8.7-py3-none-any.whl"
RELEASE = "https://github.com/Mustafa-elsherif/splicairn/releases/download/v9.8.7/"


def load_bundle():
    spec = importlib.util.spec_from_file_location("bundle", PACKAGING / "bundle.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_installers_are_stamped_with_the_release_version(tmp_path):
    for name in ("install.ps1", "install.sh"):
        source = (PACKAGING / name).read_text("utf-8")
        assert source.count("@VERSION@") == 1
        for word in ("uv", "pipx", "pip", "--user", "--python", "doctor"):
            assert word in source
    load_bundle().installers(tmp_path, "9.8.7")
    for name in ("install.ps1", "install.sh"):
        data = (tmp_path / name).read_bytes()
        assert b"@VERSION@" not in data and b"\r\n" not in data
        assert b'"9.8.7"' in data


def stamped(tmp_path, name):
    out = tmp_path / "stamped"
    out.mkdir(exist_ok=True)
    load_bundle().installers(out, "9.8.7")
    return out / name


def posix_fakes(tmp_path, *names):
    fake = tmp_path / "fake"
    fake.mkdir(parents=True)
    for tool in ("dirname", "basename", "mkdir", "chmod"):
        os.symlink(shutil.which(tool), fake / tool)
    make = (
        'mkdir -p "$FAKE_BIN"\n'
        'printf \'#!/bin/sh\\necho "ran splicairn $*"\\n\' > "$FAKE_BIN/splicairn"\n'
        'chmod +x "$FAKE_BIN/splicairn"\n'
    )
    scripts = {
        "uv": (
            'case "$1 $2" in\n'
            '"tool dir") echo "$FAKE_BIN" ;;\n'
            '"tool install") echo "uv $*" >> "$FAKE_LOG"\n'
            '[ -z "${FAKE_FAIL:-}" ] || exit 7\n' + make + ";;\n"
            "*) exit 3 ;;\nesac\n"
        ),
        "python3.12": (
            'case "$*" in\n'
            '*sysconfig*) echo "$FAKE_BIN" ;;\n'
            '"-m pip"*) echo "python $*" >> "$FAKE_LOG"\n' + make + ";;\n"
            "esac\n"
        ),
    }
    for name in names:
        (fake / name).write_text("#!/bin/sh\n" + scripts[name], newline="\n")
        (fake / name).chmod(0o755)
    return fake


def run_sh(tmp_path, fake, script=PACKAGING / "install.sh", **env):
    pkg = tmp_path / "pkg"
    pkg.mkdir(exist_ok=True)
    (pkg / WHEEL).write_bytes(b"wheel")
    env = {
        "PATH": str(fake),
        "HOME": str(tmp_path),
        "FAKE_BIN": str(tmp_path / "bin"),
        "FAKE_LOG": str(tmp_path / "log"),
        **env,
    }
    return subprocess.run(
        [shutil.which("sh"), str(script)],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


posix = pytest.mark.skipif(
    os.name == "nt" or not shutil.which("sh"), reason="POSIX shell installer"
)


@posix
def test_install_sh_uses_uv_and_runs_doctor(tmp_path):
    result = run_sh(
        tmp_path, posix_fakes(tmp_path, "uv"), SPLICAIRN_WHEEL="pkg/" + WHEEL
    )
    assert result.returncode == 0, result.stderr
    wheel = str((tmp_path / "pkg" / WHEEL).resolve())
    log = (tmp_path / "log").read_text()
    assert log == f"uv tool install --force --python 3.12 {wheel}\n"
    assert "ran splicairn doctor" in result.stdout
    assert "uv tool update-shell" in result.stdout
    assert result.stdout.rstrip().endswith("Start with: splicairn setup")


@posix
def test_install_sh_downloads_the_release_wheel_by_default(tmp_path):
    fake = posix_fakes(tmp_path, "uv")
    result = run_sh(tmp_path, fake, stamped(tmp_path, "install.sh"))
    assert result.returncode == 0, result.stderr
    url = RELEASE + WHEEL
    assert (tmp_path / "log").read_text().split()[-1] == url
    assert f"Installing {url} with uv" in result.stdout


@posix
def test_install_sh_falls_back_to_pip_user(tmp_path):
    fake = posix_fakes(tmp_path, "python3.12")
    result = run_sh(tmp_path, fake, SPLICAIRN_WHEEL="pkg/" + WHEEL)
    assert result.returncode == 0, result.stderr
    log = (tmp_path / "log").read_text()
    assert log.startswith("python -m pip install --user --upgrade ")
    assert "ran splicairn doctor" in result.stdout


@posix
def test_install_sh_stops_with_a_clear_reason(tmp_path):
    fake = posix_fakes(tmp_path, "uv")
    result = run_sh(tmp_path, fake)
    assert result.returncode == 1
    assert "no release version" in result.stderr
    result = run_sh(tmp_path, fake, SPLICAIRN_WHEEL="pkg/" + WHEEL, FAKE_FAIL="1")
    assert result.returncode == 7 and "ran splicairn" not in result.stdout
    result = run_sh(tmp_path, posix_fakes(tmp_path / "none"), SPLICAIRN_WHEEL=WHEEL)
    assert result.returncode == 1
    assert "needs uv, pipx or Python 3.11" in result.stderr


POWERSHELL = shutil.which("powershell") if os.name == "nt" else None
FAKE_EXE = """
public static class Fake {
    public static int Main(string[] args) {
        System.Console.WriteLine("ran splicairn " + string.Join(" ", args));
        return 0;
    }
}
"""
FAKE_UV = r"""@echo off
if "%~1 %~2"=="tool dir" (
  echo %FAKE_BIN%
  exit /b 0
)
if "%~1 %~2"=="tool install" (
  >>"%FAKE_LOG%" echo uv %*
  if defined FAKE_FAIL exit 7
  if not exist "%FAKE_BIN%" mkdir "%FAKE_BIN%"
  copy /y "%FAKE_EXE%" "%FAKE_BIN%\splicairn.exe" >nul
  exit /b 0
)
exit /b 3
"""


@pytest.fixture(scope="module")
def fake_exe(tmp_path_factory):
    out = tmp_path_factory.mktemp("exe") / "fake.exe"
    (out.parent / "fake.cs").write_text(FAKE_EXE)
    command = (
        "Add-Type -TypeDefinition (Get-Content -Raw fake.cs) "
        "-OutputAssembly fake.exe -OutputType ConsoleApplication"
    )
    subprocess.run(
        [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", command],
        cwd=out.parent,
        check=True,
        capture_output=True,
    )
    return out


def run_ps1(tmp_path, fake_exe, script=PACKAGING / "install.ps1", uv=True, **env):
    pkg = tmp_path / "pkg"
    pkg.mkdir(exist_ok=True)
    (pkg / WHEEL).write_bytes(b"wheel")
    fake = tmp_path / "fake"
    fake.mkdir(exist_ok=True)
    (fake / "uv.cmd").unlink(missing_ok=True)
    if uv:
        (fake / "uv.cmd").write_text(FAKE_UV)
    system = Path(os.environ["SystemRoot"]) / "System32"
    drop = ("SPLICAIRN_WHEEL", "FAKE_FAIL")
    env = {
        **{key: value for key, value in os.environ.items() if key not in drop},
        "PATH": os.pathsep.join(
            [str(fake), str(system), str(system / "WindowsPowerShell" / "v1.0")]
        ),
        "FAKE_BIN": str(tmp_path / "bin"),
        "FAKE_LOG": str(tmp_path / "log"),
        "FAKE_EXE": str(fake_exe),
        **env,
    }
    command = f"Get-Content -Raw -LiteralPath '{script}' | Invoke-Expression"
    return subprocess.run(
        [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", command],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


windows = pytest.mark.skipif(not POWERSHELL, reason="Windows PowerShell installer")


@windows
def test_install_ps1_uses_uv_and_runs_doctor(tmp_path, fake_exe):
    result = run_ps1(tmp_path, fake_exe, SPLICAIRN_WHEEL="pkg\\" + WHEEL)
    assert result.returncode == 0, result.stdout + result.stderr
    wheel = str((tmp_path / "pkg" / WHEEL).resolve())
    log = (tmp_path / "log").read_text().strip()
    assert log == f"uv tool install --force --python 3.12 {wheel}"
    assert "ran splicairn doctor" in result.stdout
    assert "uv tool update-shell" in result.stdout
    assert result.stdout.rstrip().endswith("Start with: splicairn setup")


@windows
def test_install_ps1_downloads_the_release_wheel_by_default(tmp_path, fake_exe):
    result = run_ps1(tmp_path, fake_exe, stamped(tmp_path, "install.ps1"))
    assert result.returncode == 0, result.stdout + result.stderr
    url = RELEASE + WHEEL
    assert (tmp_path / "log").read_text().split()[-1] == url
    assert f"Installing {url} with uv" in result.stdout


@windows
def test_install_ps1_stops_with_a_clear_reason(tmp_path, fake_exe):
    result = run_ps1(tmp_path, fake_exe)
    assert result.returncode != 0
    assert "no release version" in result.stdout + result.stderr
    result = run_ps1(tmp_path, fake_exe, SPLICAIRN_WHEEL=WHEEL, FAKE_FAIL="1")
    assert result.returncode != 0 and "ran splicairn" not in result.stdout
    assert "failed with exit code 7" in result.stdout + result.stderr
    result = run_ps1(tmp_path, fake_exe, uv=False, SPLICAIRN_WHEEL=WHEEL)
    assert result.returncode != 0
    assert "needs uv, pipx or Python 3.11" in result.stdout + result.stderr

from __future__ import annotations

import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[4]
VENV_DIR = ROOT / ".venv"
ENV_FILE = ROOT / ".env"
ENV_EXAMPLE = ROOT / ".env.example"


def _venv_python() -> Path:
    if os.name == "nt":
        return VENV_DIR / "Scripts" / "python.exe"
    return VENV_DIR / "bin" / "python"


def _run(command: list[str], env: dict[str, str] | None = None) -> None:
    subprocess.run(command, cwd=ROOT, check=True, env=env)


def _ensure_env_file() -> None:
    if ENV_FILE.exists():
        return
    if ENV_EXAMPLE.exists():
        shutil.copyfile(ENV_EXAMPLE, ENV_FILE)
        print("Created .env from .env.example. Update OPENAI_API_KEY before rerunning.")
    raise SystemExit(".env missing. Populate .env and rerun.")


def _load_env_file(env: dict[str, str]) -> dict[str, str]:
    for line in ENV_FILE.read_text(encoding="utf-8", errors="ignore").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        env.setdefault(key.strip(), value.strip().strip('"').strip("'"))
    return env


def _validate_required_secrets(env: dict[str, str]) -> None:
    api_key = env.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("OPENAI_API_KEY is missing in .env. Add it, then rerun.")


def _ensure_venv() -> Path:
    python = _venv_python()
    if python.exists():
        return python

    print("Creating virtual environment...")
    _run([sys.executable, "-m", "venv", str(VENV_DIR)])
    return _venv_python()


def _install_dependencies(python: Path) -> None:
    print("Installing dependencies...")
    _run([str(python), "-m", "pip", "install", "--upgrade", "pip"])
    _run([str(python), "-m", "pip", "install", "-r", "requirements.txt"])
    _run([str(python), "-m", "pip", "install", "-e", "."])


def _run_ingestion(python: Path, env: dict[str, str]) -> None:
    print("Running ingestion...")
    _run([str(python), "-m", "chat_experience.ingest"], env=env)


def _start_servers(env: dict[str, str]) -> None:
    python = str(_venv_python())
    procs: list[subprocess.Popen] = []
    try:
        print("Starting Streamlit on http://localhost:8501")
        streamlit_cmd = [python, "-m", "streamlit", "run", "streamlit_app.py", "--server.headless=true"]
        procs.append(subprocess.Popen(streamlit_cmd, cwd=ROOT, env=env))

        print("Starting FastAPI on http://localhost:8000")
        api_cmd = [python, "-m", "uvicorn", "chat_experience.api:app", "--host", "0.0.0.0", "--port", "8000"]
        procs.append(subprocess.Popen(api_cmd, cwd=ROOT, env=env))

        print("Both services started. Press Ctrl+C to stop.")
        while True:
            time.sleep(1)
            for proc in procs:
                if proc.poll() is not None:
                    raise SystemExit(f"A service exited unexpectedly with code {proc.returncode}.")
    except KeyboardInterrupt:
        print("\nStopping services...")
    finally:
        for proc in procs:
            if proc.poll() is None:
                if os.name == "nt":
                    proc.send_signal(signal.CTRL_BREAK_EVENT)
                    time.sleep(0.5)
                proc.terminate()
        for proc in procs:
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


def main() -> None:
    _ensure_env_file()
    env = os.environ.copy()
    env = _load_env_file(env)
    _validate_required_secrets(env)
    env["PYTHONPATH"] = str(ROOT / "src")
    env.setdefault("DATA_SOURCE", "local")

    python = _ensure_venv()
    _install_dependencies(python)
    _run_ingestion(python, env)
    _start_servers(env)


if __name__ == "__main__":
    main()

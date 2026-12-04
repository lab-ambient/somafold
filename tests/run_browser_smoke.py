"""Launch disposable test services; never points the test at the user's live database."""

import argparse
import os
import secrets
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--product-path", type=Path)
    args = parser.parse_args()
    if args.product_path:
        args.product_path = args.product_path.resolve()
    os.chdir(Path(__file__).resolve().parents[1])
    processes = []
    with tempfile.TemporaryDirectory(prefix="somafold-browser-") as folder:
        environment = {
            **os.environ,
            "SOMAFOLD_TOKEN": secrets.token_urlsafe(32),
            "SOMAFOLD_DB": str(Path(folder) / "health.db"),
        }
        environment["SOMAFOLD_TEST_TOKEN"] = environment["SOMAFOLD_TOKEN"]
        try:
            processes.append(
                subprocess.Popen(
                    [sys.executable, "-m", "somafold.cli", "serve", "--port", "18765", "--with-worker"],
                    env=environment,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            )
            port = 18765
            if args.product_path:
                environment.update(
                    SOMAFOLD_CORE_URL="http://127.0.0.1:18765",
                    SOMAFOLD_TEST_PRODUCT="1",
                    PYTHONPATH=str(args.product_path.resolve() / "src"),
                    SOMAFOLD_TEST_SCREENSHOT_DIR=str(args.product_path.resolve() / "docs/screenshots"),
                )
                processes.append(
                    subprocess.Popen(
                        [
                            sys.executable,
                            "-m",
                            "uvicorn",
                            "somafold_personal.app:create_app",
                            "--factory",
                            "--host",
                            "127.0.0.1",
                            "--port",
                            "18766",
                            "--no-access-log",
                        ],
                        env=environment,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                )
                port = 18766
            environment["SOMAFOLD_TEST_URL"] = f"http://127.0.0.1:{port}"
            for _ in range(100):
                if any(p.poll() is not None for p in processes):
                    raise RuntimeError("Test service exited unexpectedly")
                try:
                    with urlopen(environment["SOMAFOLD_TEST_URL"] + "/readyz", timeout=1) as response:
                        if response.status == 200:
                            break
                except (URLError, TimeoutError):
                    time.sleep(0.1)
            else:
                raise RuntimeError("Test service did not become ready")
            subprocess.run(["node", "tests/browser_smoke.mjs"], env=environment, check=True, timeout=120)
        finally:
            for process in reversed(processes):
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


if __name__ == "__main__":
    main()

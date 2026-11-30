"""Lance les simulateurs M1 et M2 pour le développement local."""

import subprocess
import sys
import time
from pathlib import Path


SIMULATOR_DIR = Path(__file__).resolve().parent

SIMULATORS = [
    ("M1", SIMULATOR_DIR / "m1_sim.py"),
    ("M2", SIMULATOR_DIR / "m2_sim.py"),
]


def main():
    processes = []

    try:
        for name, script in SIMULATORS:
            print(f"Démarrage du simulateur {name}...", flush=True)
            process = subprocess.Popen(
                [sys.executable, "-u", str(script)]
            )
            processes.append((name, process))

        print(
            "Les simulateurs M1 (port 9001) et M2 (port 9002) "
            "sont lancés. Ctrl+C pour arrêter.",
            flush=True,
        )

        while True:
            for name, process in processes:
                exit_code = process.poll()
                if exit_code is not None:
                    raise RuntimeError(
                        f"Le simulateur {name} s'est arrêté "
                        f"(code {exit_code})."
                    )

            time.sleep(0.5)

    except KeyboardInterrupt:
        print("\nArrêt demandé...", flush=True)

    finally:
        for name, process in processes:
            if process.poll() is None:
                process.terminate()

        for name, process in processes:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            print(f"Simulateur {name} arrêté.", flush=True)


if __name__ == "__main__":
    main()

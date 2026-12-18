"""Run independent application regression scripts using disposable startup databases."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def main():
    root = Path(__file__).resolve().parent
    scripts = sorted(p for p in root.glob('test_*.py') if p.name != 'test_ui.py')
    with tempfile.TemporaryDirectory() as temp:
        for script in scripts:
            print('\n' + script.name, flush=True)
            environment = {**os.environ, 'CCIS_DB': str(Path(temp) / (script.stem + '.db'))}
            subprocess.run([sys.executable, str(script)], cwd=root, env=environment, check=True)
    print(f'\nPASS: {len(scripts)} Python regression scripts')


if __name__ == '__main__':
    main()

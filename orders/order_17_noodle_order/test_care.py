"""Run the care flow against a private, disposable SQLite database."""
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

if __name__ == '__main__':
    with tempfile.TemporaryDirectory(dir='.') as tmp:
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', int(os.getenv('CARE_TEST_PORT', '0'))))
            port = sock.getsockname()[1]
        base = f'http://127.0.0.1:{port}'
        env = dict(os.environ, NOODLE_DB=str(Path(tmp)/'care.db'), CARE_URL=base, NOODLE_STAFF_PIN='')
        env.setdefault('NODE_PATH', str(Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules'))
        server = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'app:app', '--port', str(port),
                                   '--log-level', 'warning'], env=env)
        try:
            for _ in range(50):
                if server.poll() is not None:
                    raise RuntimeError('Test server exited')
                try:
                    with urlopen(base+'/api/queue', timeout=1):
                        break
                except OSError:
                    time.sleep(.15)
            else:
                raise RuntimeError('Test server unavailable')
            subprocess.run(['node', 'test_care.cjs'], env=env, check=True)
        finally:
            server.terminate()
            server.wait()

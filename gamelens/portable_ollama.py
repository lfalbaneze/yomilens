"""Servidor pertencente somente a esta instância do aplicativo portátil."""
import atexit
import os
from pathlib import Path
import socket
import subprocess
import sys
from .paths import data_path


URL = 'http://127.0.0.1:11435'
_process = None
_log = None


def start():
    global _process, _log
    if _process is not None and _process.poll() is None:
        return _process
    root = Path(sys.executable).resolve().parent / '.local-ollama'
    executable = root / 'bin' / 'ollama.exe'
    manifest = root / 'models' / 'manifests' / 'registry.ollama.ai' / 'library' / 'qwen3' / '1.7b'
    if not executable.is_file() or not manifest.is_file():
        raise FileNotFoundError('Ollama/modelo ausente. Extraia novamente o ZIP completo do YomiLens.')
    with socket.socket() as port:
        try:
            port.bind(('127.0.0.1', 11435))
        except OSError:
            raise RuntimeError('Porta local 11435 ocupada. Feche a outra instância do YomiLens e tente novamente.') from None
    home = data_path('ollama-home')
    home.mkdir(exist_ok=True)
    env = os.environ.copy()
    env.pop('OPENAI_API_KEY', None)
    env.update(OLLAMA_HOST=URL, OLLAMA_MODELS=str(root / 'models'), OLLAMA_NO_CLOUD='1',
               USERPROFILE=str(home), HOME=str(home), OLLAMA_KEEP_ALIVE='2m')
    _log = data_path('ollama.log').open('ab')
    try:
        _process = subprocess.Popen([str(executable), 'serve'], env=env, cwd=home,
                                    creationflags=subprocess.CREATE_NO_WINDOW,
                                    stdout=_log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    except OSError:
        _log.close()
        _log = None
        raise
    return _process


def stop():
    global _process, _log
    if _process is not None and _process.poll() is None:
        # Encerra também os runners filhos, somente da instância que criamos.
        subprocess.run([str(Path(os.environ['SystemRoot']) / 'System32' / 'taskkill.exe'),
                        '/PID', str(_process.pid), '/T', '/F'], creationflags=subprocess.CREATE_NO_WINDOW,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        _process.wait(timeout=15)
    _process = None
    if _log is not None:
        _log.close()
        _log = None


atexit.register(stop)

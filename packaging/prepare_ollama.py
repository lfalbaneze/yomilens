"""Obtém runtime oficial e pesos locais, sem instalar Ollama ou usar caches pessoais."""
import hashlib
import json
from pathlib import Path
import re
import shutil
from urllib.request import urlopen
import zipfile
import truststore

truststore.inject_into_ssl()


ROOT = Path(__file__).resolve().parent.parent
VERSION = 'v0.40.8'
RUNTIME_SHA256 = '04d1d43ac62c2deb0393307bb49fed7caf6b192de41bdd497aaa9488089d5552'
MODEL_MANIFEST_SHA256 = '500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41'
REGISTRY = 'https://registry.ollama.ai/v2/library/qwen3'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def download(url, path, expected):
    if path.is_file() and digest(path) == expected:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.part')
    print(f'Baixando {path.name}...', flush=True)
    with urlopen(url, timeout=120) as source, temporary.open('wb') as output:
        shutil.copyfileobj(source, output, length=1024 * 1024)
    if digest(temporary) != expected:
        raise RuntimeError(f'SHA256 incorreto: {path.name}')
    temporary.replace(path)


def main():
    destination = ROOT / 'dist' / 'YomiLens' / '.local-ollama'
    archive = ROOT / 'build' / 'ollama-windows-amd64.zip'
    download(f'https://github.com/ollama/ollama/releases/download/{VERSION}/ollama-windows-amd64.zip',
             archive, RUNTIME_SHA256)
    binary_dir = destination / 'bin'
    with zipfile.ZipFile(archive) as package:
        for item in package.infolist():
            if not (binary_dir / item.filename).resolve().is_relative_to(binary_dir.resolve()):
                raise ValueError('Caminho inválido no ZIP do Ollama.')
        package.extractall(binary_dir)
    with urlopen(REGISTRY + '/manifests/8b', timeout=120) as response:
        manifest_bytes = response.read(1024 * 1024)
    if hashlib.sha256(manifest_bytes).hexdigest() != MODEL_MANIFEST_SHA256:
        raise RuntimeError('O manifesto Qwen3 mudou no registro. Revise e atualize o digest antes de gerar outro pacote.')
    manifest = json.loads(manifest_bytes)
    notices = destination / 'licenses'
    notices.mkdir(parents=True, exist_ok=True)
    for layer in [manifest['config'], *manifest['layers']]:
        value = layer['digest']
        if not re.fullmatch(r'sha256:[0-9a-f]{64}', value):
            raise ValueError('Digest de modelo inválido.')
        blob = destination / 'models' / 'blobs' / value.replace(':', '-')
        download(REGISTRY + '/blobs/' + value, blob, value[7:])
        if 'license' in layer['mediaType']:
            shutil.copyfile(blob, notices / (value[7:] + '.txt'))
    target = destination / 'models' / 'manifests' / 'registry.ollama.ai' / 'library' / 'qwen3' / '8b'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(manifest_bytes)
    (destination / 'build-info.json').write_text(json.dumps({
        'ollama_version': VERSION, 'runtime_sha256': RUNTIME_SHA256,
        'model': 'qwen3:8b', 'manifest_sha256': hashlib.sha256(manifest_bytes).hexdigest(),
    }, indent=2), encoding='utf-8')
    with urlopen(f'https://raw.githubusercontent.com/ollama/ollama/{VERSION}/LICENSE', timeout=120) as response:
        (notices / 'OLLAMA-LICENSE.txt').write_bytes(response.read())


if __name__ == '__main__':
    main()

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
MODEL_MANIFEST_SHA256 = '8f68893c685c3ddff2aa3fffce2aa60a30bb2da65ca488b61fff134a4d1730e7'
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
    expected_destination = ROOT.resolve() / 'dist' / 'YomiLens' / '.local-ollama'
    if destination.resolve() != expected_destination:
        raise ValueError('Pasta do Ollama fora do destino de distribuição.')
    archive = ROOT / 'build' / 'ollama-windows-amd64.zip'
    download(f'https://github.com/ollama/ollama/releases/download/{VERSION}/ollama-windows-amd64.zip',
             archive, RUNTIME_SHA256)
    binary_dir = destination / 'bin'
    with zipfile.ZipFile(archive) as package:
        cpu_members = []
        for item in package.infolist():
            if not (binary_dir / item.filename).resolve().is_relative_to(binary_dir.resolve()):
                raise ValueError('Caminho inválido no ZIP do Ollama.')
            parts = Path(item.filename).parts
            # O runtime fixado mantém CPU/CRT/licenças neste nível; GPU usa subpastas próprias.
            if not item.is_dir() and (len(parts) == 1 or (parts[:2] == ('lib', 'ollama') and len(parts) == 3)):
                cpu_members.append(item)
    with urlopen(REGISTRY + '/manifests/1.7b', timeout=120) as response:
        manifest_bytes = response.read(1024 * 1024)
    if hashlib.sha256(manifest_bytes).hexdigest() != MODEL_MANIFEST_SHA256:
        raise RuntimeError('O manifesto Qwen3 mudou no registro. Revise e atualize o digest antes de gerar outro pacote.')
    manifest = json.loads(manifest_bytes)
    blobs = []
    for layer in [manifest['config'], *manifest['layers']]:
        value = layer['digest']
        if not re.fullmatch(r'sha256:[0-9a-f]{64}', value):
            raise ValueError('Digest de modelo inválido.')
        blob = ROOT / 'build' / 'ollama-model-cache' / value.replace(':', '-')
        download(REGISTRY + '/blobs/' + value, blob, value[7:])
        blobs.append((layer, blob))
    with urlopen(f'https://raw.githubusercontent.com/ollama/ollama/{VERSION}/LICENSE', timeout=120) as response:
        runtime_license = response.read(1024 * 1024)
    # Revalida antes de apagar: somente o payload gerado, nunca a pasta data/ do usuário.
    if destination.resolve() != expected_destination:
        raise ValueError('Pasta do Ollama fora do destino de distribuição.')
    if destination.exists():
        shutil.rmtree(destination)
    with zipfile.ZipFile(archive) as package:
        package.extractall(binary_dir, members=cpu_members)
    notices = destination / 'licenses'
    notices.mkdir(parents=True, exist_ok=True)
    model_blobs = destination / 'models' / 'blobs'
    model_blobs.mkdir(parents=True, exist_ok=True)
    for layer, blob in blobs:
        shutil.copyfile(blob, model_blobs / blob.name)
        if 'license' in layer['mediaType']:
            shutil.copyfile(blob, notices / (layer['digest'][7:] + '.txt'))
    target = destination / 'models' / 'manifests' / 'registry.ollama.ai' / 'library' / 'qwen3' / '1.7b'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(manifest_bytes)
    (destination / 'build-info.json').write_text(json.dumps({
        'ollama_version': VERSION, 'runtime_sha256': RUNTIME_SHA256,
        'model': 'qwen3:1.7b', 'manifest_sha256': hashlib.sha256(manifest_bytes).hexdigest(),
        'runtime': 'cpu',
    }, indent=2), encoding='utf-8')
    (notices / 'OLLAMA-LICENSE.txt').write_bytes(runtime_license)


if __name__ == '__main__':
    main()

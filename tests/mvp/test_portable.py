"""Verifica caminhos, processos e distribuição sem rede ou inferência real."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock
import zipfile

import pytest


ROOT = Path(__file__).resolve().parents[2]


def load_file(relative):
    spec = importlib.util.spec_from_file_location('portable_test_module', ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize('frozen', [False, True])
def test_resources_and_writable_data_do_not_depend_on_working_directory(tmp_path, monkeypatch, frozen):
    resources = tmp_path / 'package' / '_internal'
    executable = tmp_path / 'package' / 'YomiLens.exe'
    monkeypatch.setattr(sys, 'frozen', frozen, raising=False)
    monkeypatch.setattr(sys, 'executable', str(executable))
    if frozen:
        monkeypatch.setattr(sys, '_MEIPASS', str(resources), raising=False)
    else:
        monkeypatch.delattr(sys, '_MEIPASS', raising=False)
    monkeypatch.chdir(tmp_path)
    paths = load_file('gamelens/paths.py')
    expected_resources = resources if frozen else ROOT
    expected_data = executable.parent / 'data' if frozen else ROOT
    assert paths.RESOURCE_ROOT == expected_resources
    assert paths.MODEL_ROOT == expected_resources / ('models' if frozen else '.models')
    assert paths.data_path('settings.json') == expected_data / 'settings.json'
    assert expected_data.is_dir()


def test_frozen_paddle_models_must_be_complete_and_local(tmp_path, monkeypatch):
    from gamelens import paths
    monkeypatch.setattr(paths, 'FROZEN', True)
    monkeypatch.setattr(paths, 'MODEL_ROOT', tmp_path)
    model = tmp_path / 'official_models' / 'japan_PP-OCRv3_mobile_rec'
    model.mkdir(parents=True)
    (model / 'inference.yml').write_text('model: test', encoding='utf-8')
    with pytest.raises(FileNotFoundError, match='Modelo OCR ausente'):
        paths.paddle_model_options(model.name)
    (model / 'inference.pdiparams').write_bytes(b'local-weights')
    assert paths.paddle_model_options(model.name) == {'model_dir': str(model)}


def test_source_paddle_keeps_existing_model_resolution(monkeypatch):
    from gamelens import paths
    monkeypatch.setattr(paths, 'FROZEN', False)
    assert paths.paddle_model_options('japan_PP-OCRv3_mobile_rec') == {}


def test_frozen_meiki_never_downloads_even_when_requested(tmp_path, monkeypatch):
    from gamelens import ocr
    download = Mock(side_effect=AssertionError('Downloads are forbidden in the portable application'))
    monkeypatch.setitem(sys.modules, 'huggingface_hub', SimpleNamespace(hf_hub_download=download))
    monkeypatch.setitem(sys.modules, 'meikiocr.ocr', SimpleNamespace(
        DET_MODEL_REPO='test/detector', DET_MODEL_NAME='det.onnx',
        REC_MODEL_REPO='test/recognizer', REC_MODEL_NAME='rec.onnx', VREC_MODEL_NAME='vertical.onnx'))
    monkeypatch.setattr(ocr, 'FROZEN', True)
    monkeypatch.setattr(ocr, 'MODEL_ROOT', tmp_path)
    with pytest.raises(FileNotFoundError, match='MeikiOCR ausentes'):
        ocr.game_model_paths(download=True)
    expected = [tmp_path / 'meiki' / name for name in ('det.onnx', 'rec.onnx', 'vertical.onnx')]
    expected[0].parent.mkdir()
    for path in expected:
        path.write_bytes(b'local-weights')
    assert ocr.game_model_paths(download=True) == list(map(str, expected))
    download.assert_not_called()


@pytest.fixture
def ollama(tmp_path, monkeypatch):
    from gamelens import portable_ollama
    monkeypatch.setattr(portable_ollama, '_process', None)
    monkeypatch.setattr(portable_ollama, '_log', None)
    executable = tmp_path / 'YomiLens.exe'
    monkeypatch.setattr(sys, 'executable', str(executable))
    local = tmp_path / '.local-ollama'
    binary = local / 'bin' / 'ollama.exe'
    binary.parent.mkdir(parents=True)
    binary.write_bytes(b'fake-executable')
    manifest = local / 'models' / 'manifests' / 'registry.ollama.ai' / 'library' / 'qwen3' / '1.7b'
    manifest.parent.mkdir(parents=True)
    manifest.write_text('{}', encoding='utf-8')
    data = tmp_path / 'data'
    data.mkdir()
    monkeypatch.setattr(portable_ollama, 'data_path', lambda name: data / name)
    child = Mock(pid=54321)
    child.poll.return_value = None
    popen = Mock(return_value=child)
    kill = Mock()
    port = MagicMock()
    monkeypatch.setattr(portable_ollama.socket, 'socket', Mock(return_value=port))
    monkeypatch.setattr(portable_ollama.subprocess, 'Popen', popen)
    monkeypatch.setattr(portable_ollama.subprocess, 'run', kill)
    monkeypatch.setenv('SystemRoot', str(tmp_path / 'Windows'))
    state = SimpleNamespace(module=portable_ollama, local=local, data=data, binary=binary,
                            manifest=manifest, child=child, popen=popen, kill=kill, port=port)
    yield state
    portable_ollama.stop()


def test_ollama_uses_bundled_binary_and_isolates_models_home_and_secrets(ollama, monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY', 'fake-private-key-for-test')
    monkeypatch.setenv('OLLAMA_HOST', 'http://untrusted.invalid')
    assert ollama.module.start() is ollama.child
    args, kwargs = ollama.popen.call_args
    assert args[0] == [str(ollama.binary), 'serve']
    env = kwargs['env']
    assert 'OPENAI_API_KEY' not in env
    assert env['OLLAMA_HOST'] == ollama.module.URL == 'http://127.0.0.1:11435'
    assert env['OLLAMA_MODELS'] == str(ollama.local / 'models')
    assert env['HOME'] == env['USERPROFILE'] == str(ollama.data / 'ollama-home')
    assert env['OLLAMA_NO_CLOUD'] == '1'
    assert kwargs['cwd'] == ollama.data / 'ollama-home'
    assert kwargs['stdout'] is kwargs['stderr'] or kwargs['stderr'] == ollama.module.subprocess.STDOUT
    assert kwargs['creationflags'] == ollama.module.subprocess.CREATE_NO_WINDOW
    ollama.port.__enter__.return_value.bind.assert_called_once_with(('127.0.0.1', 11435))
    assert ollama.module.start() is ollama.child
    ollama.popen.assert_called_once()


@pytest.mark.parametrize('missing', ['binary', 'manifest'])
def test_ollama_missing_bundle_fails_without_starting_or_downloading(ollama, missing):
    getattr(ollama, missing).unlink()
    with pytest.raises(FileNotFoundError, match='Ollama/modelo ausente'):
        ollama.module.start()
    ollama.popen.assert_not_called()


def test_ollama_port_in_use_does_not_attach_to_another_service(ollama):
    ollama.port.__enter__.return_value.bind.side_effect = OSError('occupied')
    with pytest.raises(RuntimeError, match='11435 ocupada'):
        ollama.module.start()
    ollama.popen.assert_not_called()


def test_ollama_shutdown_only_kills_owned_process_tree_and_closes_log(ollama):
    ollama.module.stop()
    ollama.kill.assert_not_called()
    ollama.module.start()
    log = ollama.module._log
    ollama.module.stop()
    command = ollama.kill.call_args.args[0]
    assert Path(command[0]).name == 'taskkill.exe'
    assert command[1:] == ['/PID', str(ollama.child.pid), '/T', '/F']
    ollama.child.wait.assert_called_once_with(timeout=15)
    assert log.closed
    assert ollama.module._process is None and ollama.module._log is None
    ollama.module.stop()
    ollama.kill.assert_called_once()


def test_ollama_exited_child_is_not_killed(ollama):
    ollama.module.start()
    log = ollama.module._log
    ollama.child.poll.return_value = 0
    ollama.module.stop()
    ollama.kill.assert_not_called()
    assert log.closed


def test_ollama_start_failure_closes_log(ollama):
    ollama.popen.side_effect = OSError('cannot execute')
    with pytest.raises(OSError, match='cannot execute'):
        ollama.module.start()
    assert ollama.module._log is None
    assert ollama.module._process is None


def test_archive_contains_models_but_excludes_personal_data(tmp_path):
    archive_builder = load_file('packaging/zip_portable.py')
    folder = tmp_path / 'YomiLens'
    bundled = ('YomiLens.exe', '_internal/models/ocr/weights.bin',
               '.local-ollama/bin/ollama.exe', '.local-ollama/models/blobs/sha256-test')
    private = ('data/mvp-settings.json', 'data/ollama.log', 'data/ollama-home/id_ed25519',
               '.env', '.env.local', 'mvp-settings.json', 'mvp-settings.tmp',
               '.local-ollama/runtime.log', '_internal/.env', '.ENV.RUNTIME', '.local-ollama/UPPER.LOG')
    for relative in (*bundled, *private):
        path = folder / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'test-content')
    output = tmp_path / 'portable.zip'
    archive_builder.package(folder, output)
    with zipfile.ZipFile(output) as archive:
        assert set(archive.namelist()) == {f'YomiLens/{relative}' for relative in bundled}
        assert archive.getinfo('YomiLens/.local-ollama/models/blobs/sha256-test').compress_type == zipfile.ZIP_STORED


def test_archive_supports_zip64_for_multi_gigabyte_models(tmp_path, monkeypatch):
    archive_builder = load_file('packaging/zip_portable.py')
    folder = tmp_path / 'YomiLens'
    folder.mkdir()
    (folder / 'weights.bin').write_bytes(b'weights' * 20)
    # A small threshold exercises the actual ZIP64 writer without a multi-GB fixture.
    monkeypatch.setattr(zipfile, 'ZIP64_LIMIT', 32)
    output = tmp_path / 'portable.zip'
    archive_builder.package(folder, output)
    with zipfile.ZipFile(output) as archive:
        member = archive.getinfo('YomiLens/weights.bin')
        assert member.extract_version >= 45
        assert archive.read(member) == b'weights' * 20


def test_download_verifies_hash_and_reuses_only_matching_cache(tmp_path, monkeypatch):
    downloader = load_file('packaging/prepare_ollama.py')
    payload = b'official-download-fixture'
    expected = hashlib.sha256(payload).hexdigest()
    request = Mock(side_effect=lambda *args, **kwargs: io.BytesIO(payload))
    monkeypatch.setattr(downloader, 'urlopen', request)
    target = tmp_path / 'downloads' / 'ollama.zip'
    downloader.download('https://example.invalid/ollama.zip', target, expected)
    assert target.read_bytes() == payload
    downloader.download('https://example.invalid/ollama.zip', target, expected)
    request.assert_called_once()
    target.write_bytes(b'corrupt-cache')
    downloader.download('https://example.invalid/ollama.zip', target, expected)
    assert target.read_bytes() == payload
    assert request.call_count == 2


def test_bad_download_never_replaces_existing_package(tmp_path, monkeypatch):
    downloader = load_file('packaging/prepare_ollama.py')
    target = tmp_path / 'ollama.zip'
    target.write_bytes(b'previous-package')
    monkeypatch.setattr(downloader, 'urlopen', Mock(return_value=io.BytesIO(b'tampered-download')))
    with pytest.raises(RuntimeError, match='SHA256 incorreto'):
        downloader.download('https://example.invalid/ollama.zip', target, '0' * 64)
    assert target.read_bytes() == b'previous-package'


@pytest.fixture
def compact_preparer(tmp_path_factory, monkeypatch):
    # Digests têm 71 caracteres; uma raiz curta também testa Windows sem long paths.
    tmp_path = tmp_path_factory.mktemp('compact')
    preparer = load_file('packaging/prepare_ollama.py')
    monkeypatch.setattr(preparer, 'ROOT', tmp_path)
    archive = tmp_path / 'build' / 'ollama-windows-amd64.zip'
    archive.parent.mkdir()
    cpu_files = ('ollama.exe', 'lib/ollama/llama-server.exe', 'lib/ollama/ggml-base.dll',
                 'lib/ollama/ggml-cpu-x64.dll', 'lib/ollama/libc++.dll', 'lib/ollama/LLAMA_CPP_LICENSE')
    with zipfile.ZipFile(archive, 'w') as package:
        for name in ('cuda_v12', 'cuda_v13', 'vulkan'):
            package.writestr(f'lib/ollama/{name}/', b'')
        for name in (*cpu_files, 'lib/ollama/cuda_v12/ggml-cuda.dll',
                     'lib/ollama/cuda_v13/cublas.dll', 'lib/ollama/vulkan/ggml-vulkan.dll'):
            package.writestr(name, b'runtime-fixture')
    monkeypatch.setattr(preparer, 'RUNTIME_SHA256', preparer.digest(archive))
    payloads = {}
    layers = []
    for media_type, payload in (('config', b'config-fixture'), ('model', b'compact-weights'),
                                ('license', b'model-license-fixture')):
        value = 'sha256:' + hashlib.sha256(payload).hexdigest()
        layers.append({'mediaType': media_type, 'digest': value, 'size': len(payload)})
        payloads[preparer.REGISTRY + '/blobs/' + value] = payload
    manifest_bytes = json.dumps({'config': layers[0], 'layers': layers[1:]}).encode()
    monkeypatch.setattr(preparer, 'MODEL_MANIFEST_SHA256', hashlib.sha256(manifest_bytes).hexdigest())
    payloads[preparer.REGISTRY + '/manifests/1.7b'] = manifest_bytes
    license_url = f'https://raw.githubusercontent.com/ollama/ollama/{preparer.VERSION}/LICENSE'
    payloads[license_url] = b'ollama-license-fixture'
    request = Mock(side_effect=lambda url, **kwargs: io.BytesIO(payloads[url]))
    monkeypatch.setattr(preparer, 'urlopen', request)
    destination = tmp_path / 'dist' / 'YomiLens' / '.local-ollama'
    old_blob = destination / 'models' / 'blobs' / 'old-8b-model'
    old_gpu = destination / 'bin' / 'lib' / 'ollama' / 'cuda_v12' / 'stale.dll'
    for path in (old_blob, old_gpu):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'old-payload')
    user_data = destination.parent / 'data' / 'mvp-settings.json'
    user_data.parent.mkdir()
    user_data.write_bytes(b'personal-settings')
    return SimpleNamespace(module=preparer, root=tmp_path, archive=archive, cpu_files=cpu_files,
                           destination=destination, user_data=user_data, old_blob=old_blob,
                           old_gpu=old_gpu, payloads=payloads, request=request,
                           manifest=manifest_bytes, license_url=license_url, layers=layers)


def test_prepare_compact_ollama_extracts_cpu_only_and_removes_old_model(compact_preparer):
    state = compact_preparer
    state.module.main()
    binary_dir = state.destination / 'bin'
    assert {p.relative_to(binary_dir).as_posix() for p in binary_dir.rglob('*') if p.is_file()} == set(state.cpu_files)
    assert not any(p.is_dir() for p in (binary_dir / 'lib/ollama').iterdir())
    assert not state.old_blob.exists() and not state.old_gpu.exists()
    assert state.user_data.read_bytes() == b'personal-settings'
    manifest = state.destination / 'models/manifests/registry.ollama.ai/library/qwen3/1.7b'
    assert manifest.read_bytes() == state.manifest
    expected_blobs = {layer['digest'].replace(':', '-') for layer in state.layers}
    assert {p.name for p in (state.destination / 'models/blobs').iterdir()} == expected_blobs
    info = json.loads((state.destination / 'build-info.json').read_text())
    assert info['model'] == 'qwen3:1.7b' and info['runtime'] == 'cpu'
    assert (state.destination / 'licenses/OLLAMA-LICENSE.txt').read_bytes() == b'ollama-license-fixture'
    state.request.reset_mock()
    state.module.main()
    assert state.request.call_count == 2  # Manifest and license; verified model blobs are cached.


def test_compact_prepare_rejects_corrupt_model_before_removing_old_bundle(compact_preparer):
    state = compact_preparer
    layer = state.layers[1]
    state.payloads[state.module.REGISTRY + '/blobs/' + layer['digest']] = b'tampered-model'
    with pytest.raises(RuntimeError, match='SHA256 incorreto'):
        state.module.main()
    assert state.old_blob.read_bytes() == state.old_gpu.read_bytes() == b'old-payload'
    assert state.user_data.read_bytes() == b'personal-settings'


def test_compact_prepare_validates_zip_paths_even_for_excluded_gpu_files(compact_preparer, monkeypatch):
    state = compact_preparer
    with zipfile.ZipFile(state.archive, 'a') as package:
        package.writestr('lib/ollama/cuda_v12/../../../../outside.dll', b'invalid')
    monkeypatch.setattr(state.module, 'RUNTIME_SHA256', state.module.digest(state.archive))
    with pytest.raises(ValueError, match='Caminho inválido'):
        state.module.main()
    state.request.assert_not_called()
    assert state.old_blob.is_file() and state.old_gpu.is_file()


def test_compact_prepare_rechecks_cleanup_target_after_downloads(compact_preparer, monkeypatch):
    state = compact_preparer
    original_resolve = Path.resolve
    redirected = False

    def resolve(path, *args, **kwargs):
        if redirected and path == state.destination:
            return state.root / 'outside'
        return original_resolve(path, *args, **kwargs)

    def fetch(url, **kwargs):
        nonlocal redirected
        if url == state.license_url:
            redirected = True
        return io.BytesIO(state.payloads[url])

    monkeypatch.setattr(Path, 'resolve', resolve)
    state.request.side_effect = fetch
    with pytest.raises(ValueError, match='fora do destino'):
        state.module.main()
    assert state.old_blob.is_file() and state.old_gpu.is_file()
    assert state.user_data.read_bytes() == b'personal-settings'

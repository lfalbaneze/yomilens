"""ZIP64 é necessário: os pesos Qwen3 ultrapassam 2 GB por arquivo."""
from pathlib import Path
import zipfile


def package(folder, output):
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=1,
                         allowZip64=True) as archive:
        for path in sorted(folder.rglob('*')):
            personal = (path.relative_to(folder).parts[0] == 'data' or path.name.startswith('.env')
                        or path.name.startswith('mvp-settings.') or path.suffix == '.log')
            if path.is_file() and not personal:
                archive.write(path, path.relative_to(folder.parent))


if __name__ == '__main__':
    root = Path(__file__).resolve().parent.parent
    package(root / 'dist' / 'YomiLens', root / 'dist' / 'YomiLens-windows-x64.zip')

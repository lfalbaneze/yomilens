"""ZIP64 é necessário: os pesos Qwen3 ultrapassam 2 GB por arquivo."""
from pathlib import Path
import zipfile


def package(folder, output):
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=1,
                         allowZip64=True) as archive:
        for path in sorted(folder.rglob('*')):
            name = path.name.casefold()
            personal = (path.relative_to(folder).parts[0].casefold() == 'data' or name.startswith('.env')
                        or name.startswith('mvp-settings.') or name.endswith('.log'))
            if path.is_file() and not personal:
                compression = zipfile.ZIP_STORED if path.parent.name == 'blobs' else zipfile.ZIP_DEFLATED
                archive.write(path, path.relative_to(folder.parent), compress_type=compression)


if __name__ == '__main__':
    root = Path(__file__).resolve().parent.parent
    package(root / 'dist' / 'YomiLens', root / 'dist' / 'YomiLens-windows-x64.zip')

"""Instalação explícita dos dois pacotes Argos e divisores de frases locais."""
import shutil
from urllib.request import urlopen
from .argos_translation import MODEL_DIR, PACKAGES, SBD_DIR, configure_argos


def download(url, destination):
    if destination.is_file():
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + '.part')
    print(f'Baixando {destination.name}...', flush=True)
    with urlopen(url, timeout=60) as response, temporary.open('wb') as output:
        shutil.copyfileobj(response, output)
    temporary.replace(destination)


def main():
    configure_argos()
    from argostranslate import package
    installed = {(p.from_code, p.to_code, p.package_version) for p in package.get_installed_packages()}
    for source, target, version in PACKAGES:
        if (source, target, version) not in installed:
            filename = f'translate-{source}_{target}-{version.replace(".", "_")}.argosmodel'
            archive = MODEL_DIR / 'downloads' / filename
            download('https://data.argosopentech.com/argospm/v1/' + filename, archive)
            package.install_from_path(archive)
        download(f'https://github.com/LibreTranslate/MiniSBD/releases/download/v0.0.1/{source}.onnx', SBD_DIR / f'{source}.onnx')
    print('Argos instalado: japones -> ingles -> portugues brasileiro. Traducao offline pronta.', flush=True)


if __name__ == '__main__':
    main()

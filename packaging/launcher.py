"""Entrada única do PyInstaller; nenhum segredo é lido durante o build."""
import multiprocessing
import sys


if __name__ == '__main__':
    multiprocessing.freeze_support()
    if len(sys.argv) == 3 and sys.argv[1] == '--self-test':
        from gamelens.portable_check import run
        sys.exit(run(sys.argv[2]))
    from gamelens.mvp_ui import main
    sys.exit(main())

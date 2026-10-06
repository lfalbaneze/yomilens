"""Avaliação opt-in do TranslateGemma real; sem OpenAI e sem resposta fictícia."""
import argparse
import json
from pathlib import Path
import threading
import time
from gamelens.core import Job
from gamelens.mvp import MVPOptions
from gamelens.ollama_translation import OllamaProvider


PHRASES = ('こんにちは、旅人。村へようこそ。', 'この剣は百ゴールドです。',
           'セーブ', 'ロード', 'ゲームを終了しますか？', '私はメダロットが大好きです。')
PHOTO_CASES = (
    ('Transcrição manual da primeira foto; sem executar OCR.', 'なきそうだし・・・'),
    ('Primeira linha visível da segunda foto; frase incompleta.', 'とくに わるいところは'),
    ('Exemplo sintético de duas linhas; não é transcrição do jogo.', 'とくに わるいところは\nないんだけどね。'),
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', help='Salvar explicitamente frases de teste, traduções e tempos em JSON UTF-8.')
    parser.add_argument('--photo-cases', action='store_true', help='Avaliar os trechos das fotos e um exemplo sintético de duas linhas, sem OCR.')
    args = parser.parse_args()
    provider = OllamaProvider()
    results = []
    cases = PHOTO_CASES if args.photo_cases else [(None, text) for text in PHRASES]
    for index, (source, original) in enumerate(cases):
        job = Job('evaluation', str(index), 1, original, (), 'selected')
        started = time.perf_counter()
        result = provider.translate((job,), MVPOptions(), threading.Event(), lambda: True)
        row = dict(original=original, translation=result[job.block],
                   elapsed_ms=round((time.perf_counter()-started)*1000, 2), usage=result.usage)
        if source:
            row['source'] = source
        results.append(row)
        # ASCII no terminal evita corrupção de japonês por code pages do PowerShell.
        print(json.dumps(row, ensure_ascii=True), flush=True)
    if args.output:
        Path(args.output).write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Ollama real: respostas recebidas. Qualidade linguistica precisa de revisao humana.')


if __name__ == '__main__':
    main()

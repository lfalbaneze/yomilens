"""Avaliação opt-in do modelo local real; sem OpenAI e sem resposta fictícia."""
import argparse
import json
from pathlib import Path
import threading
import time
from gamelens.core import Job
from gamelens.mvp import MVPOptions, RESOURCE_MODES
from gamelens.ollama_translation import OllamaProvider, OLLAMA_MODEL, LOCAL_MODELS


PHRASES = ('こんにちは、旅人。村へようこそ。', 'この剣は百ゴールドです。',
           'セーブ', 'ロード', 'ゲームを終了しますか？', '私はメダロットが大好きです。',
           'ちょっと みせてごらん', 'ちょっとみせてごらん',
           'おにい様どちらへ?', 'すこしこの中学校をのぞいていくよ',
           'こんにちはー', 'やあこんにちは', 'ここがデンスケランドかぁ',
           'ここがデンスケランドかあ', 'またメダロットはかせにあいにきたのかい?')
ENGLISH_PHRASES = ('Could you give me a hand?', 'Keep an eye on him.',
                  "I'm just pulling your leg.", "You've got to be kidding me!",
                  "Don't let your guard down.", "Come back when you've found the key.",
                  'Would you like to save your progress?', 'This sword costs one hundred gold.',
                  'Not on my watch.', "There's no turning back now.")
PHOTO_CASES = (
    ('Transcrição corrigida da primeira foto; sem executar OCR.', 'なさそうだし・・・'),
    ('Primeira linha visível da segunda foto; frase incompleta.', 'とくに わるいところは'),
    ('Trechos das duas fotos combinados manualmente; sem OCR.', 'とくに わるいところは\nなさそうだし・・・'),
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', help='Salvar explicitamente frases de teste, traduções e tempos em JSON UTF-8.')
    parser.add_argument('--photo-cases', action='store_true', help='Avaliar as transcrições corrigidas das fotos e sua combinação manual, sem OCR.')
    parser.add_argument('--model', choices=LOCAL_MODELS, default=OLLAMA_MODEL, help='Modelo local explícito para comparação; não altera as configurações do aplicativo.')
    parser.add_argument('--source-language', choices=('ja', 'en'), default='ja')
    parser.add_argument('--resource-mode', choices=RESOURCE_MODES, default='balanced')
    args = parser.parse_args()
    if args.photo_cases and args.source_language != 'ja':
        parser.error('--photo-cases contém somente transcrições japonesas.')
    options = MVPOptions(ollama_model=args.model, source_language=args.source_language, resource_mode=args.resource_mode)
    provider = OllamaProvider()
    results = []
    phrases = ENGLISH_PHRASES if args.source_language == 'en' else PHRASES
    cases = PHOTO_CASES if args.photo_cases else [(None, text) for text in phrases]
    for index, (source, original) in enumerate(cases):
        job = Job('evaluation', str(index), 1, original, (), 'selected')
        started = time.perf_counter()
        result = provider.translate((job,), options, threading.Event(), lambda: True)
        row = dict(model=options.translation_model, source_language=options.source, resource_mode=options.resource_mode,
                   original=original, translation=result[job.block],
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

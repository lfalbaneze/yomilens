"""Mede Argos real com frases sintéticas; bloqueia conexões durante a inferência."""
import argparse
import json
import sys
import threading
import time
from gamelens.argos_translation import ArgosProvider
from gamelens.core import Job
from gamelens.mvp import MVPOptions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-language', choices=('ja', 'en'), default='ja')
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    def offline(event, details):
        if event == 'socket.connect':
            raise RuntimeError('Argos tentou conectar à rede durante o teste offline.')
    sys.addaudithook(offline)
    provider = ArgosProvider()
    options = MVPOptions(translation_backend='argos', source_language=args.source_language)
    phrases = ['こんにちは、旅人。村へようこそ。', 'セーブ', 'ロード', '終了',
               'メダロット', 'メダロットG', 'メダロット2', 'メダロット・ナビ',
               'メダロット弐CORE', 'メダアルバム', 'プレイ時間', '取扱説明書',
               'この剣はとても強い。', 'ゲームを終了しますか？', '回復薬を使いますか？',
               'こんにちは、旅人。村へようこそ。']
    if args.source_language == 'en':
        from tests.mvp.local_evaluation import ENGLISH_PHRASES
        phrases = ENGLISH_PHRASES
    for index, text in enumerate(phrases):
        job = Job('evaluation', str(index), 1, text, (), 'test')
        start = time.perf_counter()
        result = provider.translate((job,), options, threading.Event(), lambda: True)
        print(json.dumps({'original': text, 'translation': result[job.block],
                          'ms': round((time.perf_counter()-start)*1000, 2), 'cold': index == 0,
                          'glossary': text in options.glossary}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()

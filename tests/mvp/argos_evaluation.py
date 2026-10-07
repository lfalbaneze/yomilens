"""Mede Argos real com frases sintéticas; bloqueia conexões durante a inferência."""
import json
import sys
import threading
import time
from gamelens.argos_translation import ArgosProvider
from gamelens.core import Job
from gamelens.mvp import MVPOptions


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    def offline(event, details):
        if event == 'socket.connect':
            raise RuntimeError('Argos tentou conectar à rede durante o teste offline.')
    sys.addaudithook(offline)
    provider = ArgosProvider()
    options = MVPOptions(translation_backend='argos')
    phrases = ['こんにちは、旅人。村へようこそ。', 'セーブ', 'ロード', '終了',
               'この剣はとても強い。', 'ゲームを終了しますか？', '回復薬を使いますか？',
               'こんにちは、旅人。村へようこそ。']
    for index, text in enumerate(phrases):
        job = Job('evaluation', str(index), 1, text, (), 'test')
        start = time.perf_counter()
        result = provider.translate((job,), options, threading.Event(), lambda: True)
        print(json.dumps({'original': text, 'translation': result[job.block],
                          'ms': round((time.perf_counter()-start)*1000, 2), 'cold': index == 0,
                          'glossary': text in options.glossary}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()

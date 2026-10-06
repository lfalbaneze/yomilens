from dataclasses import replace
import threading
import pytest
from gamelens.config import Settings
from gamelens.core import Rect, Detection, Tracker, TranslationCache, deduplicate, group_dialogue
from gamelens.translator import validate_response, TranslationError, OpenAIProvider


def detection(text='こんにちは', x=100, region='a', dialogue=False):
    return Detection(text, Rect(x,100,200,30),.95,region,dialogue)


@pytest.mark.parametrize('scale',[1,1.25,1.5])
def test_coordinates_negative_monitor_and_crop(scale):
    monitor = Rect(-1920, -100,1920,1080)
    physical = Rect(-1800,40,200,40)
    logical = physical.local(monitor,scale)
    assert logical.x*scale+monitor.x == physical.x
    assert logical.y*scale+monitor.y == physical.y
    assert logical.w*scale == physical.w


def test_overlapping_regions_keep_identical_text_elsewhere():
    items = [detection(region='a'),detection(region='b'),detection(x=800,region='c')]
    assert len(deduplicate(items)) == 2


def test_overlapping_region_winner_can_change_without_duplicate_tracks():
    tracker = Tracker(stable=0)
    tracker.update([detection(region='a')],now=0)
    job = tracker.jobs(now=0)[0]
    assert tracker.apply(job,'Olá')
    tracker.update([detection(region='b')],now=.1)
    assert len(tracker.blocks) == 1 and tracker.jobs(now=.1) == []
    assert next(iter(tracker.blocks.values())).detection.region == 'a'


def test_revision_late_response_and_expiry():
    tracker = Tracker(stable=0,expiry=1)
    tracker.update([detection()],now=0)
    old = tracker.jobs(now=0)[0]
    tracker.update([detection('さようなら')],now=.1)
    new = tracker.jobs(now=.1)[0]
    assert not tracker.apply(old,'Olá')
    assert tracker.apply(new,'Até logo')
    assert tracker.jobs(now=.2) == []
    tracker.expire(now=2)
    assert not tracker.blocks and not tracker.apply(new,'Até logo')


def test_slow_translation_survives_many_identical_frames():
    tracker = Tracker(stable=0,expiry=1)
    tracker.update([detection()],now=0)
    job = tracker.jobs(now=0)[0]
    for i in range(1,101):
        tracker.update([detection()],now=i*.05)
        assert tracker.jobs(now=i*.05) == []
    assert tracker.apply(job,'Olá')
    assert next(iter(tracker.blocks.values())).translation == 'Olá'


def test_typewriter_maximum_and_stabilization():
    tracker = Tracker(stable=.3,maximum=1)
    for i in range(1,10):
        tracker.update([detection('こんにちは世界です'[:i])],now=i*.1)
        assert tracker.jobs(now=i*.1) == []
    tracker.update([detection('こんにちは世界です！')],now=1.2)
    assert len(tracker.jobs(now=1.2)) == 1


def test_dialogue_grouping_is_explicit_and_vertical_not_merged():
    a = detection(dialogue=True)
    b = replace(a,text='次の行',rect=Rect(100,135,200,30))
    assert len(group_dialogue([a,b])) == 1
    assert len(group_dialogue([replace(a,dialogue=False),replace(b,dialogue=False)])) == 2
    vertical = replace(a,rect=Rect(500,100,30,160))
    other = replace(vertical,rect=Rect(450,100,30,160))
    assert len(group_dialogue([vertical,other])) == 2


def test_cache_context_glossary_model_and_eviction():
    tracker = Tracker(stable=0)
    tracker.update([detection()],now=0)
    job = tracker.jobs(now=0)[0]
    settings = Settings()
    key = TranslationCache.key(job,settings)
    assert key != TranslationCache.key(replace(job,context=(('以前','Antes'),)),settings)
    assert key != TranslationCache.key(job,replace(settings,model='outro'))
    assert key != TranslationCache.key(job,replace(settings,glossary={'勇者':'Herói'}))
    cache = TranslationCache(1)
    cache.put(key,'Olá')
    assert cache.get(key) == 'Olá'
    cache.put('outro','X')
    assert cache.get(key) is None


def test_session_invalidation():
    tracker = Tracker(stable=0)
    tracker.update([detection()],now=0)
    job = tracker.jobs(now=0)[0]
    tracker.session = 'new'
    assert not tracker.apply(job,'Olá')


def test_provider_validates_identifiers():
    tracker = Tracker(stable=0)
    tracker.update([detection()],now=0)
    jobs = tracker.jobs(now=0)
    assert validate_response({'translations':[{'id':jobs[0].block,'text':'Olá'}]},jobs)[jobs[0].block] == 'Olá'
    for data in ({'translations':[]},{'translations':[{'id':'unknown','text':'X'}]},{'translations':[{'id':jobs[0].block,'text':''}]}):
        with pytest.raises(TranslationError):
            validate_response(data,jobs)


def test_profile_roundtrip_validation_and_no_credentials(tmp_path):
    path = tmp_path/'profile.json'
    Settings().save(path)
    assert Settings.load(path).source == 'ja'
    assert 'API_KEY' not in path.read_text()
    with pytest.raises(ValueError):
        replace(Settings(),expiry_ms=100).validate()
    with pytest.raises(ValueError):
        replace(Settings(),source='en').validate()


def test_request_limit_counts_attempts():
    provider = OpenAIProvider()
    settings = replace(Settings(),requests_session=1)
    stop = threading.Event()
    provider.reserve(settings,stop,lambda: True)
    with pytest.raises(TranslationError):
        provider.reserve(settings,stop,lambda: True)
    assert provider.attempts == 1

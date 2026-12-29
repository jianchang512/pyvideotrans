from pathlib import Path

import pytest

from videotrans.configure.config import app_cfg
from videotrans.task import _stage_prepare, _stage_translate
from videotrans.task.taskcfg import TaskCfgVTT
from videotrans.task.trans_create import TransCreate
from videotrans.util.help_srt import get_subtitle_from_srt


def _texts(path):
    return [cue['text'] for cue in get_subtitle_from_srt(str(path))]


def _write_srt(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f'1\n00:00:00,000 --> 00:00:01,000\n{text}\n', encoding='utf-8')


@pytest.fixture
def extract(monkeypatch, tmp_path):
    monkeypatch.setattr(app_cfg, 'exec_mode', 'cli')
    monkeypatch.setattr(app_cfg, 'stoped_uuid_set', set())
    monkeypatch.setattr(app_cfg, 'current_status', 'ing')
    monkeypatch.setattr(app_cfg, 'queue_novice', {})

    def translate(*, text_list, **kwargs):
        assert [cue['text'] for cue in text_list] == ['Hello']
        for cue in text_list:
            cue['text'] = 'Hallo'
        return text_list

    monkeypatch.setattr(_stage_translate, 'run_trans', translate)
    monkeypatch.setattr(_stage_prepare, 'get_video_info', lambda _: {
        'time': 1000, 'streams_audio': 0, 'video_streams': 1,
        'video_codec_name': 'h264', 'color': 'yuv420p',
    })
    out = tmp_path / 'out'
    out.mkdir()

    def run(stem, target, output_srt=0, adjacent=False, preload=True, cached_target=None):
        video = tmp_path / f'{stem}.mp4'
        video.touch()
        app_cfg.stoped_uuid_set.clear()
        task = TransCreate(cfg=TaskCfgVTT(
            name=str(video), noextname=stem, ext='mp4', uuid='extract',
            target_dir=str(out), cache_folder=str(tmp_path / 'cache'), app_mode='tiqu',
            source_language_code='en', target_language_code=target,
            voice_role='No', output_srt=output_srt, copysrt_rawvideo=adjacent,
            clear_cache=False,
        ))
        if preload:
            _write_srt(Path(task.cfg.source_sub), 'Hello')
        if cached_target:
            _write_srt(Path(task.cfg.target_sub), cached_target)
        task.prepare()
        task.recogn()
        task.trans()
        task.task_done()
        assert task.hasend
        assert not Path(task.cfg.cache_folder).exists()
        return out

    return run


@pytest.mark.parametrize('stem, target, output_srt, adjacent, expected', [
    ('en', '', 0, False, 'Hello'),
    ('en', 'de', 0, False, 'Hallo'),
    ('de', 'de', 0, False, 'Hallo'),
    ('video', 'de', 0, False, 'Hallo'),
    ('en', 'de', 1, False, 'Hello\nHallo'),
    ('de', 'de', 2, True, 'Hallo\nHello'),
    ('video', 'de', 1, False, 'Hello\nHallo'),
])
def test_extraction_keeps_published_subtitles(extract, tmp_path, stem, target,
                                               output_srt, adjacent, expected):
    out = extract(stem, target, output_srt, adjacent)
    published = (tmp_path if adjacent else out) / f'{stem}.srt'
    assert _texts(published) == [expected]
    outputs = set() if adjacent else {published}
    if target:
        original = out / f'{stem}-en.srt'
        assert _texts(original) == ['Hello']
        outputs.add(original)
    assert set(out.glob('*.srt')) == outputs


@pytest.mark.parametrize('target', ['', 'de'])
def test_preloaded_source_with_publish_name_is_preserved(extract, tmp_path, target):
    out = tmp_path / 'out'
    _write_srt(out / 'en.srt', 'Hello')
    extract('en', target, preload=False)
    assert _texts(out / 'en.srt') == ['Hello']
    if target:
        assert _texts(out / 'en-en.srt') == ['Hello']
        assert _texts(out / 'en-de.srt') == ['Hallo']


@pytest.mark.parametrize('adjacent', [False, True])
def test_existing_translation_is_not_overwritten(extract, tmp_path, adjacent):
    out = tmp_path / 'out'
    final = out / 'video.srt'
    _write_srt(final, 'Edited result')
    adjacent_srt = tmp_path / 'video.srt'
    if adjacent:
        _write_srt(adjacent_srt, 'Existing adjacent')
    extract('video', 'de', adjacent=adjacent)
    assert _texts(final) == ['Edited result']
    if adjacent:
        assert _texts(adjacent_srt) == ['Existing adjacent']


def test_adjacent_collision_does_not_fall_back_to_output_dir(extract, tmp_path):
    adjacent = tmp_path / 'en.srt'
    _write_srt(adjacent, 'Existing adjacent')
    out = tmp_path / 'out'
    _write_srt(out / 'en.srt', 'Hello')
    extract('en', 'de', adjacent=True, preload=False)
    assert _texts(adjacent) == ['Existing adjacent']
    assert set(out.glob('*.srt')) == {out / 'en.srt', out / 'en-en.srt'}


def test_existing_source_only_result_is_overwritten(extract, tmp_path):
    final = tmp_path / 'out' / 'video.srt'
    _write_srt(final, 'Edited result')
    extract('video', '')
    assert _texts(final) == ['Hello']


@pytest.mark.parametrize('stem', ['de', 'video'])
def test_preloaded_target_keeps_existing_translation(extract, tmp_path, stem):
    out = tmp_path / 'out'
    final = out / f'{stem}.srt'
    _write_srt(final, 'Edited result')
    if stem != 'de':
        _write_srt(out / 'de.srt', 'Preloaded translation')
    extract(stem, 'de')
    assert _texts(final) == ['Edited result']
    assert set(out.glob('*.srt')) == {final}


def test_repeat_extraction_reuses_original_without_overwriting_result(extract):
    out = extract('en', 'de')
    extract('en', 'de', output_srt=1, preload=False)
    assert _texts(out / 'en.srt') == ['Hallo']
    assert _texts(out / 'en-en.srt') == ['Hello']
    assert set(out.glob('*.srt')) == {out / 'en.srt', out / 'en-en.srt'}


def test_cached_target_collision_is_published(extract):
    out = extract('de', 'de', cached_target='Cached target')
    assert _texts(out / 'de.srt') == ['Cached target']
    assert set(out.glob('*.srt')) == {out / 'de.srt'}


@pytest.mark.parametrize('stem, target, expected', [
    ('EN', '', 'Hello'),
    ('DE', 'de', 'Hallo'),
])
def test_case_variant_language_names(extract, stem, target, expected):
    out = extract(stem, target)
    assert _texts(out / f'{stem}.srt') == [expected]


def test_existing_collision_alternate_is_not_overwritten(extract, tmp_path):
    out = tmp_path / 'out'
    _write_srt(out / 'en.srt', 'Hello')
    _write_srt(out / 'en-de.srt', 'Edited result')
    extract('en', 'de', preload=False)
    assert _texts(out / 'en.srt') == ['Hello']
    assert _texts(out / 'en-de.srt') == ['Edited result']

"""Actual parser, VTV params, TransCreate construction and cached recogn/translate."""
from pathlib import Path
import subprocess
import pytest
import cli
from videotrans.configure import config
from videotrans.configure.config import app_cfg
from videotrans.task.taskcfg import TaskCfgVTT
from videotrans.task.trans_create import TransCreate

EN = b'1\r\n00:00:00,000 --> 00:00:00,200\r\nHuman edit A\r\n'
DE = b'1\n00:00:00,000 --> 00:00:00,200\nMenschliche Bearbeitung\n'


def media(path, color):
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i',
                    f'color=c={color}:s=32x32:r=10:d=0.3', '-c:v', 'mpeg4',
                    str(path)], check=True)
    return path


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(config, 'ROOT_DIR', str(tmp_path/'program'))
    monkeypatch.setattr(config, 'TEMP_DIR', str(tmp_path/'temp'))
    monkeypatch.setattr(app_cfg, 'exec_mode', 'cli')
    monkeypatch.setattr(app_cfg, 'current_status', 'ing')
    monkeypatch.setattr(app_cfg, 'exit_soft', False)
    monkeypatch.setattr(app_cfg, 'stoped_uuid_set', set())
    return tmp_path


def start(video, root, *flags):
    opts = ['--task', 'vtv', '--name', str(video), '--source_language_code', 'en',
            '--target_language_code', 'de', *flags]
    if root is not None:
        opts += ['--output-dir', str(root)]
    args = cli.build_parser().parse_args(opts)
    return TransCreate(cfg=TaskCfgVTT(**cli.build_common_params(args, output_dir=args.output_dir),
                                     **cli.build_vtv_params(args)))


def save(task):
    p = Path(task.cfg.target_dir)
    p.mkdir(parents=True, exist_ok=True)
    Path(task.cfg.source_sub).write_bytes(EN)
    Path(task.cfg.target_sub).write_bytes(DE)
    (p/'notes.txt').write_bytes(b'unrelated handwritten note')
    return p


@pytest.mark.parametrize('custom', [False, True])
@pytest.mark.parametrize('name', ['my video.mp4', 'my-video.mp4'])
@pytest.mark.parametrize('keep', [False, True])
def test_distinct_sources_never_delete_or_reuse(workspace, custom, name, keep):
    a = media(workspace/'a'/'my video.mp4', 'red')
    b = media(workspace/'b'/name, 'blue')
    assert a.read_bytes() != b.read_bytes()
    root = workspace/'custom' if custom else None
    first = start(a, root)
    old = save(first)
    second = start(b, root, *(['--no-clear-cache'] if keep else []))
    if Path(second.cfg.source_sub).exists():
        second.recogn()  # actual cached-subtitle short-circuit; never call a provider
        assert not second.source_srt_list, 'second video reused first video subtitles'
    assert (old/'en.srt').read_bytes() == EN
    assert (old/'de.srt').read_bytes() == DE
    assert (old/'notes.txt').read_bytes() == b'unrelated handwritten note'
    assert Path(second.cfg.target_dir) != old
    assert not Path(second.cfg.source_sub).exists()
    assert a.exists() and b.exists()


@pytest.mark.parametrize('custom', [False, True])
@pytest.mark.parametrize('keep', [False, True])
def test_ambiguous_preloads_need_explicit_ownership(workspace, custom, keep):
    a = media(workspace/'a'/'my video.mp4', 'red')
    root = workspace/'custom' if custom else None
    parent = root or workspace/'program'/'output'
    legacy = parent/'my-video-mp4'; legacy.mkdir(parents=True)
    (legacy/'en.srt').write_bytes(EN)
    (legacy/'de.srt').write_bytes(DE)
    with pytest.raises(ValueError, match='adopt|ownership|unmarked'):
        start(a, root, *(['--no-clear-cache'] if keep else []))
    assert (legacy/'en.srt').read_bytes() == EN
    assert (legacy/'de.srt').read_bytes() == DE



import hashlib
import json
import os
import sys
from videotrans.task.cli_vtv_output import (
    MARKER, LOCK, source_id, reserve_output, verify_output, finish_output as _finish_output, output_lock
)
from videotrans.task import clean_life
from videotrans.util import gpus


def snapshot(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob('*') if p.is_file()}


def owner(root):
    return json.loads((root / MARKER).read_text())


def finish_output(folder, source, identity, names, *, prior=None):
    # Synthetic fixtures explicitly write the named paths themselves.
    generated = {}
    for name in names:
        path = folder / name
        generated[name] = '0' * 64 if name.endswith('/') else hashlib.sha256(path.read_bytes()).hexdigest()
    _finish_output(folder, source, identity, generated, prior=prior)


def completed(root, src):
    folder, identity = reserve_output(root, src, 'talk-mp4', ('en', 'de'))
    verify_output(folder, src, identity, ('en', 'de'), clear=True)
    (folder / 'en.srt').write_bytes(EN)
    (folder / 'de.srt').write_bytes(DE)
    (folder / 'talk.mp4').write_bytes(b'generated movie')
    finish_output(folder, src, identity, {'en.srt', 'de.srt', 'talk.mp4'})
    return folder, identity


@pytest.mark.parametrize('clear', [False, True])
@pytest.mark.parametrize('mutation', ['edited', 'new-language', 'unrelated-video', 'missing'])
def test_completed_folder_rejects_ambiguous_bytes(tmp_path, clear, mutation):
    src = media(tmp_path/'input'/'talk.mp4', 'red'); root=tmp_path/'out'
    with output_lock(root):
        folder, identity = completed(root, src)
        if mutation == 'edited':
            (folder/'en.srt').write_bytes(EN.replace(b' A', b' B'))
        elif mutation == 'new-language':
            (folder/'fr.srt').write_bytes(b'manual new language')
        elif mutation == 'unrelated-video':
            (folder/'translated.mkv').write_bytes(b'keep unrelated movie')
        else:
            (folder/'de.srt').unlink()
        before = snapshot(folder)
        with pytest.raises(ValueError, match='unknown, missing or modified'):
            reserve_output(root, src, 'talk-mp4', ('en','fr'), clear=clear)
        assert snapshot(folder) == before
        assert owner(folder)['state'] == 'complete'


@pytest.mark.parametrize('clear', [False, True])
def test_complete_same_source_reuses_exact_path(tmp_path, clear):
    src = media(tmp_path/'input'/'talk.mp4', 'red'); root=tmp_path/'out'
    with output_lock(root):
        folder, identity = completed(root, src)
        before = snapshot(folder)
        again, same = reserve_output(root, src, 'talk-mp4', ('en','fr'), clear=clear)
        assert (again,same)==(folder,identity)
        assert snapshot(folder)==before
        prior=verify_output(folder, src, identity, ('en','fr'), clear=clear)
        assert owner(folder)['state']=='running'
        assert (folder/'en.srt').exists() is not clear
        assert (folder/'de.srt').exists() is not clear
        assert (folder/'talk.mp4').exists() is not clear
        (folder/'fr.srt').write_bytes(b'result')
        finish_output(folder, src, identity, {'fr.srt'}, prior=prior)
        assert owner(folder)['state']=='complete'


def test_changes_between_reservation_and_clear_refused(tmp_path):
    src=media(tmp_path/'input'/'talk.mp4','red'); root=tmp_path/'out'
    with output_lock(root):
        folder,identity=completed(root,src)
        reserve_output(root,src,'talk-mp4',('en','de'))
        (folder/'en.srt').write_bytes(b'new manual edit')
        before=snapshot(folder)
        with pytest.raises(ValueError,match='unknown, missing or modified'):
            verify_output(folder,src,identity,('en','de'),clear=True)
        assert snapshot(folder)==before


def test_interrupted_result_stays_unclaimed(tmp_path):
    src=media(tmp_path/'input'/'talk.mp4','red'); root=tmp_path/'out'
    with output_lock(root):
        folder,ident=reserve_output(root,src,'talk-mp4',('en','de'))
        verify_output(folder,src,ident,('en','de'),clear=True)
        (folder/'en.srt').write_bytes(EN)
        before=snapshot(folder)
        for clear in (True,False):
            with pytest.raises(ValueError,match='interrupted'):
                reserve_output(root,src,'talk-mp4',('en','de'),clear=clear)
        assert snapshot(folder)==before
        assert owner(folder)['state']=='running'


def test_unknown_during_processing_never_gets_manifest(tmp_path):
    src=media(tmp_path/'input'/'talk.mp4','red'); root=tmp_path/'out'
    with output_lock(root):
        folder,ident=reserve_output(root,src,'talk-mp4',('en','de'))
        verify_output(folder,src,ident,('en','de'),clear=True)
        (folder/'en.srt').write_bytes(EN)
        (folder/'notes.txt').write_bytes(b'not produced')
        before=snapshot(folder)
        with pytest.raises(ValueError,match='untracked'):
            finish_output(folder,src,ident,{'en.srt'})
        assert snapshot(folder)==before


def test_adoption_copies_selected_subtitles_and_leaves_originals(tmp_path):
    src=media(tmp_path/'input'/'talk.mp4','red'); root=tmp_path/'out'
    old=root/'talk-mp4';old.mkdir(parents=True)
    (old/'en.srt').write_bytes(EN);(old/'de.srt').write_bytes(DE)
    (old/'fr.srt').write_bytes(b'unselected');(old/'translated.mkv').write_bytes(b'personal')
    before=snapshot(old)
    with output_lock(root):
        folder,ident=reserve_output(root,src,'talk-mp4',('en','de'),adopt=True,clear=False)
        assert folder!=old
        assert snapshot(old)==before
        assert (folder/'en.srt').read_bytes()==EN and (folder/'de.srt').read_bytes()==DE
        assert not (folder/'fr.srt').exists() and not (folder/'translated.mkv').exists()
        prior=verify_output(folder,src,ident,('en','de'),clear=False)
        (folder/'en.srt').write_bytes(b'normalized working copy')
        assert snapshot(old)==before
        finish_output(folder,src,ident,{'en.srt','de.srt'},prior=prior)
        again,_=reserve_output(root,src,'talk-mp4',('en','de'),clear=False)
        assert again==folder and snapshot(old)==before


def test_failed_copy_retains_legacy_and_never_claims_partial(tmp_path,monkeypatch):
    import videotrans.task.cli_vtv_output as mod
    src=media(tmp_path/'input'/'talk.mp4','red');root=tmp_path/'out';old=root/'talk-mp4'
    old.mkdir(parents=True);(old/'en.srt').write_bytes(EN);before=snapshot(old)
    original=mod._file_digest
    def fail(path):
        if Path(path).parent!=old and Path(path).name=='en.srt':
            raise OSError('simulated adoption interruption')
        return original(path)
    monkeypatch.setattr(mod,'_file_digest',fail)
    with output_lock(root):
        with pytest.raises(OSError,match='interruption'):
            reserve_output(root,src,'talk-mp4',('en','de'),adopt=True,clear=False)
        assert snapshot(old)==before
        other=next(p for p in root.iterdir() if p.name not in (LOCK,old.name))
        assert owner(other)['state']=='running'


def test_full_digest_catches_metadata_preserved_outside_old_samples(tmp_path):
    src=tmp_path/'large.mp4'
    src.write_bytes(b'0'*(1024*1024))
    before=source_id(src); st=src.stat()
    with src.open('r+b') as f:
        f.seek(220000);f.write(b'1')
    os.utime(src,ns=(st.st_atime_ns,st.st_mtime_ns))
    assert src.stat().st_size==st.st_size and src.stat().st_mtime_ns==st.st_mtime_ns
    assert before!=source_id(src)


def test_windows_like_ctime_path_handle_difference(tmp_path,monkeypatch):
    import videotrans.task.cli_vtv_output as mod
    from types import SimpleNamespace
    src=tmp_path/'spaced input.mp4';src.write_bytes(b'edited')
    before=source_id(src)
    original=mod.os.fstat
    def handle_stat(fd):
        st=original(fd)
        attrs={k:getattr(st,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns','st_mode')}
        attrs['st_ctime_ns']+=123456789
        return SimpleNamespace(**attrs)
    monkeypatch.setattr(mod.os,'fstat',handle_stat)
    assert source_id(src)==before


def test_source_changed_before_finish_leaves_running_marker(tmp_path):
    src=media(tmp_path/'input'/'talk.mp4','red');root=tmp_path/'out'
    with output_lock(root):
        folder,ident=reserve_output(root,src,'talk-mp4',('en','de'))
        verify_output(folder,src,ident,('en','de'),clear=True)
        (folder/'en.srt').write_bytes(EN)
        src.write_bytes(b'changed')
        before=snapshot(folder)
        with pytest.raises(ValueError,match='changed'):
            finish_output(folder,src,ident,{'en.srt'})
        assert snapshot(folder)==before

@pytest.mark.parametrize('custom',[False,True])
@pytest.mark.parametrize('fail_after_processing',[False,True])
def test_actual_cli_adoption_and_rerun(workspace,monkeypatch,capsys,custom,fail_after_processing):
    """Actual VTV path and FFmpeg; synchronous Qt prepare and unavailable providers isolated."""
    from videotrans.task import _stage_prepare,_stage_recogn,_stage_translate
    from videotrans.configure.config import settings
    a=workspace/'spaced input'/'short movie.mp4';a.parent.mkdir()
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=red:s=64x64:r=10:d=1','-f','lavfi','-i','sine=frequency=440:sample_rate=16000:duration=1','-c:v','libx264','-pix_fmt','yuv420p','-c:a','aac','-shortest',str(a)],check=True)
    root=workspace/'custom output' if custom else workspace/'program'/'output'
    old=root/'short-movie-mp4';old.mkdir(parents=True)
    (old/'en.srt').write_bytes(EN);(old/'de.srt').write_bytes(DE)
    (old/'translated.mkv').write_bytes(b'private old video'); orig=snapshot(old)
    monkeypatch.setattr(config,'init_run',lambda:None);monkeypatch.setattr(config,'defaulelang','en')
    monkeypatch.setattr(cli,'setup_logging',lambda *a,**kw:None);monkeypatch.setattr(gpus,'check_hardware_availability',lambda:None)
    monkeypatch.setattr(clean_life,'safe_quit',lambda:None)
    monkeypatch.setattr(app_cfg,'queue_novice',{})
    monkeypatch.setattr(_stage_prepare,'run_in_threadpool',lambda fn,*a,**kw:fn(*a,**kw))
    monkeypatch.setattr(_stage_recogn,'run_recogn',lambda **kw:pytest.fail('unexpected ASR provider'))
    monkeypatch.setattr(_stage_translate,'run_trans',lambda **kw:pytest.fail('unexpected translation provider'))
    monkeypatch.setitem(settings,'ffmpeg_cmd','');monkeypatch.setitem(settings,'out_video_ext','.mp4')
    def run(*flags):
        argv=['cli.py','--task','vtv','--name',str(a),'--source_language_code','en','--target_language_code','de','--subtitle_type','2',*flags]
        if custom: argv+=['--output-dir',str(root)]
        monkeypatch.setattr(sys,'argv',argv)
        return cli.main()
    if fail_after_processing:
        def fail(task): raise RuntimeError('synthetic assembly failure after subtitle processing')
        monkeypatch.setattr(TransCreate,'assembling',fail)
    assert run('--no-clear-cache','--adopt-output')==int(fail_after_processing)
    assert snapshot(old)==orig
    folder=next(p for p in root.iterdir() if p!=old)
    if fail_after_processing:
        assert owner(folder)['state']=='running'
        before=snapshot(folder)
        assert run('--no-clear-cache')==1
        assert snapshot(folder)==before
    else:
        assert owner(folder)['state']=='complete'
        generated=folder/'short movie.mp4'
        assert generated.is_file() and generated.stat().st_size>0
        subs=subprocess.check_output(['ffmpeg','-v','error','-i',str(generated),'-map','0:s:0','-f','srt','-'],text=True)
        assert 'Menschliche Bearbeitung' in subs
        assert str(folder) in capsys.readouterr().out
        # Complete verified same-video rerun: stable path, working subtitle reuse.
        assert run('--no-clear-cache','--quiet')==0
        assert owner(folder)['state']=='complete'
        assert str(folder) in capsys.readouterr().out
        assert generated.is_file()
    assert snapshot(old)==orig
    assert not (root/LOCK).exists()

@pytest.mark.parametrize('custom',[False,True])
def test_actual_cli_two_sources_completed_default_clear(workspace,monkeypatch,capsys,custom):
    from videotrans.task import _stage_prepare,_stage_recogn,_stage_translate
    from videotrans.configure.config import settings
    from videotrans.util.help_srt import get_subtitle_from_srt
    a=workspace/'red source'/'same movie.mp4'
    b=workspace/'blue source'/'same movie.mp4'
    for path,color in ((a,'red'),(b,'blue')):
        path.parent.mkdir()
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i',f'color=c={color}:s=64x64:r=10:d=1','-f','lavfi','-i','sine=frequency=440:sample_rate=16000:duration=1','-c:v','libx264','-pix_fmt','yuv420p','-c:a','aac','-shortest',str(path)],check=True)
    root=workspace/'custom out' if custom else workspace/'program'/'output'
    monkeypatch.setattr(config,'init_run',lambda:None);monkeypatch.setattr(config,'defaulelang','en')
    monkeypatch.setattr(cli,'setup_logging',lambda *a,**kw:None);monkeypatch.setattr(gpus,'check_hardware_availability',lambda:None)
    monkeypatch.setattr(clean_life,'safe_quit',lambda:None);monkeypatch.setattr(app_cfg,'queue_novice',{})
    monkeypatch.setattr(_stage_prepare,'run_in_threadpool',lambda fn,*a,**kw:fn(*a,**kw))
    calls=[]
    # Real provider-free processing, synthetic provider boundary only.
    def recognition(**kw):
        color='RED' if 'red source' in kw['trk'].cfg.name else 'BLUE'
        calls.append(color)
        return get_subtitle_from_srt(EN.decode().replace('Human edit A',color),is_file=False)
    def translation(**kw):
        for x in kw['text_list']:
            x['text'] += ' translation'
        return kw['text_list']
    monkeypatch.setattr(_stage_recogn,'run_recogn',recognition);monkeypatch.setattr(_stage_translate,'run_trans',translation)
    monkeypatch.setitem(settings,'ffmpeg_cmd','');monkeypatch.setitem(settings,'out_video_ext','.mp4')
    def run(path,*flags):
        argv=['cli.py','--task','vtv','--name',str(path),'--source_language_code','en','--target_language_code','de','--subtitle_type','2',*flags]
        if custom: argv+=['--output-dir',str(root)]
        monkeypatch.setattr(sys,'argv',argv)
        return cli.main()
    assert run(a)==0
    first=root/'same-movie-mp4'; assert owner(first)['state']=='complete'
    before=snapshot(first)
    assert run(b,'--quiet')==0
    second=next(p for p in root.iterdir() if p!=first)
    assert owner(second)['state']=='complete' and snapshot(first)==before
    second_before=snapshot(second)
    assert run(a)==0
    assert owner(first)['state']=='complete' and snapshot(second)==second_before
    assert calls==['RED','BLUE','RED']
    printed=capsys.readouterr().out
    for folder,color,index in [(first,'RED',0),(second,'BLUE',2)]:
        out=folder/'same movie.mp4'
        srt=subprocess.check_output(['ffmpeg','-v','error','-i',str(out),'-map','0:s:0','-f','srt','-'],text=True)
        assert color+' translation' in srt
        pixel=subprocess.check_output(['ffmpeg','-v','error','-i',str(out),'-frames:v','1','-vf','scale=1:1','-f','rawvideo','-pix_fmt','rgb24','-'])
        assert len(pixel)==3 and pixel[index]>200 and max(c for i,c in enumerate(pixel) if i!=index)<40
        assert str(folder) in printed

@pytest.mark.parametrize('kind',['link','hardlink','empty-dir','corrupt-marker'])
def test_unsafe_or_unproven_existing_entries_refuse(tmp_path,kind):
    src=media(tmp_path/'input'/'talk.mp4','red');root=tmp_path/'out'
    with output_lock(root):
        folder,ident=completed(root,src)
        original=tmp_path/'personal.txt';original.write_bytes(b'personal original')
        if kind=='link': (folder/'user.txt').symlink_to(original)
        elif kind=='hardlink': os.link(original,folder/'user.txt')
        elif kind=='empty-dir': (folder/'new folder').mkdir()
        else: (folder/MARKER).write_bytes(b'bad marker')
        before=snapshot(folder)
        with pytest.raises(ValueError):
            reserve_output(root,src,'talk-mp4',('en','de'))
        assert snapshot(folder)==before and original.read_bytes()==b'personal original'


def test_missing_marker_between_reserve_and_constructor(tmp_path):
    src=media(tmp_path/'input'/'talk.mp4','red');root=tmp_path/'out'
    with output_lock(root):
        folder,ident=completed(root,src)
        reserve_output(root,src,'talk-mp4',('en','de'))
        (folder/MARKER).unlink()
        before=snapshot(folder)
        with pytest.raises(ValueError,match='ownership'):
            verify_output(folder,src,ident,('en','de'),clear=True)
        assert snapshot(folder)==before


def test_alias_and_timestamp_touch_same_exact_source(tmp_path):
    src=media(tmp_path/'input'/'talk.mp4','red');root=tmp_path/'out'
    link=tmp_path/'alias.mp4';link.symlink_to(src)
    before=source_id(src)
    os.utime(src,None)
    assert source_id(src)==source_id(link)==before


def test_root_lock_refuses_contender_and_preserves_stale(tmp_path):
    root=tmp_path/'out'
    with output_lock(root):
        assert (root/LOCK).is_dir()
        with pytest.raises(ValueError,match='locked'):
            with output_lock(root): pass
        assert (root/LOCK).is_dir()
    assert not (root/LOCK).exists()
    (root/LOCK).mkdir()
    with pytest.raises(ValueError,match='confirming'):
        with output_lock(root): pass
    assert (root/LOCK).is_dir()


def test_no_adoption_without_selected_preloads(tmp_path):
    src=media(tmp_path/'input'/'talk.mp4','red');root=tmp_path/'out';old=root/'talk-mp4'
    old.mkdir(parents=True);(old/'notes.txt').write_bytes(b'private')
    with output_lock(root):
        before=set(root.iterdir())
        with pytest.raises(ValueError,match='selected regular subtitle'):
            reserve_output(root,src,'talk-mp4',('en','de'),adopt=True,clear=False)
        assert set(root.iterdir())==before and (old/'notes.txt').read_bytes()==b'private'


@pytest.mark.parametrize('count',[700,3000])
def test_large_segment_inventory_compact_and_reusable(tmp_path,count):
    from videotrans.task import cli_vtv_output as mod
    src=media(tmp_path/'input'/'talk.mp4','red');root=tmp_path/'out'
    with output_lock(root):
        folder,ident=reserve_output(root,src,'talk-mp4',('en','de'))
        prior=verify_output(folder,src,ident,('en','de'),clear=True)
        segment=folder/'segment_audio_talk';segment.mkdir()
        generated={segment.name+'/':'0'*64}
        for n in range(count):
            f=segment/f'{n}-a long sentence with realistic text for subtitle dubbing segment.wav'
            f.write_bytes(f'audio {n}'.encode())
            generated[f.relative_to(folder).as_posix()]=hashlib.sha256(f.read_bytes()).hexdigest()
        _finish_output(folder,src,ident,generated,prior=prior)
        marker=folder/MARKER
        assert marker.stat().st_size < 1024
        assert mod._read_owner(folder)['inventory']['count']==count+1
        for clear in (False,True):
            assert reserve_output(root,src,'talk-mp4',('en','de'),clear=clear)==(folder,ident)
        prior=verify_output(folder,src,ident,('en','de'),clear=False)
        assert prior==generated
        _finish_output(folder,src,ident,{},prior=prior)
        prior=verify_output(folder,src,ident,('en','de'),clear=True)
        assert prior=={} and not segment.exists()
        _finish_output(folder,src,ident,{},prior=prior)
        assert owner(folder)['inventory']['count']==0


@pytest.mark.parametrize('margin',[-1,0,1])
def test_marker_reader_writer_same_encoded_boundary(tmp_path,monkeypatch,margin):
    from videotrans.task import cli_vtv_output as mod
    src=media(tmp_path/'input'/'talk.mp4','red');root=tmp_path/'out'
    with output_lock(root):
        folder,ident=reserve_output(root,src,'talk-mp4',('en','de'))
        before=owner(folder)
        # read old marker is guaranteed smaller; new language extends encoded data.
        update={**before,'languages':['de','en','x'*120]}
        encoded=json.dumps(update,ensure_ascii=True,sort_keys=True,separators=(',',':')).encode()
        monkeypatch.setattr(mod,'_MAX_MARKER_BYTES',len(encoded)+margin)
        old_bytes=(folder/MARKER).read_bytes()
        if margin<0:
            with pytest.raises(ValueError,match='size limit'):
                mod._write_owner(folder,update,before)
            assert (folder/MARKER).read_bytes()==old_bytes
        else:
            mod._write_owner(folder,update,before)
            assert mod._read_owner(folder)==update
            assert (folder/MARKER).stat().st_size==len(encoded)


def test_untracked_recognized_filename_during_task_not_adopted(tmp_path):
    from types import SimpleNamespace
    from videotrans.task import cli_vtv_output as mod
    src=media(tmp_path/'input'/'talk.mp4','red');root=tmp_path/'out'
    with output_lock(root):
        folder,ident=reserve_output(root,src,'talk-mp4',('en','de'))
        prior=verify_output(folder,src,ident,('en','de'),clear=True)
        task=SimpleNamespace(cfg=SimpleNamespace(cli_output_id=ident,target_dir=str(folder)),
                             cli_prior=prior,cli_generated={})
        good=folder/'en.srt'
        mod.check_task_output(task,good);good.write_bytes(EN);mod.record_task_output(task,good)
        bad=folder/'translated.mkv';bad.write_bytes(b'user inserted')
        before=snapshot(folder)
        with pytest.raises(ValueError,match='untracked or modified'):
            mod.check_task_output(task,bad)
        with pytest.raises(ValueError,match='untracked'):
            _finish_output(folder,src,ident,task.cli_generated,prior=prior)
        assert snapshot(folder)==before and owner(folder)['state']=='running'


def test_post_write_edit_refuses_commit_and_preserves_bytes(tmp_path):
    from types import SimpleNamespace
    from videotrans.task import cli_vtv_output as mod
    src=media(tmp_path/'input'/'talk.mp4','red');root=tmp_path/'out'
    with output_lock(root):
        folder,ident=reserve_output(root,src,'talk-mp4',('en','de'))
        prior=verify_output(folder,src,ident,('en','de'),clear=True)
        task=SimpleNamespace(cfg=SimpleNamespace(cli_output_id=ident,target_dir=str(folder)),
                             cli_prior=prior,cli_generated={})
        p=folder/'en.srt';mod.check_task_output(task,p);p.write_bytes(EN);mod.record_task_output(task,p)
        p.write_bytes(b'manual edit after write')
        before=snapshot(folder)
        with pytest.raises(ValueError,match='untracked'):
            _finish_output(folder,src,ident,task.cli_generated,prior=prior)
        assert snapshot(folder)==before and owner(folder)['state']=='running'


def test_incomplete_or_tampered_prior_proof_never_completes(tmp_path):
    src=media(tmp_path/'input'/'talk.mp4','red');root=tmp_path/'out'
    with output_lock(root):
        folder,ident=completed(root,src)
        prior=verify_output(folder,src,ident,('en','de'),clear=False)
        before=snapshot(folder)
        with pytest.raises(ValueError,match='prior inventory'):
            _finish_output(folder,src,ident,{},prior={})
        assert snapshot(folder)==before
        _finish_output(folder,src,ident,{},prior=prior)
        assert owner(folder)['state']=='complete'


def test_large_inventory_commitment_detects_removed_entry(tmp_path):
    src=media(tmp_path/'input'/'talk.mp4','red');root=tmp_path/'out'
    with output_lock(root):
        folder,ident=completed(root,src)
        (folder/'talk.mp4').unlink()
        before=snapshot(folder)
        with pytest.raises(ValueError,match='unknown, missing or modified'):
            reserve_output(root,src,'talk-mp4',('en','de'))
        assert snapshot(folder)==before


@pytest.mark.parametrize('subtitle_only',[True,False])
def test_cli_subtitle_only_and_windows_long_output_branch(workspace,monkeypatch,capsys,subtitle_only):
    from types import SimpleNamespace
    from videotrans.task import _stage_prepare,_stage_recogn,_stage_translate,_stage_assemble
    from videotrans.configure.config import settings
    a=workspace/'spaced input'/'short movie.mp4';a.parent.mkdir()
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=red:s=64x64:r=10:d=1','-f','lavfi','-i','sine=frequency=440:sample_rate=16000:duration=1','-c:v','libx264','-pix_fmt','yuv420p','-c:a','aac','-shortest',str(a)],check=True)
    root=workspace/'out'
    if not subtitle_only:
        for i in range(4):root/=str(i)*60
        # Exercise the Windows-only path-choice branch without pretending to
        # run native Windows. Soft-subtitle encoding uses real Linux FFmpeg.
        monkeypatch.setattr(_stage_assemble,'platform',SimpleNamespace(system=lambda:'Windows'))
    old=root/'short-movie-mp4';old.mkdir(parents=True)
    (old/'en.srt').write_bytes(EN);(old/'de.srt').write_bytes(DE); original=snapshot(old)
    monkeypatch.setattr(config,'init_run',lambda:None);monkeypatch.setattr(config,'defaulelang','en')
    monkeypatch.setattr(cli,'setup_logging',lambda *a,**kw:None);monkeypatch.setattr(gpus,'check_hardware_availability',lambda:None)
    monkeypatch.setattr(clean_life,'safe_quit',lambda:None);monkeypatch.setattr(app_cfg,'queue_novice',{})
    monkeypatch.setattr(_stage_prepare,'run_in_threadpool',lambda fn,*a,**kw:fn(*a,**kw))
    monkeypatch.setattr(_stage_recogn,'run_recogn',lambda **kw:pytest.fail('unexpected ASR provider'))
    monkeypatch.setattr(_stage_translate,'run_trans',lambda **kw:pytest.fail('unexpected translation provider'))
    monkeypatch.setitem(settings,'ffmpeg_cmd','');monkeypatch.setitem(settings,'out_video_ext','.mp4')
    def run(*flags):
        argv=['cli.py','--task','vtv','--name',str(a),'--source_language_code','en','--target_language_code','de',
              '--output-dir',str(root),'--voice_role','No','--subtitle_type','0' if subtitle_only else '2',*flags]
        monkeypatch.setattr(sys,'argv',argv)
        return cli.main()
    assert run('--no-clear-cache','--adopt-output','--quiet')==0
    folder=next(p for p in root.iterdir() if p!=old)
    assert owner(folder)['state']=='complete' and snapshot(old)==original
    assert str(folder) in capsys.readouterr().out
    assert (folder/'en.srt').is_file() and (folder/'de.srt').is_file()
    if subtitle_only:
        assert not list(folder.glob('*.mp4'))
    else:
        assert len(str(folder/'short movie.mp4'))>=254
        assert (folder/'translated.mp4').is_file()
        subs=subprocess.check_output(['ffmpeg','-v','error','-i',str(folder/'translated.mp4'),'-map','0:s:0','-f','srt','-'],text=True)
        assert 'Menschliche Bearbeitung' in subs
    assert run('--no-clear-cache')==0 and owner(folder)['state']=='complete'
    assert snapshot(old)==original


def test_actual_segment_stage_records_only_successful_writes(workspace,monkeypatch):
    import wave
    from videotrans.task import _stage_dubbing
    from videotrans.configure.config import settings
    a=media(workspace/'input'/'talk.mp4','red')
    root=workspace/'out';old=root/'talk-mp4';old.mkdir(parents=True)
    (old/'en.srt').write_bytes(EN);(old/'de.srt').write_bytes(DE)
    original=snapshot(old)
    task=start(a,root,'--voice_role','test-voice','--no-clear-cache','--adopt-output')
    assert task.should_dubbing
    monkeypatch.setitem(settings,'save_segment_audio',True)
    monkeypatch.setattr(app_cfg,'line_roles',{})
    cache=workspace/'dubbing-cache';cache.mkdir()
    monkeypatch.setattr(_stage_dubbing,'DUBBING_CACHE',str(cache))
    calls=[]
    def fake_tts(**kwargs):
        for item in kwargs['queue_tts']:
            calls.append(item['filename'])
            with wave.open(item['filename'],'wb') as f:
                f.setnchannels(1);f.setsampwidth(2);f.setframerate(16000);f.writeframes(b'\x00\x00'*3200)
    monkeypatch.setattr(_stage_dubbing,'run_tts',fake_tts)
    task.dubbing()
    folder=Path(task.cfg.target_dir)
    segment=folder/'segment_audio_talk'
    files=list(segment.glob('*.wav'))
    assert len(calls)==len(files)==1
    assert task.cli_generated[segment.name+'/']=='0'*64
    assert task.cli_generated[files[0].relative_to(folder).as_posix()]==hashlib.sha256(files[0].read_bytes()).hexdigest()
    assert snapshot(old)==original
    _finish_output(folder,a,task.cfg.cli_output_id,task.cli_generated,prior=task.cli_prior)
    assert owner(folder)['state']=='complete'


def test_generated_result_missing_before_commit_is_not_complete(tmp_path):
    from types import SimpleNamespace
    from videotrans.task import cli_vtv_output as mod
    src=media(tmp_path/'input'/'talk.mp4','red');root=tmp_path/'out'
    with output_lock(root):
        folder,ident=reserve_output(root,src,'talk-mp4',('en','de'))
        prior=verify_output(folder,src,ident,('en','de'),clear=True)
        task=SimpleNamespace(cfg=SimpleNamespace(cli_output_id=ident,target_dir=str(folder)),
                             cli_prior=prior,cli_generated={})
        p=folder/'talk.mp4';mod.check_task_output(task,p);p.write_bytes(b'generated result');mod.record_task_output(task,p)
        p.unlink()
        before=snapshot(folder)
        with pytest.raises(ValueError,match='untracked'):
            _finish_output(folder,src,ident,task.cli_generated,prior=prior)
        assert snapshot(folder)==before and owner(folder)['state']=='running'


def test_inventory_order_and_type_commitment_is_unambiguous():
    from videotrans.task import cli_vtv_output as mod
    zero='0'*64; one='1'*64
    assert mod._commitment({'a':one,'b/':zero})==mod._commitment({'b/':zero,'a':one})
    assert mod._commitment({'a':one,'b/':zero})!=mod._commitment({'a':one,'b':zero})
    assert mod._commitment({'a':one,'b/':zero})!=mod._commitment({'A':one,'b/':zero})


def test_path_only_rename_refuses_exact_inventory(tmp_path):
    src=media(tmp_path/'input'/'talk.mp4','red');root=tmp_path/'out'
    with output_lock(root):
        folder,ident=completed(root,src)
        (folder/'en.srt').rename(folder/'en renamed.srt')
        before=snapshot(folder)
        with pytest.raises(ValueError,match='unknown, missing or modified'):
            reserve_output(root,src,'talk-mp4',('en','de'),clear=False)
        assert snapshot(folder)==before


@pytest.mark.parametrize('kind',['root','nested'])
def test_duplicate_marker_keys_fail_closed(tmp_path,kind):
    src=media(tmp_path/'input'/'talk.mp4','red');root=tmp_path/'out'
    with output_lock(root):
        folder,ident=completed(root,src)
        marker=folder/MARKER;data=marker.read_text()
        if kind=='root':
            data=data.replace('"version":3','"version":3,"version":3')
        else:
            inv=owner(folder)['inventory']['count']
            data=data.replace(f'"count":{inv}',f'"count":{inv},"count":{inv}')
        marker.write_text(data)
        before=snapshot(folder)
        with pytest.raises(ValueError,match='invalid or stale'):
            reserve_output(root,src,'talk-mp4',('en','de'))
        assert snapshot(folder)==before


def test_inaccessible_nested_entry_cannot_be_skipped(tmp_path,monkeypatch):
    from videotrans.task import cli_vtv_output as mod
    src=media(tmp_path/'input'/'talk.mp4','red');root=tmp_path/'out'
    with output_lock(root):
        folder,ident=reserve_output(root,src,'talk-mp4',('en','de'))
        prior=verify_output(folder,src,ident,('en','de'),clear=True)
        seg=folder/'segment_audio_talk';seg.mkdir()
        f=seg/'0-test.wav';f.write_bytes(b'audio')
        finish_output(folder,src,ident,{seg.name+'/',f.relative_to(folder).as_posix()},prior=prior)
        before=snapshot(folder)
        real=os.scandir
        def denied(path):
            if Path(path)==seg:
                raise PermissionError('simulated inaccessible nested folder')
            return real(path)
        with monkeypatch.context() as m:
            m.setattr(mod.os,'scandir',denied)
            with pytest.raises(PermissionError,match='inaccessible'):
                reserve_output(root,src,'talk-mp4',('en','de'))
        assert snapshot(folder)==before


def test_carried_language_edit_during_different_language_job_refuses(tmp_path):
    from types import SimpleNamespace
    from videotrans.task import cli_vtv_output as mod
    src=media(tmp_path/'input'/'talk.mp4','red'); root=tmp_path/'out'
    with output_lock(root):
        folder,ident=completed(root,src)
        prior=verify_output(folder,src,ident,('en','fr'),clear=False)
        task=SimpleNamespace(cfg=SimpleNamespace(cli_output_id=ident,target_dir=str(folder)),
                             cli_prior=prior,cli_generated={})
        f=folder/'fr.srt';mod.check_task_output(task,f);f.write_bytes(b'french generated');mod.record_task_output(task,f)
        (folder/'de.srt').write_bytes(b'hand edited during french job')
        before=snapshot(folder)
        with pytest.raises(ValueError,match='untracked'):
            _finish_output(folder,src,ident,task.cli_generated,prior=prior)
        assert snapshot(folder)==before and owner(folder)['state']=='running'


def test_missing_running_marker_blocks_next_write(tmp_path):
    from types import SimpleNamespace
    from videotrans.task import cli_vtv_output as mod
    src=media(tmp_path/'input'/'talk.mp4','red');root=tmp_path/'out'
    with output_lock(root):
        folder,ident=completed(root,src)
        prior=verify_output(folder,src,ident,('en','de'),clear=False)
        task=SimpleNamespace(cfg=SimpleNamespace(cli_output_id=ident,target_dir=str(folder)),
                             cli_prior=prior,cli_generated={})
        (folder/MARKER).unlink()
        before=snapshot(folder)
        with pytest.raises(ValueError,match='reservation changed'):
            mod.check_task_output(task,folder/'en.srt')
        assert snapshot(folder)==before


@pytest.mark.parametrize('missing',['file','dir'])
def test_prior_disappearance_during_resume_never_completes(tmp_path,missing):
    from types import SimpleNamespace
    from videotrans.task import cli_vtv_output as mod
    src=media(tmp_path/'input'/'talk.mp4','red');root=tmp_path/'out'
    with output_lock(root):
        folder,ident=reserve_output(root,src,'talk-mp4',('en','de'))
        prior=verify_output(folder,src,ident,('en','de'),clear=True)
        (folder/'en.srt').write_bytes(EN);(folder/'de.srt').write_bytes(DE)
        (folder/'segment_audio_talk').mkdir()
        finish_output(folder,src,ident,{'en.srt','de.srt','segment_audio_talk/'},prior=prior)
        prior=verify_output(folder,src,ident,('en','fr'),clear=False)
        task=SimpleNamespace(cfg=SimpleNamespace(cli_output_id=ident,target_dir=str(folder)),
                             cli_prior=prior,cli_generated={})
        p=folder/'fr.srt';mod.check_task_output(task,p);p.write_bytes(b'generated French');mod.record_task_output(task,p)
        if missing=='file':
            (folder/'de.srt').unlink()
        else:
            (folder/'segment_audio_talk').rmdir()
        before=snapshot(folder)
        with pytest.raises(ValueError,match='untracked'):
            _finish_output(folder,src,ident,task.cli_generated,prior=prior)
        assert snapshot(folder)==before and owner(folder)['state']=='running'
        for clear in (False,True):
            with pytest.raises(ValueError,match='interrupted'):
                reserve_output(root,src,'talk-mp4',('en','fr'),clear=clear)
        assert snapshot(folder)==before


def test_actual_zero_size_previous_subtitle_cleaned_and_rewritten(workspace,monkeypatch,capsys):
    """Real prepare removes exact known zero-byte subtitle, real translate rewrites."""
    from videotrans.task import _stage_prepare,_stage_recogn,_stage_translate
    from videotrans.configure.config import settings
    from videotrans.util.help_srt import get_subtitle_from_srt
    a=workspace/'input folder'/'talk.mp4';a.parent.mkdir()
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=red:s=64x64:r=10:d=1','-f','lavfi','-i','sine=frequency=440:sample_rate=16000:duration=1','-c:v','libx264','-pix_fmt','yuv420p','-c:a','aac','-shortest',str(a)],check=True)
    original_input=a.read_bytes();root=workspace/'custom output'
    with output_lock(root):
        folder,ident=reserve_output(root,a,'talk-mp4',('en','de'))
        prior=verify_output(folder,a,ident,('en','de'),clear=True)
        (folder/'en.srt').write_bytes(EN);(folder/'de.srt').write_bytes(b'')
        # A synthetic successful prior fixture documents its exact zero bytes.
        finish_output(folder,a,ident,{'en.srt','de.srt'},prior=prior)
    empty=folder/'de.srt';observed=[]
    unlink=TransCreate._unlink_size0
    def observe_cleanup(files):
        if str(empty) in files:
            assert empty.is_file() and empty.stat().st_size==0
            unlink(files)
            assert not empty.exists()
            observed.append(True)
        else:
            unlink(files)
    monkeypatch.setattr(TransCreate,'_unlink_size0',staticmethod(observe_cleanup))
    monkeypatch.setattr(config,'init_run',lambda:None);monkeypatch.setattr(config,'defaulelang','en')
    monkeypatch.setattr(cli,'setup_logging',lambda *a,**kw:None);monkeypatch.setattr(gpus,'check_hardware_availability',lambda:None)
    monkeypatch.setattr(clean_life,'safe_quit',lambda:None);monkeypatch.setattr(app_cfg,'queue_novice',{})
    monkeypatch.setattr(_stage_prepare,'run_in_threadpool',lambda fn,*a,**kw:fn(*a,**kw))
    monkeypatch.setattr(_stage_recogn,'run_recogn',lambda **kw:pytest.fail('unexpected ASR provider'))
    def translation(**kw):
        assert not empty.exists()
        for cue in kw['text_list']:cue['text']='Regenerated translation'
        return kw['text_list']
    monkeypatch.setattr(_stage_translate,'run_trans',translation)
    monkeypatch.setitem(settings,'ffmpeg_cmd','');monkeypatch.setitem(settings,'out_video_ext','.mp4')
    monkeypatch.setattr(sys,'argv',['cli.py','--task','vtv','--name',str(a),'--source_language_code','en','--target_language_code','de','--output-dir',str(root),'--subtitle_type','2','--no-clear-cache'])
    assert cli.main()==0
    assert observed==[True]
    assert owner(folder)['state']=='complete'
    assert (folder/'de.srt').stat().st_size>0
    assert a.read_bytes()==original_input
    assert [c['text'] for c in get_subtitle_from_srt(str(folder/'en.srt'))]==['Human edit A']
    out=folder/'talk.mp4';assert out.is_file()
    subs=subprocess.check_output(['ffmpeg','-v','error','-i',str(out),'-map','0:s:0','-f','srt','-'],text=True)
    assert 'Regenerated translation' in subs and str(folder) in capsys.readouterr().out
    with output_lock(root):
        assert reserve_output(root,a,'talk-mp4',('en','de'),clear=False)==(folder,ident)

import copy,os
import json
import re
import shutil
import time
from pathlib import Path

from videotrans.task.cli_vtv_output import check_task_output, record_task_output
from videotrans.configure._paths import DUBBING_CACHE
from videotrans.configure.config import tr, app_cfg, settings, params, logger
from videotrans.configure.excepts import DubbingSrtError, StopTask
from videotrans.tts import run as run_tts, SUPPORT_CLONE, AUDIOCPP_TTS, INDEX_TTS, TTS_MODEL_PARAMS, TTS_STYLE_PARAMS
from videotrans.tts._index_emotion import emotion_cache_suffix, version_cache_suffix
from videotrans.util._ffmpeg_audio import cut_from_audio
from videotrans.util.help_misc import get_md5, vail_file
from videotrans.util.help_srt import get_subtitle_from_srt, delete_punc, delete_ellipsis

# 大于该毫秒 作为有效参考音频，小于则尝试获取对应说话人的缺省参考音频
_MIN_CLONE_DEFAULT_MS=2000

class DubbingMixin:

    def dubbing(self) -> None:
        _st=time.time()
        if self._exit() or self.cfg.app_mode == 'tiqu':
            return
        if self.should_dubbing:
            self.signal(text=tr('kaishipeiyin'))
        self.precent += 3
        self._tts()
        
        if  Path(self.cfg.source_sub).exists():
            logger.debug('配音结束后，移除原始字幕中所有标点')
            subs = get_subtitle_from_srt(self.cfg.source_sub)
            for it in subs:
                if self.cfg.fix_punc==2:
                    it['text']=delete_punc(it['text'])
                it['text']=delete_ellipsis(it['text'])
            self._save_srt_target(subs, self.cfg.source_sub)
        if self.should_dubbing:
            self.signal(text=tr('The dubbing is finished'))
            logger.debug(f'[语音合成阶段结束耗时]:{time.time()-_st}s')

    def _tts(self) -> None:
        if not self.should_dubbing:
            self.signal(text='Skip tts')
            return
        queue_tts = []
        subs = get_subtitle_from_srt(self.cfg.target_sub)
        source_subs = get_subtitle_from_srt(self.cfg.source_sub)
        if len(subs) < 1:
            raise DubbingSrtError(f"SRT file error:{self.cfg.target_sub}")
        source_index = self.match_source_sub(source_subs, subs)
        try:
            rate = int(str(self.cfg.voice_rate).replace('%', ''))
        except (ValueError,TypeError):
            rate = 0

        rate = f"+{rate}%" if rate >= 0 else f"{rate}%"

        line_roles = app_cfg.line_roles
        voice_role = self.cfg.voice_role
        logger.debug(f'{line_roles=}')
        _lang=self.cfg.detect_language.split('-')[0]
        # 渠道配音时使用的模型：Audio.cpp 使用任务指定的模型（主窗口和网页界面会指定），未指定时（如 cli）使用保存的模型
        # 其他在设置中选择模型的渠道不使用任务指定的模型，只使用 params 中保存的模型
        tts_model = self.cfg.tts_model_name
        _model_key = TTS_MODEL_PARAMS.get(self.cfg.tts_type)
        if _model_key and not (self.cfg.tts_type == AUDIOCPP_TTS and tts_model):
            tts_model = params.get(_model_key)
        # 提示词、情绪等设置也会改变配音效果，缓存键需包含渠道配音时读取的这些设置，否则修改后仍会用上之前的配音
        # 没有此类设置的渠道缓存键不变，已有的缓存仍可使用
        _style = ''.join(f"-{params.get(k)}" for k in TTS_STYLE_PARAMS.get(self.cfg.tts_type, []))
        # 启用文本规范化后，中文和英文字幕会先规范化再配音（tts/_base.py _cleantts），实际合成的文本不同，缓存键需包含该设置，否则切换后仍会用上之前的配音
        # 放在最前面，避免与末尾用户填写的提示词混淆。未启用或其他语言时缓存键不变，已有的缓存仍可使用
        _normal = 'normal_text:' if settings.get('normal_text') and str(self.cfg.target_language_code).lower().split('-')[0] in ('zh', 'en') else ''

        # {spk:{ref_wav:"",ref_text:"",interval:(start_ms,end_ms)}}
        speaker_to_ref={}
        # [spk1,spk2,...]
        spk_list=[]
        if voice_role=='clone':
            # clone 模式下首先为每个说话人创建一个缺省参考音频，时长 3-10s
            speaker_to_ref,spk_list=self._assign_ref_forspk(source_subs)
        for i, it in enumerate(subs):
            if it['end_time'] < it['start_time'] or not it['text'].strip():
                continue
            voice = line_roles.get(f'{it["line"]}', voice_role) if line_roles else voice_role
            _line_style = _style
            if self.cfg.tts_type == INDEX_TTS:
                # 未发送情感向量时后缀为空，已有缓存仍然有效
                # 不同版本是不同的模型，缓存键需包含非默认版本（V1、V2.5），默认 V2 的缓存键不变
                try:
                    _line_style += version_cache_suffix(params)
                    _line_style += emotion_cache_suffix(params, voice)
                except ValueError as e:
                    raise StopTask(str(e)) from e
            is_clone = str(voice).strip().lower() == 'clone' and self.cfg.tts_type in SUPPORT_CLONE
            source_i=source_index[i]
            source = source_subs[source_i] if source_i is not None else None
            tmp_dict = {
                "text": it['text'],
                "line": it['line'],
                "start_time": it['start_time'],
                "end_time": it['end_time'],
                "startraw": it['startraw'],
                "endraw": it['endraw'],
                "source_startraw": source['startraw'] if source else it['startraw'],
                "source_endraw": source['endraw'] if source else it['endraw'],
                "ref_text": source['text'] if source else '',
                # 对应的原始字幕，嵌入双语字幕时据此取原文
                "source_index": source_i,
                "role": voice,
                "rate": rate,
                "volume": self.cfg.volume,
                "pitch": self.cfg.pitch,
                "tts_type": self.cfg.tts_type,
                "ref_language": _lang,
            }
            _clone = ''
            if is_clone:
                ref_cue = source if source is not None else it
                start, end = ref_cue['start_time'], ref_cue['end_time']
                ref_interval = (start, end)
                duration = end - start
                tmp_dict['ref_wav'] = str(Path(self.cfg.cache_folder) / f'clone-{i}-{start}-{end}.wav')
                # 短片段优先使用该说话人的缺省参考音频
                if duration <= _MIN_CLONE_DEFAULT_MS:
                    spk = spk_list[source_i] if source_i is not None and source_i < len(spk_list) else None
                    ref = speaker_to_ref.get(spk) if spk else None
                    if ref:
                        logger.debug(f'[字幕{i}] clone 时，对应原始区间时长{duration}ms, 需取说话人 [{spk}] 缺省参考音频: {ref=}')
                        tmp_dict['ref_wav'] = ref['ref_wav']
                        tmp_dict['ref_text'] = ref['ref_text']
                        ref_interval = ref['interval']
                    else:
                        logger.warning(f'当前[字幕{i}]时长{duration}ms，说话人[{spk}]没有缺省参考音频，使用原始参考音频，过短，克隆大概率失败')

                # 同一视频中的相同台词可能使用不同的参考音频，参考区间取自原始字幕
                _clone = json.dumps((self.uuid, ref_interval, tmp_dict['ref_text'], _lang))

            # 同一角色由不同模型配出的声音不同，缓存键需包含渠道所用的模型，否则换模型后仍会用上之前模型的配音
            # 没有模型设置的渠道缓存键不变，已有的缓存仍可使用
            _model = f"-{tts_model}" if tts_model else ''

            _key = get_md5(f"{_normal}{self.cfg.target_language_code}-{it['text']}-{voice}-{rate}-{self.cfg.volume}-{self.cfg.pitch}-{self.cfg.tts_type}-{settings.get('remove_dubb_silence', True)}-{settings.get('remove_dubb_all_silence', True)}-{settings.get('remove_dubb_silence_level', 'default')}-{settings.get('dubbing_normalize',False)}{_model}{_line_style}{_clone}")

            tmp_dict['filename'] = str(Path(self.cfg.cache_folder) / f'{i}-{_key}.wav')
            _dubbing_cache = Path(DUBBING_CACHE) / f'{_key}.wav'
            # 没有匹配的原始字幕时，目标区间裁切只在当前任务中使用
            use_shared_cache = not is_clone or source is not None
            if use_shared_cache and vail_file(_dubbing_cache):
                # 直接使用缓存
                shutil.copy2(_dubbing_cache, tmp_dict['filename'])
            queue_tts.append(tmp_dict)

        self.queue_tts = queue_tts

        if not self.queue_tts or len(self.queue_tts) < 1:
            raise RuntimeError(f'字幕长度为0，无法继续配音')

        if len([it.get("ref_wav") for it in self.queue_tts if it.get("ref_wav")]) > 0:
            self._create_ref_from_vocal()

        run_tts(
            queue_tts=copy.deepcopy(queue_tts),
            language=self.cfg.target_language_code,
            uuid=self.uuid,
            tts_type=self.cfg.tts_type,
            is_cuda=self.cfg.is_cuda,
            model_name=self.cfg.tts_model_name
        )
        outname=None
        if settings.get('save_segment_audio', False):
            outname = self.cfg.target_dir + f'/segment_audio_{self.cfg.noextname}'
            check_task_output(self, outname, directory=True)
            Path(outname).mkdir(parents=True, exist_ok=True)
            record_task_output(self, outname, directory=True)
        for it in self.queue_tts:
            it['text']=delete_ellipsis(it['text'])
            if self.cfg.fix_punc==2:
                it['text']=delete_punc(it['text'])
            if vail_file(it['filename']):
                # 保存缓存
                if not it.get('ref_wav') or it['source_index'] is not None:
                    shutil.copy2(it['filename'],f'{DUBBING_CACHE}/'+Path(it['filename']).name.split('-')[-1])
                if outname:
                    text = re.sub(r'["\'*?\\/|:<>\r\n\t]+', '', it['text'], flags=re.I | re.S)
                    name = f'{outname}/{it["line"]}-{text[:60]}.wav'
                    check_task_output(self, name)
                    shutil.copy2(it['filename'], os.path.normpath(name))
                    record_task_output(self, name)
        
        self._save_srt_target(self.queue_tts, self.cfg.target_sub)

    def _assign_ref_forspk(self,source_subs):
        """
        为每个说话人分配一个缺省参考音频，遍历说话人数据，取该说话人对应的字幕数据，将遇到的第一个时长在 3-10/2-10 之间的片段作为参考音频

        在配音clone时，若对应时长小于 _MIN_CLONE_DEFAULT_MS，则使用该说话人对应的缺省参考音频

        Args:
            source_subs: 原始字幕数据

        Returns:
            {spk:{ref_wav:,ref_text:,interval:}},[spk1,spk2,...]

        """
        spk_file=Path(f'{self.cfg.cache_folder}/speaker.json')
        if not spk_file.exists():
            return {},[]
        spk_to_ref={}
        spk_list=json.loads(spk_file.read_text(encoding="utf-8"))
        vocal = self.cfg.source_wav
        if self.clone_ref and Path(self.clone_ref).exists():
            vocal=self.clone_ref
        # 第一遍取 3s-10s 的，
        # 第二遍对不满足的再选 2-10s
        for j in range(2):
            if j==1 and len(spk_to_ref)==len(set(spk_list)):
                break
            for i,spk in enumerate(spk_list):
                if i>len(source_subs)-1:
                    break
                if spk in spk_to_ref:
                    continue
                sub=source_subs[i]
                duration=sub['end_time']-sub['start_time']
                _ms=3000 if j==0 else 2000
                if  not sub["text"].strip() or duration<_ms or duration>10000:
                    continue
                ref_wav,ref_text=self._cut_spk_ref(vocal,spk,sub)
                if ref_wav:
                    spk_to_ref[spk] = {
                        "ref_wav": ref_wav,
                        "ref_text": ref_text,
                        "interval": (sub['start_time'], sub['end_time']),
                    }

        logger.debug(f'说话人缺省数据:{spk_to_ref=}')
        return spk_to_ref,spk_list

    def _cut_spk_ref(self,vocal,spk,source_sub):
        try:
            # 文件名不使用 spk 值，避免自定义的复杂spk名称
            ref_wav=f'{self.cfg.cache_folder}/spk-default-{source_sub["start_time"]}-{source_sub["end_time"]}.wav'
            logger.debug(f"为说话人 {spk} 裁切参考音频[{(source_sub['end_time']-source_sub['start_time'])/1000}s]：{source_sub['startraw']}->{source_sub['endraw']},text={source_sub['text']}")
            if cut_from_audio(
                audio_file=vocal,
                ss=source_sub['startraw'],
                to=source_sub['endraw'],
                out_file=ref_wav
            ):
                return ref_wav,source_sub["text"]
        except Exception as e:
            logger.exception(f'说话人{spk}裁切参考音频失败:{source_sub=},{e}', exc_info=True)
        return None,None



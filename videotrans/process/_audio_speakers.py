# -*- coding: utf-8 -*-
import traceback, time, json

from videotrans.configure.config import ROOT_DIR, logger, app_cfg
from pathlib import Path
from bisect import bisect_left
from collections import defaultdict
from typing import List, Optional, Sequence,Dict

def _merge_speaker(words, diarizations, default_speaker="spk9999", max_gap_s=0.5):
    """
    将说话人信息合并到字级时间戳中。

    words: list[dict]
        每个元素包含 word / start / end，时间单位是秒。
    diarizations: list[dict]
        每个元素包含 times（毫秒）和 speaker。
    default_speaker: str
        没有匹配到说话人时使用的默认值。
    max_gap_s: float
        空白区间回退到最近说话人的最大距离。

    返回一个新的 words 列表，每个元素增加 speaker 字段。
    """

    # 先把说话人时间从毫秒转换成秒，方便和 words 比较
    diar = []
    for item in diarizations:
        start_ms, end_ms = item["times"]
        diar.append((
            start_ms / 1000.0,
            end_ms / 1000.0,
            item["speaker"]
        ))

    result = []
    idx = 0
    n = len(diar)
    previous = None

    for word in words:
        word_start = word["start"]
        word_end = word["end"]

        # 跳过已经完全结束在当前字开始时间之前的说话人区间
        while idx < n and diar[idx][1] <= word_start:
            if diar[idx][1] - diar[idx][0] >= 0.2 and (
                    previous is None or diar[idx][1] > previous[1]):
                previous = diar[idx]
            idx += 1

        speaker = default_speaker
        overlap = False

        if idx < n:
            spk_start, spk_end, spk_name = diar[idx]

            # 判断字的时间区间和当前说话人区间是否有重叠
            if word_start < word_end:
                overlap = (word_start < spk_end) and (word_end > spk_start)
            else:
                # 边界情况：字时长为 0 时，只判断开始时间是否落在区间内
                overlap = (spk_start <= word_start < spk_end)

            # 如果 spk_start >= word_end，说明当前说话人区间开始得比字结束还晚，
            # 后续字仍可能匹配这个区间，所以这里不移动 idx。

        if overlap:
            speaker = spk_name
        elif n:
            # diarization 常在相邻说话人间留下短空白，取距离最近的说话人，
            # 避免为这些字创建一个不存在的默认说话人。
            nearby = [previous] if previous else []
            next_idx = idx
            while next_idx < n:
                if diar[next_idx][1] - diar[next_idx][0] >= 0.2:
                    nearby.append(diar[next_idx])
                    break
                next_idx += 1
            if nearby:
                nearest = min(
                    nearby,
                    key=lambda x: max(0, word_start - x[1], x[0] - word_end)
                )
                distance = max(0, word_start - nearest[1], nearest[0] - word_end)
                if distance <= max_gap_s:
                    speaker = nearest[2]

        new_word = dict(word)
        new_word["speaker"] = speaker
        result.append(new_word)

    return result


"""

subtitles:List[List[start_ms:int,end_ms:int]]=[[0, 4580], [4580, 7860], [8260, 10520], [10520, 11880], [12200, 13260], [14020, 14140], [14460, 15660], [15660, 19640], [19640, 24040], [24040, 24880], [25100, 28600], [28720, 29260], [29260, 33220], [33220, 36540], [36540, 39460], [39460, 43420], [43420, 46400], [46400, 49420], [49420, 53840], [53840, 56480], [56480, 57020]]

diarizations:List[List[List[start_ms:int,end_ms:int],spk:str]]=[[[30, 41037], 'spk0'], [[30237, 30591], 'spk1'], [[41442, 57405], 'spk2']]

retun output=['spk0', 'spk0', 'spk0', 'spk0', 'spk0', 'spk0', 'spk0', 'spk0', 'spk0', 'spk0', 'spk0', 'spk0', 'spk0', 'spk0', 'spk0', 'spk2', 'spk2', 'spk2', 'spk2', 'spk2', 'spk2']
"""

def _merge_same_speaker(segs, gap_ms):
    """同一说话人的相邻段若间隔 <= gap_ms，则合并为一段"""
    by_spk = defaultdict(list)
    for s, e, spk in segs:
        by_spk[spk].append((s, e))

    out = []
    for spk, lst in by_spk.items():
        lst.sort()
        cs, ce = lst[0]
        for s, e in lst[1:]:
            if s - ce <= gap_ms:
                ce = max(ce, e)
            else:
                out.append((cs, ce, spk))
                cs, ce = s, e
        out.append((cs, ce, spk))
    out.sort()
    return out

# 将说话人插入字级时间戳中
def _insert_spk_to_words(words_file=None,diarizations=None):
    if not words_file or not diarizations or not Path(words_file).exists():
        return False
    try:
        new_words = _merge_speaker(json.loads(Path(words_file).read_text(encoding="utf-8")), diarizations)
        Path(words_file).write_text(json.dumps(new_words,ensure_ascii=False),encoding="utf-8")
        return True
    except Exception as e:
        logger.error(f'说话人识别后重新断句时失败:{e}')
    return False

def _assign_speakers(
    subtitles: Sequence[Sequence[int]],     # [[start_ms, end_ms], ...]，按时间顺序
    diarizations: Sequence,                 # [[[start_ms, end_ms], spk], ...]
    merge_gap_ms: int = 300,                # 同一说话人段间隔小于此值则合并
    min_seg_ms: int = 200,                  # 短于此值的 diar 段视为噪声
    min_cover: float = 0.5,                 # 覆盖率 >= 此值视为证据充分
) -> List[Optional[str]]:
    n = len(subtitles)

    # ---------- 1. 清洗 diarization ----------
    segs = []
    for (s, e), spk in diarizations:
        if e > s:
            segs.append((int(s), int(e), spk))
    segs = [x for x in _merge_same_speaker(segs, merge_gap_ms)
            if x[1] - x[0] >= min_seg_ms]
    if not segs:
        return [None] * n

    starts = [s for s, _, _ in segs]
    max_len = max(e - s for s, e, _ in segs)

    def overlap_by_spk(a, b):
        """计算 [a, b) 与各说话人的重叠时长"""
        ov = defaultdict(int)
        lo = bisect_left(starts, a - max_len)   # 更早开始的段不可能与 [a, b) 重叠
        hi = bisect_left(starts, b)             # 开始晚于 b 的段不可能重叠
        for s, e, spk in segs[lo:hi]:
            o = min(b, e) - max(a, s)
            if o > 0:
                ov[spk] += o
        return ov

    def nearest_spk(a, b):
        """时间距离最近的 diar 段所属说话人"""
        return min(segs, key=lambda x: max(0, a - x[1], x[0] - b))[2]

    # ---------- 2. 初判：重叠最多的说话人 + 覆盖率 ----------
    valid = [False] * n
    spk_of = [None] * n
    cover = [0.0] * n
    for i, (a, b) in enumerate(subtitles):
        if b <= a:
            continue
        valid[i] = True
        ov = overlap_by_spk(a, b)
        if ov:
            spk, o = max(ov.items(), key=lambda kv: kv[1])
            spk_of[i] = spk
            cover[i] = o / (b - a)

    def confident(j):
        """相邻字幕的可信说话人，证据不足则返回 None"""
        if 0 <= j < n and valid[j] and spk_of[j] is not None and cover[j] >= min_cover:
            return spk_of[j]
        return None

    # ---------- 3. 修正：证据不足的句子参考上下文或最近段 ----------
    final = spk_of[:]
    for i, (a, b) in enumerate(subtitles):
        if not valid[i]:
            continue
        if spk_of[i] is not None and cover[i] >= min_cover:
            continue                            # 证据充分，保留
        left, right = confident(i - 1), confident(i + 1)
        if left is not None and left == right:
            final[i] = left                     # 前后一致，跟随上下文
        elif spk_of[i] is None:
            final[i] = nearest_spk(a, b)        # 落在 diar 空白区，取最近段
        # 其余情况：弱重叠且前后不一致，保留重叠最多的说话人
    return final



"""
raw_output=[{'start': seconds:float, 'end': seconds:float, 'speaker': spk\d+},...]
output=[{times:[start_ms,end_ms],speaker:spkxx}]
"""
def _normalize_diarizations(raw_output:List[Dict])->List[Dict]:
    """将原始说话人分离结果标准化为统一格式"""
    output = []
    speaker_list = set()
    for item in raw_output:
        speaker_list.add(item['speaker'])
        output.append({
            'times': [int(item['start'] * 1000), int(item['end'] * 1000)],
            'speaker': item['speaker']
        })
    speaker_list = sorted(list(speaker_list))
    spk_map = {spk: f'spk{i}' for i, spk in enumerate(speaker_list)}
    for d in output:
        d['speaker'] = spk_map.get(d['speaker'], 'spk0')
    logger.debug(f'原始说话人排序后：{speaker_list=}')
    logger.debug(f'映射为新说话人标识：{spk_map=}')
    return output


def nemo3diar_speakers(*, input_file, subtitles_file: str, speak_file: str, **kw):
    _st = time.time()
    logger.debug(f'开始说话人分离:使用 audio.nemotron-3-diarization 模型')
    import requests,json
    try:
        subtitles = json.loads(Path(subtitles_file).read_text(encoding='utf-8',errors="ignore"))
        response = requests.post(
            f"{kw.get('audiocpp_api_endpoint')}/v1/batches/transcriptions",
             files={"file": (Path(input_file).name, open(input_file,"rb"))},
             data={"model": "nemotron-3-diar"},
            stream=True
        )
        if response.status_code!=200:
            return False,response.text
        result=[]
        for chunk in response.iter_lines(decode_unicode=True):
            if "batch.transcription.result" in chunk:
                data = json.loads(chunk.split(": ")[-1])["speaker_turns"]
                for it in data:
                    result.append({
                        "start":it["start_sample"]/16000,
                        "end":it["end_sample"]/16000,
                        "speaker":it["speaker_id"].replace("speaker_","spk")
                    })

        if not result:
            return False, "0 speakers"
        diarizations = _normalize_diarizations(result)

        if not _insert_spk_to_words(kw.get("words_file"),diarizations):
            logger.debug(f'非字词级时间戳，粗略插入说话人')
            diar_list = [[d['times'], d['speaker']] for d in diarizations]
            output = _assign_speakers(subtitles, diar_list)
            if output:
                Path(speak_file).write_text(json.dumps(output), encoding='utf-8')
        else:
            logger.debug(f'字级时间戳重新插入说话人完毕，调用端需重新断句')
        return True, None
    except Exception as e:
        msg = traceback.format_exc()
        logger.exception(f'说话人分离失败{e}:{msg}', exc_info=True)
        return False, f'{e}{msg}'

def cam_speakers(*, input_file, subtitles_file: str, speak_file: str, num_speakers=-1, **kw):
    from modelscope.pipelines import pipeline
    device=kw.get("device_name")
    _st = time.time()
    logger.debug(f'开始说话人分离:使用阿里cam++模型')

    try:
        subtitles = json.loads(Path(subtitles_file).read_text(encoding='utf-8',errors="ignore"))
        ans = pipeline(
            task='speaker-diarization',
            model=f'{ROOT_DIR}/models/speech_campplus_speaker-diarization_common',
            disable_update=True,
            disable_progress_bar=True,
            disable_log=True,
            device=device
        )
        result = ans(input_file, oracle_num=num_speakers, ignore_errors=True) if num_speakers > 1 else ans(input_file,
                                                                                                           ignore_errors=True)
        logger.debug(f'说话人分离原始返回结果:{result=}')
        diarizations = _normalize_diarizations(
            [{'start': it[0], 'end': it[1], 'speaker': f'spk{int(it[2])}'} for it in result['text']]
        )
        if not diarizations:
            return False, "0 speakers"
        if not _insert_spk_to_words(kw.get("words_file"),diarizations):
            diar_list = [[d['times'], d['speaker']] for d in diarizations]
            output = _assign_speakers(subtitles, diar_list)
            if output:
                Path(speak_file).write_text(json.dumps(output), encoding='utf-8')
        else:
            logger.debug(f'字级时间戳重新插入说话人完毕，调用端需重新断句')
        return True, None
    except Exception as e:
        msg = traceback.format_exc()
        logger.exception(f'说话人分离失败{e}:{msg}', exc_info=True)
        return False, f'{e}{msg}'


# pyannote 3.4 依赖 huggingface_hub<1.0，高于会出现 use_auth_token 被废弃改为 token错误，而其他很多模块要求 huggingface_hub>1.0, 因此通过补丁允许 huggingface_hub仍接受 废弃的 use_auth_token
def _hook_hf():
    import os
    if app_cfg.proxy:
        os.environ['HTTPS_PROXY'] = app_cfg.proxy
        os.environ['HTTP_PROXY'] = app_cfg.proxy

    import huggingface_hub.file_download

    # 1. 备份原生的 hf_hub_download 方法
    _original_hf_hub_download = huggingface_hub.file_download.hf_hub_download

    # 2. 定义我们自己的包装（拦截）函数
    def patched_hf_hub_download(*args, **kwargs):
        # 拦截并处理 use_auth_token
        if "use_auth_token" in kwargs:
            # 取出 use_auth_token 并从 kwargs 中删除
            auth_token = kwargs.pop("use_auth_token")

            # 将其赋值给新版 hf_hub_download 认的 'token' 参数
            if "token" not in kwargs:
                kwargs["token"] = auth_token

        # 调用并返回原本的下载逻辑
        return _original_hf_hub_download(*args, **kwargs)

    # 3. 替换 huggingface_hub 中的方法为我们的包装函数
    huggingface_hub.hf_hub_download = patched_hf_hub_download
    huggingface_hub.file_download.hf_hub_download = patched_hf_hub_download


def pyannote_speakers(*, input_file, subtitles_file: str, speak_file: str, num_speakers=-1,**kw):
    _hook_hf()
    import torch, pyannote.audio, torchaudio
    torch.serialization.add_safe_globals([
        torch.torch_version.TorchVersion,
        pyannote.audio.core.task.Specifications,
        pyannote.audio.core.task.Problem,
        pyannote.audio.core.task.Resolution
    ])
    from pyannote.audio import Pipeline

    def _get_diariz():
        pipeline = Pipeline.from_pretrained(f"{ROOT_DIR}/models/models--pyannote--speaker-diarization-3.1/config.yaml")
        device=kw.get('device_name')
        pipeline.to(torch.device(device))

        waveform, sample_rate = torchaudio.load(input_file)
        if num_speakers > 0:
            diarization = pipeline({"waveform": waveform, "sample_rate": sample_rate}, num_speakers=num_speakers)
        else:
            diarization = pipeline({"waveform": waveform, "sample_rate": sample_rate})

        raw_output = []
        for turn, _, speaker in diarization.itertracks(yield_label=True):
            speaker = speaker.replace('SPEAKER_', '')
            raw_output.append({'start': turn.start, 'end': turn.end, 'speaker': f'spk{speaker}'})
        return _normalize_diarizations(raw_output)

    try:
        _st = time.time()
        logger.debug(f'开始说话人分离,使用 pyannote/speaker-diarization-3.1 模型')
        subtitles = json.loads(Path(subtitles_file).read_text(encoding='utf-8',errors="ignore"))
        diarizations = _get_diariz()
        if not diarizations:
            return False, "0 speakers"
        if not _insert_spk_to_words(kw.get("words_file"),diarizations):
            diar_list = [[d['times'], d['speaker']] for d in diarizations]
            output = _assign_speakers(subtitles, diar_list)
            if output:
                Path(speak_file).write_text(json.dumps(output), encoding='utf-8')
        else:
            logger.debug(f'字级时间戳重新插入说话人完毕，调用端需重新断句')
        return True, None
    except Exception as e:
        msg = traceback.format_exc()
        logger.exception(f'说话人分离出错{e}:{msg}', exc_info=True)
        return False, f'{e}{msg}'


def built_speakers(*, input_file, subtitles_file: str, speak_file: str, num_speakers=-1, language="zh", **kw):
    import librosa
    import soundfile as sf

    def resample_audio(audio, sample_rate, target_sample_rate):
        if sample_rate != target_sample_rate:
            audio = librosa.resample(audio, orig_sr=sample_rate, target_sr=target_sample_rate)
            return audio, target_sample_rate
        return audio, sample_rate

    def init_speaker_diarization(language, num_speakers=-1):
        import sherpa_onnx
        segmentation_model = f"{ROOT_DIR}/models/onnx/seg_model.onnx"
        embedding_extractor_model = (
            f"{ROOT_DIR}/models/onnx/3dspeaker_speech_eres2net_large_sv_zh-cn_3dspeaker_16k.onnx" if language == 'zh' else f"{ROOT_DIR}/models/onnx/nemo_en_titanet_small.onnx"
        )
        if not Path(embedding_extractor_model).exists():
            raise RuntimeError('Not found speaker_diarization model')

        _cf = sherpa_onnx.OfflineSpeakerDiarizationConfig(
            segmentation=sherpa_onnx.OfflineSpeakerSegmentationModelConfig(
                pyannote=sherpa_onnx.OfflineSpeakerSegmentationPyannoteModelConfig(
                    model=segmentation_model
                ),
            ),
            embedding=sherpa_onnx.SpeakerEmbeddingExtractorConfig(
                model=embedding_extractor_model
            ),
            clustering=sherpa_onnx.FastClusteringConfig(
                num_clusters=num_speakers, threshold=0.5
            ),
            min_duration_on=0.3,
            min_duration_off=0.5,
        )
        if not _cf.validate():
            raise RuntimeError(
                "Please check your config and make sure all required files exist"
            )

        return sherpa_onnx.OfflineSpeakerDiarization(_cf)

    def _progress_callback(num_processed_chunk: int, num_total_chunks: int) -> int:
        return int(num_processed_chunk / num_total_chunks * 100 if num_total_chunks > 0 else 0)

    def _get_diariz():
        audio, sample_rate = sf.read(input_file, dtype="float32", always_2d=True)
        audio = audio[:, 0]

        sd = init_speaker_diarization(language, num_speakers)

        target_sample_rate = sd.sample_rate
        audio, sample_rate = resample_audio(audio, sample_rate, target_sample_rate)

        if sample_rate != sd.sample_rate:
            raise RuntimeError(
                f"Expected samples rate: {sd.sample_rate}, given: {sample_rate}"
            )

        show_progress = True

        if show_progress:
            result = sd.process(audio, callback=_progress_callback).sort_by_start_time()
        else:
            result = sd.process(audio).sort_by_start_time()

        raw_output = []
        for r in result:
            raw_output.append({'start': r.start, 'end': r.end, 'speaker': f'spk{r.speaker}'})
        return _normalize_diarizations(raw_output)

    try:
        _st = time.time()
        logger.debug(f'开始说话人分离,使用内置模型 {language=},{num_speakers=}')
        subtitles = json.loads(Path(subtitles_file).read_text(encoding='utf-8',errors="ignore"))
        diarizations = _get_diariz()
        if not diarizations:
            return False, "0 speakers"
        if not _insert_spk_to_words(kw.get("words_file"),diarizations):
            diar_list = [[d['times'], d['speaker']] for d in diarizations]
            output = _assign_speakers(subtitles, diar_list)
            if output:
                Path(speak_file).write_text(json.dumps(output), encoding='utf-8')
        else:
            logger.debug(f'字级时间戳重新插入说话人完毕，调用端需重新断句')
        return True, None
    except Exception as e:
        msg = traceback.format_exc()
        logger.exception(f'分离说话人失败:{e}', exc_info=True)
        return False, f'{e}{msg}'

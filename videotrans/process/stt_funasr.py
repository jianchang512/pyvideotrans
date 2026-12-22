# 语音识别，新进程执行
# 返回元组
# 失败：第一个值为False，则为失败，第二个值存储失败原因
# 成功，第一个值存在需要的返回值，不需要时返回True，第二个值为None
import json, traceback
from pathlib import Path
from videotrans.configure.config import logger, ROOT_DIR,tr


def funasr_mlt(
        cut_audio_list=None,
        detect_language=None,
        model_name=None,
        logs_file=None,
        hotword=None,
        **kw
):
    from funasr import AutoModel
    from videotrans.process._stt_utils import _write_log, _remove_unwanted_characters
    from modelscope.pipelines import pipeline
    from modelscope.utils.constant import Tasks

    device=kw.get("device_name")

    msg = f'Load {model_name} running on {device}'
    _write_log(logs_file, json.dumps({"type": "logs", "text": msg}))
    logger.debug(f'阿里FunASR渠道 {msg}')

    try:
        if cut_audio_list and isinstance(cut_audio_list, str):
            cut_audio_list = [item for item in
                                             json.loads(Path(cut_audio_list).read_text(encoding='utf-8',errors="ignore"))]

        raws = cut_audio_list
        if model_name == 'iic/SenseVoiceSmall':
            model = pipeline(
                task=Tasks.auto_speech_recognition,
                model=f'{ROOT_DIR}/models/SenseVoiceSmall',
                disable_update=True,
                disable_progress_bar=True,
                disable_log=True,
                device=device,
            )
            res = model([it['filename'] for it in cut_audio_list], batch_size=4, disable_pbar=True,hotword=hotword.replace(',',' '))
        else:
            model = AutoModel(
                model=f'{ROOT_DIR}/models/'+model_name.split('/')[-1],
                punc_model=f'{ROOT_DIR}/models/punc_ct-transformer_zh-cn-common-vocab272727-pytorch',
                device=device,
                disable_update=True,
                disable_progress_bar=True,
                disable_log=True,
                trust_remote_code=True,
                #remote_code=f"{ROOT_DIR}/videotrans/codes/model.py",
                hub='ms',
            )

            # vad
            msg = f"{model_name} starting..."
            _write_log(logs_file, json.dumps({"type": "logs", "text": f'{msg}'}))
            num = 0

            def _show_process(ex, dx):
                nonlocal num
                num += 1
                _write_log(logs_file, json.dumps({"type": "logs", "text": f'STT {num}/{ex} {dx}'}))

            res = model.generate(
                input=[it['filename'] for it in raws],
                language=detect_language.split('-')[0] if detect_language else 'zh',  # "zh", "en", "yue", "ja", "ko", "nospeech"
                use_itn=True,
                # batch_size=4,
                progress_callback=_show_process,
                disable_pbar=True,
                hotwords=hotword.split(',') if hotword else []
            )
        for i, it in enumerate(res):
            text = _remove_unwanted_characters(it['text'])
            raws[i]['text'] = text
            _write_log(logs_file, json.dumps({"type": "subtitles", "text": f'[{i}] {text}\n'}))

        if not raws:
            return False,tr("No speech was detected")
        Path(kw.get("out_json")).write_text(json.dumps(raws,ensure_ascii=False),encoding="utf-8")
        return True, None
    except Exception as e:
        msg = traceback.format_exc()
        return False, f'{e}:{msg}'

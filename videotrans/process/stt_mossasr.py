# 语音识别，新进程执行
# 返回元组
# 失败：第一个值为False，则为失败，第二个值存储失败原因
# 成功，第一个值存在需要的返回值，不需要时返回True，第二个值为None
import json, traceback
from pathlib import Path
from videotrans.configure.config import logger,tr
from videotrans.process._stt_utils import _write_log


def mosstrans_asr(
        cut_audio_list=None,
        logs_file=None,
        audio_file=None,
        local_dir=None,
        cache_folder=None,
        hotword=None,
        **kw
):
    from videotrans.util._srt_parse import  ms_to_time_string
    from transformers import AutoModelForCausalLM, AutoProcessor

    from videotrans.moss_transcribe_diarize import parse_transcript
    from videotrans.moss_transcribe_diarize.inference_utils import (
        build_transcription_messages,
        generate_transcription
    )

    model = AutoModelForCausalLM.from_pretrained(
        local_dir,
        trust_remote_code=True,
        dtype="auto",
        device_map=kw.get("device_name"),
    )
    model.eval()
    processor = AutoProcessor.from_pretrained(local_dir, trust_remote_code=True)

    msg = f'running on {model.device}'
    _write_log(logs_file, json.dumps({"type": "logs", "text": msg}))

    logger.debug(f'Moss-Diarize 渠道使用模型: {local_dir},{msg}')
    try:
        prompt = "请将音频转写为文本，每一段需以起始时间戳和说话人编号（[S01]、[S02]、[S03]…）开头，正文为对应的语音内容，并在段末标注结束时间戳，以清晰标明该段语音范围。"
        if hotword:
            prompt += f'热词提示：{hotword}'

        raws = []
        if cut_audio_list:
            # 是文件名，获取列表
            cut_audio_list = [item for item in
                              json.loads(Path(cut_audio_list).read_text(encoding='utf-8',errors="ignore"))]
            raws = cut_audio_list
            for i, it in enumerate(raws):
                _write_log(logs_file, json.dumps({"type": "logs", "text": f'Moss-Diarize {i}/{len(raws)} \n'}))
                messages = build_transcription_messages(it['filename'], prompt=prompt)
                result = generate_transcription(
                    model,
                    processor,
                    messages,
                    max_new_tokens=4096,
                    do_sample=False,
                    device=model.device,
                    dtype=model.dtype,
                )
                segments = parse_transcript(result["text"])
                it['text'] = ' '.join(s.text for s in segments) if segments else result["text"].strip()
                _write_log(logs_file, json.dumps({"type": "subtitles", "text": f'[{i}] {it["text"]}\n'}))
        else:
            # 不存在，则完整读取
            messages = build_transcription_messages(audio_file, prompt=prompt)
            result = generate_transcription(
                model,
                processor,
                messages,
                max_new_tokens=4096,
                do_sample=False,
                device=model.device,
                dtype=model.dtype,
            )
            spks = []
            for i, segment in enumerate(parse_transcript(result["text"])):
                tmp = {
                    "line": i + 1,
                    "text": segment.text,
                    "start_time": int(float(segment.start) * 1000),
                    "end_time": int(float(segment.end) * 1000),
                }
                spks.append(segment.speaker.replace('S', 'spk'))

                tmp['startraw'] = ms_to_time_string(ms=tmp['start_time'])
                tmp['endraw'] = ms_to_time_string(ms=tmp['end_time'])
                tmp['time'] = f"{tmp['startraw']} --> {tmp['endraw']}"
                raws.append(tmp)
                _write_log(logs_file, json.dumps({"type": "subtitles", "text": f'[{i}] {tmp["text"]}\n'}))
            if spks:
                Path(f'{cache_folder}/speaker.json').write_text(json.dumps(spks), encoding='utf-8')
        if not raws:
            return False, tr("No speech was detected")
        Path(kw.get("out_json")).write_text(json.dumps(raws, ensure_ascii=False), encoding="utf-8")
        return True, None
    except Exception as e:
        msg = traceback.format_exc()
        return False, f'{e}:{msg}'

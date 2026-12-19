# 语音识别，新进程执行
# 返回元组
# 失败：第一个值为False，则为失败，第二个值存储失败原因
# 成功，第一个值存在需要的返回值，不需要时返回True，第二个值为None
import re, json, traceback
from pathlib import Path
from videotrans.configure.config import logger,tr


def glmasr_asr(
        cut_audio_list=None,
        logs_file=None,
        local_dir=None,
        **kw
):
    quant=None
    from transformers import AutoProcessor, GlmAsrForConditionalGeneration
    from videotrans.process._stt_utils import _write_log

    processor = AutoProcessor.from_pretrained(local_dir)

    model = GlmAsrForConditionalGeneration.from_pretrained(
        local_dir,
        device_map=kw.get("device_name"),
        quantization_config=quant,
        dtype='auto'
    )
    msg = f'running on {model.device}'
    _write_log(logs_file, json.dumps({"type": "logs", "text": msg}))
    logger.debug(f'huggingface_asr 渠道使用模型: {local_dir}, {msg}')
    try:
        if cut_audio_list and isinstance(cut_audio_list, str):
            cut_audio_list = [item for item in
                                             json.loads(Path(cut_audio_list).read_text(encoding='utf-8',errors="ignore"))]
        raws = cut_audio_list
        conversation = []
        for it in cut_audio_list:
            conversation.append(
                [
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "audio",
                                "url": it['filename'],
                            },
                            {"type": "text", "text": "Please transcribe this audio into text"},
                        ],
                    },
                ]
            )

        inputs = processor.apply_chat_template(
            conversation, tokenize=True, add_generation_prompt=True, return_dict=True
        ).to(model.device, dtype=model.dtype)

        _write_log(logs_file, json.dumps({"type": "logs", "text": 'Zai-asr generate text...'}))
        outputs = model.generate(**inputs, do_sample=False, max_new_tokens=500)
        decoded_outputs = processor.batch_decode(
            outputs[:, inputs.input_ids.shape[1]:], skip_special_tokens=True
        )

        total = len(raws)

        for i, (it, text) in enumerate(zip(raws, decoded_outputs)):
            _write_log(logs_file, json.dumps({"type": "logs", "text": f"Subtitles {i + 1}/{total}..."}))
            if text:
                # 清理特殊标记
                cleaned_text = re.sub(r'<unk>|</unk>', '', text).strip()
                raws[i]['text'] = cleaned_text
                _write_log(logs_file, json.dumps({"type": "subtitles", "text": f'[{i}] {cleaned_text}\n'}))
        if not raws:
            return False, tr("No speech was detected")
        Path(kw.get("out_json")).write_text(json.dumps(raws, ensure_ascii=False), encoding="utf-8")
        return True, None
    except Exception as e:
        msg = traceback.format_exc()
        return False, f'{e}:{msg}'

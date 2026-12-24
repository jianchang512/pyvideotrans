import json, re
from videotrans.task.taskcfg import SrtItem
from typing import List, Dict, Any
from pathlib import Path
from ._utils import _write_log

no_space_langs = {'zh', "zh-cn", "zh-tw", 'ja', 'th', 'yue', 'ko', 'km'}
# 强标点
end_punc = set('.?!。？！\n')
# 弱标点
comma_punc = set(',;:，；：、')
# 作为模型原始断句每句末尾的标记，视同弱标点
origin_end = '▁'
comma_punc.add(origin_end)


def _continues_number(prev_word: str, word: str) -> bool:
    return bool(
        re.match(r'.*?\d\.?$', prev_word.strip())
        and re.match(r'^\.?\d', word.strip())
    )


# --- 辅助函数：将毫秒转换为 SRT 标准时间格式 HH:MM:SS,mmm ---
def format_srt_time(ms_time):
    ms_time = int(ms_time)
    seconds, milliseconds = divmod(ms_time, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{milliseconds:03d}"


def _remove_unwanted_characters(text: str) -> str:
    # 保留中文、日文、韩文、英文、数字和常见符号，去除其他字符
    allowed_characters = re.compile(r'<\|\w+\|>')
    return re.sub(allowed_characters, '', text)


def _has_punc(text, punc_set):
    if not text:
        return False
    return text[-1] in punc_set or text.strip()[-1] in punc_set


def _build_text(chunk_words, use_space=False):
    # 预先移除空格
    chunk_words = [it.strip() for it in chunk_words]
    if use_space:
        text_str = " ".join(chunk_words)
        # 修复字母语言由于空格连接导致的标点前导空格问题 (如 "Hello , world" -> "Hello, world")
        text_str = re.sub(r'\s+([.,?!:;])', r'\1', text_str)
    else:
        text_str = "".join(chunk_words)
    return text_str.strip()


# 将数据整理为 word 列表
def _get_words(texts):
    all_words = []
    for seg_idx, segment in enumerate(texts):
        _t = [w for w in segment['words'] if w and w.get('word', '').strip()]
        if not _t and segment['text'].strip():
            _t = [{
                'word': segment['text'],
                'start': segment.get('start', 0),
                'end': segment.get('end', 0)
            }]
        if _t and _t[-1] and 'word' in _t[-1]:
            _t[-1]['word'] += origin_end
            all_words.extend(_t)
    return all_words


# 不存在word数据
def _nowords(texts):
    srt_output = []
    for idx, seg in enumerate(texts):
        if not seg['text'].strip(): continue

        start_ms = int(float(seg.get('start', 0)) * 1000)
        end_ms = int(float(seg.get('end', 0)) * 1000)

        start_raw = format_srt_time(start_ms)
        end_raw = format_srt_time(end_ms)

        srt_output.append(SrtItem(**{
            "line": len(srt_output) + 1,
            "text": seg['text'].strip(),
            "start_time": start_ms,
            "end_time": end_ms,
            "startraw": start_raw,
            "endraw": end_raw,
            "time": f"{start_raw} --> {end_raw}"
        }))
    return srt_output


# 几个 resegment 函数极度相似，分别用于不同用途，为保持简单易理解，大量重复冗余

"""
针对二次识别后 whisper 返回的字级时间戳
texts=[
{
    "text": 句子,
    "start": 开始秒,
    "end": 结束秒,
    "words": [{'word': 单词或单个字, 'start': 开始秒, 'end': 结束秒}...]
},
....
max_speech_ms=允许的最长时长ms
min_speech_ms=最短时长ms
language=语言代码，zh,ja,en等
"""
def resegment2(*,texts: List[Dict[str, Any]], language: str, max_speech_ms: int, min_speech_ms: int, logs_file=None) ->List[Any]:
    if not texts:
        return []
    _write_log(logs_file, json.dumps({"type": "logs", "text": f'Secondary Resegment:start'}))
    all_words = _get_words(texts)
    for w in all_words:
        w['start_ms'] = round(float(w['start'])*1000)
        w['end_ms'] = max(w['start_ms'], round(float(w['end'])*1000))
    if not all_words: return []

    use_space = language.lower() not in no_space_langs
    _comma_punc = set(list(comma_punc))
    if not use_space:
        _comma_punc.add(" ")

    raw_chunks = []
    cur_chunk = []

    for i, word in enumerate(all_words):
        if not word['word'].strip(): continue
        if not cur_chunk:
            cur_chunk.append(word)
            continue

        prev_word = cur_chunk[-1]

        # 停顿与时长计算 (ms)
        gap_ms = max(0, word['start_ms'] - prev_word['end_ms'])
        cur_start = cur_chunk[0]['start_ms']
        cur_duration = prev_word['end_ms'] - cur_start
        new_duration = word['end_ms'] - cur_start

        # 标点判定
        prev_text = prev_word['word'].rstrip()
        has_end_punc = any(prev_text.endswith(p) for p in end_punc)
        has_comma_punc = any(prev_text.endswith(p) for p in _comma_punc)

        split = False

        # 超过最大允许时长，强制在此切分
        forced_split = new_duration >= max_speech_ms
        if forced_split or gap_ms >= 100:
            split = True
        # 按标点
        elif has_end_punc or has_comma_punc:
            split = True

        # 数字间的短停顿可视为同一个数字，长停顿保留断句。
        if split and not forced_split and gap_ms < 1500 and _continues_number(prev_text, word['word']):
            split = False

        if split:
            raw_chunks.append(cur_chunk)
            cur_chunk = [word]
        else:
            cur_chunk.append(word)

    if cur_chunk:
        raw_chunks.append(cur_chunk)

    srt_output = []
    for idx, chunk in enumerate(raw_chunks):
        text = _build_text([word['word'] for word in chunk],use_space).replace(origin_end,' ').strip()
        if not text.strip():continue
        start_ms = int(chunk[0]['start_ms'])
        end_ms = int(chunk[-1]['end_ms'])
        start_raw = format_srt_time(start_ms)
        end_raw = format_srt_time(end_ms)
        srt_output.append({
            "line": idx + 1,
            "text": text,
            "start_time": start_ms,
            "end_time": end_ms,
            "startraw": start_raw,
            "endraw": end_raw,
            "time": f"{start_raw} --> {end_raw}"
        })
    return srt_output


# 针对模型返回的字级时间戳数据，根据静音和标点重新断句 no_resegment: 如果存在不重新断句 no_resegment.txt ,则直接返回模型切分好的句子
"""
用于克隆语音，严格限制最短时长>=min_speech_ms，减少克隆出错
最长可能句子: max_speech_ms  + min_speech_ms
"""
def resegment_for_clone(*, texts, language='en', max_speech_ms=6000, min_speech_ms=3000, logs_file=None,
                        no_resegment=False, words_file=None) -> List:
    if not texts: return []
    _write_log(logs_file, json.dumps({"type": "logs", "text": f'Resegment:start'}))
    all_words = _get_words(texts)
    if words_file:
        Path(words_file).write_text(json.dumps(all_words, indent=4, ensure_ascii=False))
    # 某些特殊情况下，whisper返回数据中存在 text 但 words 为空，即不存在字级时间戳
    if not all_words or no_resegment:
        return _nowords(texts)

    # 最长可能句子: max_speech_ms  + min_speech_ms
    # 最短句子: min_speech_ms
    # 极限长句可能达到:  max_speech_ms + 2000  + min_speech_ms(末尾不足时并入前面字幕)
    # 超过 max_speech_ms + _rc ，强制分割
    _rc = min(int(max_speech_ms * 0.3), 2000)
    # 东方中日韩等语言通常无需空格，其他字母系语言需空格
    use_space = language.lower() not in no_space_langs
    _comma_punc = set(list(comma_punc))
    # 中日韩等将空格作为弱标点
    if not use_space:
        _comma_punc.add(" ")

    final_segments = []
    srt_output = []
    current_chunk = []
    chunk_start_ms = None
    prev_word_end_ms = None
    prev_word_text = ""
    _mid_duration = (max_speech_ms + _rc) // 2

    _len = len(all_words)
    for w_idx, w in enumerate(all_words):
        _c_percent = w_idx / _len
        _write_log(logs_file, json.dumps({"type": "logs", "text": f'Resegment:{_c_percent:.2f}%'}))
        w_text = w.get('word', '')
        if not w_text.strip():
            continue

        w_start_ms = float(w.get('start', 0)) * 1000
        w_end_ms = float(w.get('end', 0)) * 1000

        if chunk_start_ms is None:
            chunk_start_ms = w_start_ms

        # 预测：如果把当前词加入，当前子句的时长会是多少？
        future_duration = w_end_ms - chunk_start_ms

        # --- 判定是否需要切断 ---
        should_split = False
        pause_ms = w_start_ms - prev_word_end_ms if prev_word_end_ms is not None else 0

        # 距离前面间隙大于等于 2000ms 时，无视其他规则强制断句
        if pause_ms >= 2000:
            should_split = True
        # 强制切断：如果不切，加上这个词就会直接超时 (确保绝对 <= max_speech_ms)
        elif future_duration >= (max_speech_ms + _rc) and len(current_chunk) > 0:
            should_split = True if not _has_punc(w_text, end_punc | _comma_punc) else False
        else:
            # 弹性切断：在不超时的前提下，寻找标点或明显的语音停顿
            current_duration = prev_word_end_ms - chunk_start_ms if prev_word_end_ms else 0

            if pause_ms > 0 and current_duration >= min_speech_ms:
                # 遇到强标点结束
                if _has_punc(prev_word_text, end_punc):
                    should_split = True
                # 遇到明显的长静音停顿 (>= 400ms)
                elif pause_ms >= 400:
                    should_split = True
                # 遇到短停顿 (>= 100ms) 且伴随逗号等弱标点
                elif _has_punc(prev_word_text, _comma_punc) and pause_ms >= 100:
                    should_split = True
                # 为了防止有些长句既没标点也没大停顿，如果时长已经过半，遇到标点， 也切
                elif current_duration >= _mid_duration and _has_punc(prev_word_text, _comma_punc):
                    should_split = True
                # 当前时长已大于最大的 0.9
                elif current_duration > max_speech_ms * 0.9:
                    should_split = True

            # 仍未找到断句，再次弱化判断，可能 pause_ms 是0，但存在标点，也切
            if not should_split and current_duration >= min_speech_ms and _has_punc(prev_word_text,
                                                                                    end_punc | _comma_punc):
                should_split = True
            # 上个结尾是小数或数字，当前开头是数字，不断句
            if should_split and _continues_number(prev_word_text, w_text):
                should_split = False
        if should_split:
            # 结算当前子句
            _tmp = {
                'text': _build_text(current_chunk, use_space),
                'start': chunk_start_ms,
                'end': prev_word_end_ms
            }
            final_segments.append(_tmp)
            # 将当前词作为下一个新子句的开头
            current_chunk = [w_text]
            chunk_start_ms = w_start_ms
        else:
            # 不切断，把词吸纳进当前子句
            current_chunk.append(w_text)

        prev_word_end_ms = w_end_ms
        prev_word_text = w_text

    # 最后剩余
    if current_chunk:
        # 距离前一字幕间隙大于等于 2000ms 时，短字幕也不合并
        if (final_segments and prev_word_end_ms - chunk_start_ms < min_speech_ms
                and chunk_start_ms - final_segments[-1]['end'] < 2000):
            final_segments[-1]['text'] += (" " if use_space else '') + _build_text(current_chunk, use_space)
            final_segments[-1]['end'] = prev_word_end_ms
        else:
            final_segments.append({
                'text': _build_text(current_chunk, use_space),
                'start': chunk_start_ms,
                'end': prev_word_end_ms
            })

    _merged = []
    _len = len(final_segments)
    for idx, seg in enumerate(final_segments):
        # 第一个直接 append 或 当前大于最小，直接 append
        if not _merged or seg['end'] - seg['start'] >= min_speech_ms:
            _merged.append(seg)
            continue

        # _merged的最后一个超长时，并且当前不是final_segments最后一个时，直接插入
        if _merged[-1]['end'] - _merged[-1]['start'] >= max_speech_ms and idx < _len - 1:
            _merged.append(seg)
            continue

        # 距离前一字幕间隙大于等于 2000ms 时，短字幕也不合并
        if seg['start'] - _merged[-1]['end'] >= 2000:
            _merged.append(seg)
            continue

        # 其他情况合并进前面
        _merged[-1]['text'] += (' ' if use_space else '') + seg['text']
        _merged[-1]['end'] = seg['end']

    for idx, seg in enumerate(_merged):
        text = seg['text'].replace(origin_end, ' ')
        if not text.strip(): continue

        start_ms = int(seg['start'])
        end_ms = int(seg['end'])
        start_raw = format_srt_time(start_ms)
        end_raw = format_srt_time(end_ms)
        print(f'regsegment:{(end_ms - start_ms) / 1000.0}s')
        srt_output.append({
            "line": idx + 1,
            "text": text,
            "start_time": start_ms,
            "end_time": end_ms,
            "startraw": start_raw,
            "endraw": end_raw,
            "time": f"{start_raw} --> {end_raw}"
        })
    _write_log(logs_file, json.dumps({"type": "logs", "text": f'Resegment:ended'}))
    return srt_output


# 不用于克隆，不严格遵循最短时长，允许 min_speech_ms/2 的字幕，与前一字幕间隙大于等于 2000ms 时可更短
# 最长可能句子: max_speech_ms  + min_speech_ms
# words_file: 保留字级时间戳数据，用于单视频模式+说话人分离时重新断句
def resegment(*, texts, language='en', max_speech_ms=6000, min_speech_ms=3000, logs_file=None, no_resegment=False,
              words_file=None) -> List:
    if not texts: return []
    _write_log(logs_file, json.dumps({"type": "logs", "text": f'Resegment:start'}))
    all_words = _get_words(texts)
    if words_file:
        Path(words_file).write_text(json.dumps(all_words, indent=4, ensure_ascii=False))
    # 某些特殊情况下，whisper返回数据中存在 text 但 words 为空，即不存在字级时间戳
    if not all_words or no_resegment:
        return _nowords(texts)

    # 最长可能句子: max_speech_ms  + min_speech_ms
    # 最短句子: min_speech_ms
    # 超过 max_speech_ms + _rc ，强制分割
    _rc = min(int(max_speech_ms * 0.3), 2000)
    # 东方中日韩等语言通常无需空格，其他字母系语言需空格
    use_space = language.lower() not in no_space_langs
    _comma_punc = set(list(comma_punc))
    # 中日韩等将空格作为弱标点
    if not use_space:
        _comma_punc.add(" ")

    srt_output = []
    final_segments = []
    current_chunk = []
    chunk_start_ms = None
    prev_word_end_ms = None
    prev_word_text = ""
    _mid_duration = (max_speech_ms + _rc) // 2
    _len = len(all_words)

    for w_idx, w in enumerate(all_words):
        _c_percent = w_idx / _len
        _write_log(logs_file, json.dumps({"type": "logs", "text": f'Resegment:{_c_percent:.2f}%'}))
        w_text = w.get('word', '')
        if not w_text.strip():
            continue

        w_start_ms = float(w.get('start', 0)) * 1000
        w_end_ms = float(w.get('end', 0)) * 1000

        if chunk_start_ms is None:
            chunk_start_ms = w_start_ms

        # 预测：如果把当前词加入，当前子句的时长会是多少？
        future_duration = w_end_ms - chunk_start_ms

        # --- 判定是否需要切断 ---
        should_split = False
        pause_ms = w_start_ms - prev_word_end_ms if prev_word_end_ms is not None else 0

        if pause_ms >= 2000:
            # 距离前面间隙大于等于 2000ms 时，无视其他规则强制断句
            should_split = True
        elif future_duration >= (max_speech_ms + _rc) and len(current_chunk) > 0:
            # 强制切断：如果不切，加上这个词就会直接超时 (确保绝对 <= max_speech_ms)
            should_split = True if not _has_punc(w_text, end_punc | _comma_punc) else False
        else:
            # 弹性切断：在不超时的前提下，寻找标点或明显的语音停顿
            current_duration = prev_word_end_ms - chunk_start_ms if prev_word_end_ms else 0

            if pause_ms > 0:
                # 遇到强标点结束
                if _has_punc(prev_word_text, end_punc):
                    should_split = True
                # 遇到明显的长静音停顿 (>= 400ms)
                elif pause_ms >= 400:
                    should_split = True
                # 遇到短停顿 (>= 100ms) 且伴随逗号等弱标点
                elif _has_punc(prev_word_text, _comma_punc) and pause_ms >= 100:
                    should_split = True
                # 为了防止有些长句既没标点也没大停顿，如果时长已经过半，遇到标点， 也切
                elif current_duration >= _mid_duration and _has_punc(prev_word_text, _comma_punc):
                    should_split = True

            # 仍未找到断句，再次弱化判断，可能 pause_ms 是0，但存在标点，也切
            if not should_split and current_duration >= min_speech_ms and _has_punc(prev_word_text,
                                                                                    end_punc | _comma_punc):
                should_split = True
            # 上个结尾是小数或数字，当前开头是数字，不断句,必须间隙小于 1500ms，否则也仍然继续断句
            if should_split and _continues_number(prev_word_text, w_text):
                should_split = False

        if should_split:
            # 结算当前子句
            _tmp = {
                'text': _build_text(current_chunk, use_space),
                'start': chunk_start_ms,
                'end': prev_word_end_ms
            }

            final_segments.append(_tmp)
            # 将当前词作为下一个新子句的开头
            current_chunk = [w_text]
            chunk_start_ms = w_start_ms
        else:
            # 不切断，把词吸纳进当前子句
            current_chunk.append(w_text)

        prev_word_end_ms = w_end_ms
        prev_word_text = w_text

    # 最后剩余
    if current_chunk:
        # 距离前一字幕间隙大于等于 2000ms 时，短字幕也不合并
        if (final_segments and prev_word_end_ms - chunk_start_ms < min_speech_ms/2
                and chunk_start_ms - final_segments[-1]['end'] < 2000):
            final_segments[-1]['text'] += (" " if use_space else '') + _build_text(current_chunk, use_space)
            final_segments[-1]['end'] = prev_word_end_ms
        else:
            final_segments.append({
                'text': _build_text(current_chunk, use_space),
                'start': chunk_start_ms,
                'end': prev_word_end_ms
            })

    _merged = []
    _len = len(final_segments)
    for idx, seg in enumerate(final_segments):
        # 第一个直接 append 或 当前大于最小/2，直接 append
        is_allow_seg=seg['end'] - seg['start']>= min_speech_ms/2
        if not _merged or  is_allow_seg:
            _merged.append(seg)
            continue

        if (_merged[-1]['end'] - _merged[-1]['start'] >= max_speech_ms) and is_allow_seg:
            _merged.append(seg)
            continue

        # 距离前一字幕间隙大于等于 2000ms 时，短字幕也不合并
        if seg['start'] - _merged[-1]['end'] >= 2000:
            _merged.append(seg)
            continue

        # 其他情况合并进前面
        _merged[-1]['text'] += (' ' if use_space else '') + seg['text']
        _merged[-1]['end'] = seg['end']


    for idx, seg in enumerate(_merged):
        text = seg['text'].replace(origin_end, ' ')
        if not text.strip(): continue

        start_ms = int(seg['start'])
        end_ms = int(seg['end'])
        start_raw = format_srt_time(start_ms)
        end_raw = format_srt_time(end_ms)
        print(f'regsegment:{(end_ms - start_ms) / 1000.0}s')
        srt_output.append({
            "line": idx + 1,
            "text": text,
            "start_time": start_ms,
            "end_time": end_ms,
            "startraw": start_raw,
            "endraw": end_raw,
            "time": f"{start_raw} --> {end_raw}"
        })
    _write_log(logs_file, json.dumps({"type": "logs", "text": f'Resegment:ended'}))
    return srt_output


# 字级时间戳插入说话人后，重新据此断句,
# 不严格遵循最小时长限制，说话人优先，允许极短字幕
# 最长可能句子: max_speech_ms  + min_speech_ms
def resegment_for_spk(*, all_words=None, language='en', max_speech_ms=6000, min_speech_ms=3000, subtitle_file=None, speaker_file=None):
    # 最长可能句子: max_speech_ms  + min_speech_ms
    # 最短句子: min_speech_ms
    # 超过 max_speech_ms + _rc ，强制分割
    _rc = min(int(max_speech_ms * 0.3), 2000)
    # 东方中日韩等语言通常无需空格，其他字母系语言需空格
    use_space = language.lower() not in no_space_langs
    _comma_punc = set(list(comma_punc))
    # 中日韩等将空格作为弱标点
    if not use_space:
        _comma_punc.add(" ")

    final_segments = []
    current_chunk = []
    chunk_start_ms = None
    prev_word_end_ms = None
    prev_word_text = ""
    _mid_duration = (max_speech_ms + _rc) // 2
    _len = len(all_words)
    # 最后一个说话人
    last_spk = all_words[0].get('speaker')
    for w_idx, w in enumerate(all_words):
        w_text = w.get('word', '')
        if not w_text.strip():
            continue

        w_start_ms = float(w.get('start', 0)) * 1000
        w_end_ms = float(w.get('end', 0)) * 1000

        if chunk_start_ms is None:
            chunk_start_ms = w_start_ms

        # 预测：如果把当前词加入，当前子句的时长会是多少？
        future_duration = w_end_ms - chunk_start_ms

        # --- 判定是否需要切断 ---
        should_split = False

        if last_spk and w.get("speaker") != last_spk:
            # 说话人不同，无论长短强制断句
            should_split = True
        elif future_duration >= (max_speech_ms + _rc) and len(current_chunk) > 0:
            # 强制切断：如果不切，加上这个词就会直接超时 (确保绝对 <= max_speech_ms)
            should_split = True if not _has_punc(w_text, end_punc | _comma_punc) else False
        else:
            # 弹性切断：在不超时的前提下，寻找标点或明显的语音停顿
            pause_ms = w_start_ms - prev_word_end_ms if prev_word_end_ms is not None else 0
            current_duration = prev_word_end_ms - chunk_start_ms if prev_word_end_ms else 0

            if pause_ms > 0:
                # 遇到强标点结束
                if _has_punc(prev_word_text, end_punc):
                    should_split = True
                # 遇到明显的长静音停顿 (>= 400ms)
                elif pause_ms >= 400:
                    should_split = True
                # 遇到短停顿 (>= 100ms) 且伴随逗号等弱标点
                elif _has_punc(prev_word_text, _comma_punc) and pause_ms >= 100:
                    should_split = True
                # 为了防止有些长句既没标点也没大停顿，如果时长已经过半，遇到标点， 也切
                elif current_duration >= _mid_duration and _has_punc(prev_word_text, _comma_punc):
                    should_split = True

            # 仍未找到断句，再次弱化判断，可能 pause_ms 是0，但存在标点，也切
            if not should_split and current_duration >= min_speech_ms and _has_punc(prev_word_text,
                                                                                    end_punc | _comma_punc):
                should_split = True
            # 上个结尾是小数或数字，当前开头是数字，不断句,必须间隙小于 1500ms，否则也仍然继续断句
            if should_split and _continues_number(prev_word_text, w_text):
                should_split = False

        if should_split:
            # 结算当前子句
            _tmp = {
                'text': _build_text(current_chunk, use_space),
                'start': chunk_start_ms,
                'end': prev_word_end_ms
            }
            # 更新最后说话人
            if last_spk:
                _tmp['spk'] = last_spk
                last_spk = w.get("speaker")
            final_segments.append(_tmp)
            # 将当前词作为下一个新子句的开头
            current_chunk = [w_text]
            chunk_start_ms = w_start_ms
        else:
            # 不切断，把词吸纳进当前子句
            current_chunk.append(w_text)

        prev_word_end_ms = w_end_ms
        prev_word_text = w_text

    # 最后剩余
    if current_chunk:
        final_segments.append({
            'text': _build_text(current_chunk, use_space),
            'start': chunk_start_ms,
            'end': prev_word_end_ms,
            'spk': last_spk
        })
    _srts = []
    _spks = []
    for idx, seg in enumerate(final_segments):
        text = seg['text'].replace(origin_end, ' ')
        if not text.strip(): continue
        start_raw = format_srt_time(int(seg['start']))
        end_raw = format_srt_time(int(seg['end']))
        _srts.append(f'{idx + 1}\n{start_raw} --> {end_raw}\n{text}')
        _spks.append(str(seg.get("spk")))

    if subtitle_file:
        Path(subtitle_file).write_text("\n\n".join(_srts), encoding="utf-8")
    if speaker_file:
        Path(speaker_file).write_text(json.dumps(_spks), encoding="utf-8")

# -*- coding: utf-8 -*-
import codecs
import html
import os, json, re
from datetime import timedelta
from functools import lru_cache
from typing import List, Union

from videotrans.configure.config import ROOT_DIR, tr, logger
from videotrans.task.taskcfg import SrtItem


@lru_cache
def process_text_to_srt_str(input_text: str) -> str:
    if is_srt_string(input_text):
        return input_text
    text_lines = [line.strip() for line in input_text.splitlines() if line.strip()]
    text_str_list = []
    for line in text_lines:
        if len(line) > 50:
            # 只在连续标点的末尾断句，保留 1,234.56 这类数字内部的逗号和句点。
            split_lines = re.split(r'(?<=[,.!?;，。！？；])(?![,.!?;，。！？；]|(?<=\d[.,])\d)', line)
            text_str_list.extend([l.strip() for l in split_lines if l.strip()])
        else:
            text_str_list.append(line)
    dict_list = []
    start_time_in_seconds = 0
    for i, text in enumerate(text_str_list, start=1):
        start_time = ms_to_time_string(seconds=start_time_in_seconds)
        end_time = ms_to_time_string(seconds=start_time_in_seconds + 1)
        start_time_in_seconds += 1
        dict_list.append(f"{i}\n{start_time} --> {end_time}\n{text}")
    return "\n\n".join(dict_list)


@lru_cache
def is_srt_string(input_text: str) -> bool:
    input_text = input_text.strip()
    if not input_text:
        return False
    text_lines = input_text.splitlines()
    if len(text_lines) < 3:
        return False
    first_line_pattern = r'^\d+$'
    second_line_pattern = r'^\s*?\d+:\d{1,2}:\d{1,2}(\W\d+)?\s*-->\s*\d+:\d{1,2}:\d{1,2}(\W\d+)?\s*$'
    if not re.match(first_line_pattern, text_lines[0].strip()) or not re.match(second_line_pattern,
                                                                                text_lines[1].strip()):
        return False
    return True


@lru_cache
def cleartext(text: str) -> str:
    res_text = text.replace('&#39;', "").replace('&quot;', '').replace("\u200b", " ").strip()
    res_text = re.sub(r'([，。！？,.?][^\S\n]?){2,}', ',', res_text, flags=re.I | re.S)
    return res_text


def delete_punc(text):
    # . , : and / between two digits are part of the number: 3.5, 1,000, 10:30, 24/7
    pattern = r'''[?;，。？、；！!]+|(?<!\d)[.,:：/]|[.,:：/](?!\d)'''
    res = re.sub(pattern, ' ', text)
    return re.sub(r'\s+', ' ', res).strip()


def delete_ellipsis(text):
    # 翻译提示词要求在被断开的句子首尾加省略号，此处移除；单个句点是正常标点，需保留
    return re.sub(r'^(?:…+|\.{2,})|(?:…+|\.{2,})$', '', text.strip()).strip()


def _clean_subtitle_text(text: str, *, is_srt: bool = False) -> str:
    text = re.sub(r'[^\S\n]*</?br(?=[\s/>])[^>]*>[^\S\n]*', '\n', text, flags=re.IGNORECASE)
    # 先匹配 0<x<10 这类两侧都是数字的不等式并原样保留，其余的才当作标签删除
    text = re.sub(
        r'(\d\s?<[a-zA-Z]\w*\s*<=?\s*[-+.]?\d+\b(?!>|:\d))|</?[a-zA-Z]+\b[^>]*>', r'\1',
        text.replace("\r", '').strip(),
        flags=re.IGNORECASE | re.DOTALL
    )
    text = re.sub(r'<(?:[0-9]{2,}:)?[0-5][0-9]:[0-5][0-9]\.[0-9]{3}>', '', text)
    if is_srt:
        # 去掉 FFmpeg 转出的行首定位标签，保留正文中的示例和实体编码的字面量。
        text = re.sub(r'^[ \t]*(?:\{\\an[1-9]\}[ \t]*)+', '', text, flags=re.MULTILINE)
    text = html.unescape(text)
    return re.sub(r'\n{2,}', '\n', text, flags=re.IGNORECASE | re.DOTALL).strip()


@lru_cache
def ms_to_time_string(*, ms: Union[int, float] = 0, seconds: Union[int, None] = None, sepflag: str = ',') -> str:
    # A negative offset (e.g. a VAD start slightly before the audio) has no
    # subtitle timestamp; clamp it to zero instead of wrapping around to
    # 23:59:59 through timedelta's day normalization.
    if seconds is None:
        td = timedelta(milliseconds=max(0, ms))
    else:
        td = timedelta(seconds=max(0, seconds))
    total_seconds = td.days * 86400 + td.seconds
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    milliseconds = td.microseconds // 1000
    return f"{hours:02}:{minutes:02}:{seconds:02}{sepflag}{milliseconds:03}"


@lru_cache
def format_time(s_time="", separate=',') -> str:
    if not s_time.strip():
        return f'00:00:00{separate}000'
    hou, min, sec, ms = 0, 0, 0, 0
    tmp = s_time.strip().split(':')
    if len(tmp) >= 3:
        hou, min, sec = tmp[-3].strip(), tmp[-2].strip(), tmp[-1].strip()
    elif len(tmp) == 2:
        min, sec = tmp[0].strip(), tmp[1].strip()
    elif len(tmp) == 1:
        sec = tmp[0].strip()
    if re.search(r'[,.]', str(sec)):
        t = re.split(r'[,.]', str(sec))
        sec = t[0].strip()
        ms = t[1].strip()
    else:
        ms = 0
    # Carry overflow instead of truncating it: 125 minutes is 2:05, not
    # :25, and 75 seconds is 1:15, not an invalid :75 in the output.
    total_ms = (
        (int(hou) * 3600 + int(min) * 60 + int(sec)) * 1000
        + int(str(ms).ljust(3, "0")[:3])
    )
    return ms_to_time_string(ms=max(0, total_ms), sepflag=separate)


def srt_str_to_listdict(srt_string: str) -> List[SrtItem]:
    srt_list = []
    lines = srt_string.splitlines()
    is_webvtt = bool(lines and re.match(r'^\ufeff?WEBVTT(?:[ \t]|$)', lines[0]))
    # WebVTT may omit hours on either side of the arrow, even within one cue.
    hours = r'(?:(\d+):)?' if is_webvtt else r'(\d+):'
    timestamp = hours + r'(\d+):(\d+)([,.]\d+)?'
    time_pattern = rf'{timestamp}\s*-{{1,2}}>\s*{timestamp}'
    i = 0

    while i < len(lines):
        time_match = re.match(time_pattern, lines[i].strip())
        if time_match:
            start_time_groups = time_match.groups()[0:4]
            end_time_groups = time_match.groups()[4:8]

            def parse_time(time_groups):
                h, m, s, ms = time_groups
                # the fraction is a decimal part of the second: ",5" is 500 ms
                ms = ms[1:].ljust(3, '0')[:3] if ms else "0"
                try:
                    return int(h or 0) * 3600000 + int(m) * 60000 + int(s) * 1000 + int(ms)
                except (ValueError, TypeError):
                    return None

            start_time = parse_time(start_time_groups)
            end_time = parse_time(end_time_groups)

            if start_time is None or end_time is None:
                i += 1
                continue

            i += 1
            text_lines = []
            while i < len(lines):
                current_line = lines[i].strip()
                # WebVTT 的空行结束当前字幕，后续 NOTE 块和下一条的标识符不属于正文。
                if is_webvtt and not current_line:
                    break
                next_line = lines[i + 1].strip() if i + 1 < len(lines) else ""

                if re.match(time_pattern, next_line):
                    if re.fullmatch(r'\d+', current_line):
                        i += 1
                        break
                    else:
                        if current_line:
                            text_lines.append(current_line)
                        i += 1
                        break

                if current_line:
                    text_lines.append(current_line)
                    i += 1
                else:
                    i += 1

            text = _clean_subtitle_text('\n'.join(text_lines), is_srt=not is_webvtt)
            _srtitem = SrtItem(
                line=len(srt_list) + 1,
                start_time=int(start_time),
                end_time=int(end_time),
                text=text if text else "",
            )
            _srtitem['startraw'] = ms_to_time_string(ms=_srtitem['start_time'])
            _srtitem['endraw'] = ms_to_time_string(ms=_srtitem['end_time'])
            _srtitem['time'] = f"{_srtitem['startraw']} --> {_srtitem['endraw']}"
            srt_list.append(_srtitem)
        else:
            i += 1

    return srt_list


def subtitle_file_encoding(file):
    """字幕文件（srt、txt、ass）可能是 UTF-8、GBK 或带 BOM 的 UTF-16、UTF-32 编码

    有 UTF-16 或 UTF-32 的 BOM 时按其读取；否则先按 UTF-8（可带 BOM）读取，失败再按 GBK 读取
    """
    with open(file, "rb") as f:
        raw = f.read()
    # UTF-32 LE 的 BOM 以 UTF-16 LE 的 BOM 开头，需先判断
    if raw.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):
        return "utf-32"
    if raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return "utf-16"
    try:
        raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return "gbk"
    return "utf-8-sig"


def read_srt_text(file) -> str:
    """读取 srt 或 txt 字幕文件的文本

    导入的字幕文件可能是 GBK 编码（简体中文 Windows 记事本的 ANSI），或带 BOM 的 UTF-16、UTF-32 编码（如 Windows PowerShell 5.1 用 > 或 Out-File 保存的文件），按 subtitle_file_encoding 判断的编码读取
    """
    try:
        with open(file, 'r', encoding=subtitle_file_encoding(file)) as f:
            return f.read()
    except UnicodeDecodeError as e:
        logger.exception(e, exc_info=True)
        raise


def get_subtitle_from_srt(srtfile, *, is_file=True) -> List[SrtItem]:
    content = read_srt_text(srtfile).strip() if is_file else srtfile.strip()

    if len(content) < 1:
        raise RuntimeError(
            f"The srt subtitles were not read. The file may be empty or the format does not conform to the SRT specification\n:{srtfile=}\n{content=}")

    try:
        result = srt_str_to_listdict(content)
    except Exception:
        result = srt_str_to_listdict(process_text_to_srt_str(content))

    if len(result) < 1:
        result = [
            SrtItem(
                line=1,
                start_time=0,
                startraw="00:00:00,000",
                end_time=2000,
                endraw="00:00:02,000",
                time="00:00:00,000 --> 00:00:02,000",
                text=_clean_subtitle_text(content)
            )
        ]
    return result


def get_srt_from_list(srt_list: List[SrtItem]) -> str:
    txt = ""
    line = 0
    for it in srt_list:
        line += 1
        if "startraw" not in it or not it['startraw']:
            _time_split=it['time'].strip().split(" --> ") if 'time' in it else []
            if len(_time_split)==2:
                startraw, endraw =_time_split[0],_time_split[1] 
                startraw = format_time(startraw.strip().replace('.', ','), ',')
                endraw = format_time(endraw.strip().replace('.', ','), ',')
            elif 'start_time' in it and 'end_time' in it:
                startraw = ms_to_time_string(ms=it['start_time'])
                endraw = ms_to_time_string(ms=it['end_time'])
            else:
                raise Exception(
                    tr("There is no time/startraw/start_time in the subtitle in any valid timestamp form."))
        else:
            startraw = it['startraw']
            endraw = it['endraw']

        txt += f"{line}\n{startraw} --> {endraw}\n{it['text']}\n\n"
    return txt



def ass_to_srt(src_ass_file, dst_srt_file, get_speaker=False):
    """将 ASS 字幕转为 SRT 字幕

    :param src_ass_file: 源 .ass 文件路径
    :param dst_srt_file: 输出 .srt 文件路径
    :param get_speaker: 是否提取说话人，若为 True 且存在说话人，则格式为 [说话人]字幕文本
    """

    def ass_time_to_srt_time(ass_time):
        """ASS时间戳转SRT时间戳

        ASS: H:MM:SS.cs (例: 0:01:05.12)
        SRT: HH:MM:SS,mmm (例: 00:01:05,120)
        """
        parts = ass_time.strip().split(":")
        h = int(parts[0])
        m = int(parts[1])
        s_parts = parts[2].split(".")
        s = int(s_parts[0])

        # 将小数部分补齐或截断至 3 位毫秒。
        fraction = s_parts[1] if len(s_parts) > 1 else ""
        ms = int(fraction.ljust(3, "0")[:3])

        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

    def wrap_mode(value, default=0):
        try:
            mode = int(value)
        except (ValueError, TypeError):
            return default
        return mode if 0 <= mode <= 3 else default

    def remove_ass_effects(text, default_wrap):
        """去除 ASS 特效代码和绘图模式中的内容"""
        result = []
        drawing = False
        wrap = default_wrap
        last_end = 0

        # 小写 \n 仅在换行模式 2 下强制换行。
        def visible(part):
            return part.replace(r"\n", "\n" if wrap == 2 else " ")

        for effect in re.finditer(r"(?<!\\){.*?}", text):
            if not drawing:
                result.append(visible(text[last_end : effect.start()]))
            # 同一特效代码中最后一个 \p 标签决定后续是否为绘图
            for mode in re.findall(r"\\p(?!os|bo)\s*([+-]?\d+)?", effect.group()):
                drawing = int(mode or 0) > 0
            for value in re.findall(r"\\q\s*([+-]?[0-9]+)?", effect.group()):
                wrap = wrap_mode(value, default_wrap)
            last_end = effect.end()
        if not drawing:
            result.append(visible(text[last_end:]))
        return "".join(result).replace(r"\{", "{").replace(r"\}", "}")

    events = []
    section = ""
    default_wrap = 0
    format_cols = []

    # 1. 解析 ASS 文件
    with open(src_ass_file, "r", encoding=subtitle_file_encoding(src_ass_file)) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue

            if line.startswith("[") and line.endswith("]"):
                if section == "[events]" and line.lower() != section:
                    break
                section = line.lower()
                continue
            if section == "[script info]" and line.lower().startswith("wrapstyle:"):
                default_wrap = wrap_mode(line.partition(":")[2])
                continue

            if section == "[events]":
                # 获取字段列名结构
                if line.startswith("Format:"):
                    format_cols = [
                        col.strip().lower()
                        for col in line[len("Format:") :].split(",")
                    ]
                    continue

                # 解析每条字幕
                if line.startswith("Dialogue:"):
                    if not format_cols:
                        continue

                    # Text 字段本身可能包含逗号，因此按列数限制 split 切割次数
                    content = line[len("Dialogue:") :].strip()
                    values = content.split(",", len(format_cols) - 1)

                    if len(values) < len(format_cols):
                        continue

                    row = dict(zip(format_cols, values))

                    start = ass_time_to_srt_time(row.get("start", "0:00:00.00"))
                    end = ass_time_to_srt_time(row.get("end", "0:00:00.00"))
                    speaker = row.get("name", "").strip()
                    text = row.get("text", "")

                    # 去除 ASS 特效代码和绘图模式中的内容
                    text = remove_ass_effects(text, default_wrap)
                    # 处理 ASS 换行符与硬空格
                    text = (
                        text.replace(r"\N", "\n")
                        .replace(r"\h", " ")
                    )
                    # SRT 用空行分隔字幕，连续换行或移除绘图后留下的空行会截断正文。
                    text = "\n".join(part for part in text.split("\n") if part.strip()).strip()

                    # 如果启用了 get_speaker 且有说话人名字，拼接到字幕前面
                    if text and get_speaker and speaker:
                        text = f"[{speaker}]{text}"

                    if text:  # 忽略纯绘图或空白字幕
                        events.append({"start": start, "end": end, "text": text})

    # 2. 按照起始时间重新排序，确保时间轴单调递增
    events.sort(key=lambda x: x["start"])

    # 3. 输出为 SRT 格式文件
    with open(dst_srt_file, "w", encoding="utf-8") as f:
        for index, event in enumerate(events, 1):
            f.write(f"{index}\n")
            f.write(f"{event['start']} --> {event['end']}\n")
            f.write(f"{event['text']}\n\n")

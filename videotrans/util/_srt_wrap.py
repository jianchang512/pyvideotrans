# -*- coding: utf-8 -*-
import re
import unicodedata
from functools import lru_cache

from videotrans.configure import constants


def _is_regional_indicator(char: str) -> bool:
    return '\U0001f1e6' <= char <= '\U0001f1ff'


def _splits_a_letter(text: str, pos: int) -> bool:
    """在 text[pos] 前换行是否会把一个字母与它的元音、声调等符号拆开，或拆开一个 emoji"""
    char = text[pos]
    previous = text[pos - 1]
    # 泰语和老挝语的 AM 元音在 Unicode 中属于字母，但写在前一个辅音上
    if unicodedata.category(char).startswith('M') or char in '\u0e33\u0eb3':
        return True
    # 零宽连接符（ZWJ）前后都不能换行，肤色修饰符属于前一个 emoji
    if '\u200d' in (char, previous) or '\U0001f3fb' <= char <= '\U0001f3ff':
        return True
    # 国旗由两个区域指示符组成，连续的国旗之间可以换行
    if _is_regional_indicator(char) and _is_regional_indicator(previous):
        start = pos - 1
        while start > 0 and _is_regional_indicator(text[start - 1]):
            start -= 1
        return (pos - start) % 2 == 1
    # virama（高棉语 COENG、天城文 VIRAMA 等）使下一个字母与前一个字母连写
    return unicodedata.combining(previous) == 9 and char.isalpha()


def _move_punctuation(lines: list, language: str) -> list:
    """按 GB/T 15834 把换行处的标点移到相邻行：这些标点不在行首，前引号、前括号不在行末"""
    never_first, never_last = "。，、；：？！）】》〉」』〕］｝", "（【《〈「『〔［｛"
    # 弯引号只对中日韩等语言处理：德语用“作后引号
    if language.split('-')[0] in constants.CJK_LANG:
        never_first, never_last = never_first + "”’", never_last + "“‘"
    result = []
    for line in lines:
        previous = result.pop() if result else ''
        count = len(line) - len(line.lstrip(never_first))
        # 超过 3 个的连续标点(如一长串！)不移动，以免上一行过长；空格之后的 ’ 是后面单词的撇号
        if previous and 0 < count <= 3 and not previous[-1].isspace():
            previous, line = previous + line[:count], line[count:].lstrip()
        if line:
            cut = len(previous.rstrip(never_last))
            previous, line = previous[:cut], previous[cut:] + line
        result += [it for it in (previous, line) if it]
    return result


@lru_cache
def simple_wrap(text: str, maxlen: int = 15, language: str = "en") -> str:
    flag = [
        ",", ".", "?", "!", ";",
        "，", "。", "？", "；", "！", " "
    ]
    text = re.sub(r"\r?(\n|\\n)", ' ', text, flags=re.I).strip()
    _len = len(text)
    if _len < maxlen + 4:
        return text
    # 仅在强制换行的数字判断中，将数字之间的冒号视作小数点
    number_text = re.sub(r"(?<=\d):(?=\d)", ".", text)
    text_lilst = []
    current_text = ""
    offset = 2 if language.split('-')[0] in constants.CJK_LANG else 8
    maxlen = max(3, maxlen)
    offset = min(offset, maxlen // 2)

    def can_break_after(pos: int) -> bool:
        # 3.5 和 1,000 中的 . 和 , 是数字的一部分，不能在此处换行
        return text[pos] in flag and not re.match(r"\d[.,]\d", text[max(pos - 1, 0):pos + 2])

    i = 0
    while i < _len:
        current_text = current_text.lstrip()
        if i >= _len - offset:
            current_text += text[i:]
            break
        if len(current_text) < maxlen - offset:
            current_text += text[i]
            i += 1
            continue
        if maxlen - offset <= len(current_text) <= maxlen and can_break_after(i):
            current_text += text[i]
            i += 1
            text_lilst.append(current_text)
            current_text = ''
            continue
        raw_i = i
        for next_i in range(1, offset + 1):
            if i + next_i >= _len:
                break
            if can_break_after(i + next_i):
                pos_i = i + next_i + 1
                current_text += text[i:pos_i]
                raw_i = pos_i
                text_lilst.append(current_text)
                current_text = ''
                break
        if raw_i != i:
            i = raw_i
            continue
        current_text += text[i]
        if len(current_text) >= maxlen and not _splits_a_letter(text, i + 1):
            # 强制换行处位于数字中间时，将整个数字移到下一行
            number = re.search(r"\d[\d.,]*$", number_text[i + 1 - len(current_text):i + 1])
            if number and re.match(r"[.,]?\d", number_text[i + 1:]):
                line, current_text = current_text[:number.start()], current_text[number.start():]
            else:
                line, current_text = current_text, ''
            if line:
                text_lilst.append(line)
        i += 1

    if current_text and len(current_text) < maxlen / 3 and text_lilst:
        # 行首空格已被去掉，合并到上一行时需补回，否则两个单词会连在一起
        if text[-len(current_text) - 1].isspace() and not text_lilst[-1][-1].isspace():
            text_lilst[-1] += ' '
        text_lilst[-1] += current_text
    elif current_text:
        text_lilst.append(current_text)
    return ("\n".join(_move_punctuation(text_lilst, language))).strip()

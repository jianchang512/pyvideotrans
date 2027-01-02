# 本代码复制自 https://github.com/OpenDocCN/python-code-anls/blob/master/docs/hf-tfm/models----clvp----number_normalizer.py.md
# 以下为原文件所附带版权声明
#
# coding=utf-8
# Copyright 2023 The HuggingFace Inc. team.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""English Normalizer class for CLVP."""

import re

_CURRENCY_NUMBER = (
    r"(?:[0-9](?:[0-9,]*[0-9])?(?:[\u00a0\u202f][0-9]{3})*|\.[0-9]+)(?:\.[0-9]+)?"
)
# 1.234,56 ：点分千位、逗号小数
_DOTTED_EURO_NUMBER = r"[0-9]{1,3}(?:\.[0-9]{3})+,[0-9]{1,2}"
_TRAILING_EURO_NUMBER = (
    rf"(?:[0-9]{{1,3}}(?:[ \u00a0\u202f][0-9]{{3}})+(?:[.,][0-9]+)?|{_CURRENCY_NUMBER})"
)

# ASCII 转换会删除 Unicode 连字符/破折号：两侧都紧挨 ASCII 字母或数字时（如 10–20、well‐known）转为一个 "-"，其余（对白破折号等）仍由 ASCII 转换删除，避免读成负号
_JOINING_DASH_RE = re.compile(r"(?<=[A-Za-z0-9])[\u2010-\u2015\ufe58\ufe63\uff0d]+(?=[A-Za-z0-9])")

# 同理，夹在 ASCII 字母或数字与英文字母之间的 Unicode 撇号（如 We’ll）转为 "'"；其余（如千位分隔 1’000、引号）仍由 ASCII 转换删除
_JOINING_APOSTROPHE_RE = re.compile(r"(?<=[A-Za-z0-9])[\u2018\u2019\u02bc\uff07](?=[A-Za-z])")

POUND_RE = re.compile(
    rf"\u00a3({_CURRENCY_NUMBER})"
    r"(?:\s*(k|m|bn|thousand|million|billion|trillion)\b)?([\u00a0\u202f])?",
    re.IGNORECASE,
)

DOLLAR_RE = re.compile(
    rf"\$({_CURRENCY_NUMBER})"
    r"(?:\s*(k|m|bn|thousand|million|billion|trillion)\b)?([\u00a0\u202f])?",
    re.IGNORECASE,
)

_INVALID_DOLLAR_RE = re.compile(r"\$((?=[0-9.,]*\.[0-9.,]*\.[0-9])[0-9.,]*[0-9]+)")

EURO_RE = re.compile(
    rf"(?<![\u20ac0-9])\u20ac({_DOTTED_EURO_NUMBER}|{_CURRENCY_NUMBER})"
    r"(?:\s*(k|m|bn|thousand|million|billion|trillion)\b)?([\u00a0\u202f])?"
    r"(?![0-9\u20ac]|\.[0-9])|"
    rf"(?<![0-9.\u20ac])({_DOTTED_EURO_NUMBER}|{_TRAILING_EURO_NUMBER})(?:[ \u00a0\u202f]*)\u20ac"
    r"([\u00a0\u202f])?(?![0-9\u20ac])",
    re.IGNORECASE,
)

DOLLAR_MAGNITUDE_RE = re.compile(
    rf"\$({_CURRENCY_NUMBER})\s*(k|m|bn|thousand|million|billion|trillion)\b",
    re.IGNORECASE,
)

PERCENT_RE = re.compile(r"([0-9]+(?:\.[0-9]+)?|\.[0-9]+)[ \u00a0\u202f]*%([A-Za-z]?)")

POUND_MAGNITUDES = {
    "k": "thousand",
    "m": "million",
    "bn": "billion",
    "thousand": "thousand",
    "million": "million",
    "billion": "billion",
    "trillion": "trillion",
}


class EnglishNormalizer:
    def __init__(self):
        # List of (regular expression, replacement) pairs for abbreviations:
        self._abbreviations = [
            # Compile regular expressions for abbreviations and their replacements
            (re.compile("\\b%s\\." % x[0], re.IGNORECASE), x[1])
            for x in [
                ("mrs", "misess"),
                ("mr", "mister"),
                ("dr", "doctor"),
                ("st", "saint"),
                ("co", "company"),
                ("jr", "junior"),
                ("maj", "major"),
                ("gen", "general"),
                ("drs", "doctors"),
                ("rev", "reverend"),
                ("lt", "lieutenant"),
                ("hon", "honorable"),
                ("sgt", "sergeant"),
                ("capt", "captain"),
                ("esq", "esquire"),
                ("ltd", "limited"),
                ("col", "colonel"),
                ("ft", "fort"),
            ]
        ]

        # List of English words for numbers
        self.ones = ["", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
        self.teens = [
            "ten",
            "eleven",
            "twelve",
            "thirteen",
            "fourteen",
            "fifteen",
            "sixteen",
            "seventeen",
            "eighteen",
            "nineteen",
        ]
        self.tens = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]

    def number_to_words(self, num: int) -> str:
        """
        Converts numbers(`int`) to words(`str`).

        Please note that it only supports up to - "'nine hundred ninety-nine quadrillion, nine hundred ninety-nine
        trillion, nine hundred ninety-nine billion, nine hundred ninety-nine million, nine hundred ninety-nine
        thousand, nine hundred ninety-nine'" or `number_to_words(999_999_999_999_999_999)`.
        """
        # 如果输入的数字为0，返回字符串 "zero"
        if num == 0:
            return "zero"
        # 如果输入的数字小于0，返回负数的英文表示，递归调用自身处理绝对值
        elif num < 0:
            return "minus " + self.number_to_words(abs(num))
        # 处理0到9之间的数字，直接返回对应的英文表示
        elif num < 10:
            return self.ones[num]
        # 处理10到19之间的数字，直接返回对应的英文表示
        elif num < 20:
            return self.teens[num - 10]
        # 处理20到99之间的数字，分解为十位和个位，递归调用自身处理个位
        elif num < 100:
            return self.tens[num // 10] + ("-" + self.number_to_words(num % 10) if num % 10 != 0 else "")
        # 处理100到999之间的数字，分解为百位和剩余部分，递归调用自身处理剩余部分
        elif num < 1000:
            return (
                    self.ones[num // 100] + " hundred" + (
                " " + self.number_to_words(num % 100) if num % 100 != 0 else "")
            )
        # 处理1000到999999之间的数字，分解为千位和剩余部分，递归调用自身处理剩余部分
        elif num < 1_000_000:
            return (
                    self.number_to_words(num // 1000)
                    + " thousand"
                    + (", " + self.number_to_words(num % 1000) if num % 1000 != 0 else "")
            )
        # 处理1000000到999999999之间的数字，分解为百万位和剩余部分，递归调用自身处理剩余部分
        elif num < 1_000_000_000:
            return (
                    self.number_to_words(num // 1_000_000)
                    + " million"
                    + (", " + self.number_to_words(num % 1_000_000) if num % 1_000_000 != 0 else "")
            )
        # 处理1000000000到999999999999之间的数字，分解为十亿位和剩余部分，递归调用自身处理剩余部分
        elif num < 1_000_000_000_000:
            return (
                    self.number_to_words(num // 1_000_000_000)
                    + " billion"
                    + (", " + self.number_to_words(num % 1_000_000_000) if num % 1_000_000_000 != 0 else "")
            )
        # 处理1000000000000到999999999999999之间的数字，分解为万亿位和剩余部分，递归调用自身处理剩余部分
        elif num < 1_000_000_000_000_000:
            return (
                    self.number_to_words(num // 1_000_000_000_000)
                    + " trillion"
                    + (", " + self.number_to_words(num % 1_000_000_000_000) if num % 1_000_000_000_000 != 0 else "")
            )
        # 处理1000000000000000到999999999999999999之间的数字，分解为千万亿位和剩余部分，递归调用自身处理剩余部分
        elif num < 1_000_000_000_000_000_000:
            return (
                    self.number_to_words(num // 1_000_000_000_000_000)
                    + " quadrillion"
                    + (
                        ", " + self.number_to_words(num % 1_000_000_000_000_000)
                        if num % 1_000_000_000_000_000 != 0
                        else ""
                    )
            )
        # 处理超出范围的数字，返回字符串 "number out of range"
        else:
            return "number out of range"

    @staticmethod
    def convert_to_ascii(text: str) -> str:
        """
        Converts unicode to ascii
        """
        # 将Unicode文本转换为ASCII编码，忽略非ASCII字符
        return text.encode("ascii", "ignore").decode("utf-8")

    @staticmethod
    def _expand_currency(amount: str, major_singular: str, major_plural: str,
                         minor_singular: str, minor_plural: str) -> str:
        """
        This method is used to expand numerical currency values into spoken words.
        """
        # 将货币值按小数点分割为整数部分和小数部分
        parts = amount.split(".")
        if len(parts) > 2:
            return amount + " " + major_plural  # 如果小数点超过一个，返回原始字符串加上货币单位

        # 解析整数部分和小数部分
        major = int(parts[0]) if parts[0] else 0
        # 一位小数表示十分之一货币，右侧补零后转换为小单位
        minor = int(parts[1].ljust(2, "0")) if len(parts) > 1 and parts[1] else 0
        # 根据货币值的整数部分和小数部分，构造成对应的英文表达形式
        if major and minor:
            major_unit = major_singular if major == 1 else major_plural
            minor_unit = minor_singular if minor == 1 else minor_plural
            return "%s %s, %s %s" % (major, major_unit, minor, minor_unit)
        elif major:
            major_unit = major_singular if major == 1 else major_plural
            return "%s %s" % (major, major_unit)
        elif minor:
            minor_unit = minor_singular if minor == 1 else minor_plural
            return "%s %s" % (minor, minor_unit)
        else:
            return "zero " + major_plural

    @staticmethod
    def _expand_dollars(m: str) -> str:
        return EnglishNormalizer._expand_currency_amount(
            m.group(1), m.group(2), m.group(3), "dollar", "dollars", "cent", "cents"
        )

    @staticmethod
    def _expand_invalid_dollars(m: str) -> str:
        return EnglishNormalizer._expand_currency(
            m.group(1), "dollar", "dollars", "cent", "cents"
        )

    @staticmethod
    def _expand_currency_amount(amount: str, magnitude: str | None, trailing_space: str | None,
                                major_singular: str, major_plural: str,
                                minor_singular: str, minor_plural: str) -> str:
        amount = amount.replace(",", "").replace("\u00a0", "").replace("\u202f", "")
        if amount.startswith("."):
            amount = "0" + amount
        if magnitude:
            expanded = f"{amount} {POUND_MAGNITUDES[magnitude.lower()]} {major_plural}"
            return expanded + (" " if trailing_space else "")
        if "." in amount and len(amount.rsplit(".", 1)[1]) > 2:
            expanded = f"{amount} {major_plural}"
        else:
            expanded = EnglishNormalizer._expand_currency(
                amount, major_singular, major_plural, minor_singular, minor_plural
            )
        return expanded + (" " if trailing_space else "")

    @staticmethod
    def _expand_dollar_magnitude(m: str) -> str:
        return EnglishNormalizer._expand_currency_amount(
            m.group(1), m.group(2), None, "dollar", "dollars", "cent", "cents"
        )

    @staticmethod
    def _expand_pounds(m: str) -> str:
        return EnglishNormalizer._expand_currency_amount(
            m.group(1), m.group(2), m.group(3), "pound", "pounds", "penny", "pence"
        )

    def _expand_euros(self, m: str) -> str:
        if m.group(1) is not None:
            amount, magnitude, trailing_space = m.group(1), m.group(2), m.group(3)
        else:
            amount, magnitude, trailing_space = m.group(4), None, m.group(5)
        if re.fullmatch(_DOTTED_EURO_NUMBER, amount):
            amount = amount.replace(".", "")
        if "." not in amount:
            decimal_comma = re.search(r",([0-9]{1,2})$", amount)
            if decimal_comma:
                amount = amount[:decimal_comma.start()].replace(",", "") + "." + decimal_comma.group(1)
        amount = amount.replace(" ", "")
        return self._expand_currency_amount(
            amount, magnitude, trailing_space, "euro", "euros", "cent", "cents"
        )

    @staticmethod
    def _expand_percent(m: str) -> str:
        following_letter = m.group(2)
        amount = m.group(1)
        if amount.startswith("."):
            amount = "0" + amount
        return f"{amount} percent" + (f" {following_letter}" if following_letter else "")

    @staticmethod
    def _remove_commas(m: str) -> str:
        """
        This method is used to remove commas from sentences.
        """
        # 去除输入字符串中的逗号
        return m.group(1).replace(",", "")

    @staticmethod
    def _expand_decimal_point(m: str) -> str:
        """
        This method is used to expand '.' into spoken word ' point '.
        """
        # 将点号替换为 " point "，分隔小数位以便后续逐位转换
        integer, fraction = m.group(1).split(".")
        return integer + " point " + " ".join(fraction)

    def _expand_ordinal(self, num: str) -> str:
        """
        This method is used to expand ordinals such as '1st', '2nd' into spoken words.
        """
        # 提取序数词的数字部分并转换为整数
        num = int(num.group(0)[:-2])
        # 只改写最后一个词: one -> first, twenty -> twentieth, twenty-one -> twenty-first
        head, last = re.match(r"(.*?)([a-z]+)$", self.number_to_words(num)).groups()
        irregular = {"one": "first", "two": "second", "three": "third", "five": "fifth",
                     "eight": "eighth", "nine": "ninth", "twelve": "twelfth"}
        if last in irregular:
            last = irregular[last]
        elif last.endswith("y"):
            last = last[:-1] + "ieth"
        else:
            last += "th"
        return head + last

    def _expand_number(self, m: str) -> str:
        """
        This method acts as a preprocessing step for numbers between 1000 and 3000 (same as the original repository,
        link :
        https://github.com/neonbjb/tortoise-tts/blob/4003544b6ff4b68c09856e04d3eff9da26d023c2/tortoise/utils/tokenizer.py#L86)
        """
        # 提取匹配到的数字字符串并转换为整数
        num = int(m.group(0))

        # 如果数字在 1000 到 3000 之间，按特定规则进行英文数字的扩展
        if 1000 < num < 3000:
            if num == 2000:
                return "two thousand"
            elif 2000 < num < 2010:
                return "two thousand " + self.number_to_words(num % 100)
            elif num % 100 == 0:
                return self.number_to_words(num // 100) + " hundred"
            else:
                return self.number_to_words(num)
        else:
            return self.number_to_words(num)

    def _expand_attached_number(self, m: re.Match) -> str:
        # 数字与字母相连时（7pm、3d、mp3）补空格，避免读成 sevenpm；复数 s（1990s）仍与数字相连
        before = " " if re.search(r"[a-z]$", m.string[:m.start()]) else ""
        after = " " if re.match(r"(?!s\b)[a-z]", m.string[m.end():]) else ""
        return before + self._expand_number(m) + after

    # 此方法用于规范化文本中的数字，如将数字转换为单词，移除逗号等操作。
    def normalize_numbers(self, text: str) -> str:
        # 仅在文本开头或空白、左括号、赋值符、引号后处理负号和省略整数位的小数
        number_start = r"(?<![^\s(\[{=\"'])"
        text = re.sub(number_start + r"-(?=\.?[0-9])", "minus ", text)
        text = re.sub(number_start + r"\.(?=[0-9])", "0.", text)
        # 在通用逗号移除前替换欧元金额，以保留小数逗号
        text = re.sub(EURO_RE, self._expand_euros, text)
        # 使用正则表达式替换匹配的数字和逗号，调用 self._remove_commas 方法
        text = re.sub(re.compile(r"([0-9][0-9,]+[0-9])"), self._remove_commas, text)
        # 替换匹配的英镑金额为其完整的金额表达形式
        text = re.sub(POUND_RE, self._expand_pounds, text)
        text = re.sub(DOLLAR_MAGNITUDE_RE, self._expand_dollar_magnitude, text)
        # 替换匹配的美元金额为其完整的金额表达形式，调用 self._expand_dollars 方法
        text = re.sub(_INVALID_DOLLAR_RE, self._expand_invalid_dollars, text)
        text = re.sub(DOLLAR_RE, self._expand_dollars, text)
        # 将数字后的百分号替换为 percent
        text = re.sub(PERCENT_RE, self._expand_percent, text)
        # 替换匹配的小数形式为其完整的数值表达形式，调用 self._expand_decimal_point 方法
        text = re.sub(re.compile(r"([0-9]+\.[0-9]+)"), self._expand_decimal_point, text)
        # 替换匹配的序数词（如1st、2nd）为其完整的序数词形式，调用 self._expand_ordinal 方法
        text = re.sub(re.compile(r"[0-9]+(st|nd|rd|th)"), self._expand_ordinal, text)
        # 替换匹配的数字为其完整的数值表达形式，调用 self._expand_attached_number 方法
        text = re.sub(re.compile(r"[0-9]+"), self._expand_attached_number, text)
        # 返回规范化后的文本
        return text

    # 扩展缩写词
    def expand_abbreviations(self, text: str) -> str:
        # 遍历缩写词及其对应的替换规则，使用正则表达式进行替换
        for regex, replacement in self._abbreviations:
            text = re.sub(regex, replacement, text)
        # 返回扩展后的文本
        return text

    # 去除多余的空白字符
    @staticmethod
    def collapse_whitespace(text: str) -> str:
        # 使用正则表达式将多个连续的空白字符替换为一个空格
        return re.sub(re.compile(r"\s+"), " ", text)

    # 对象可调用方法，将文本转换为 ASCII 码，将数字转换为完整形式，并扩展缩写词
    def __call__(self, text):
        # 在 ASCII 转换移除英镑符号前扩展英镑金额
        text = re.sub(POUND_RE, self._expand_pounds, text)
        # 在 ASCII 转换移除不间断空格前扩展美元金额
        text = re.sub(_INVALID_DOLLAR_RE, self._expand_invalid_dollars, text)
        text = re.sub(DOLLAR_RE, self._expand_dollars, text)
        # 在 ASCII 转换移除欧元符号前扩展欧元金额
        text = re.sub(EURO_RE, self._expand_euros, text)
        # 先保留数学负号，避免 ASCII 转换丢失负号或拼接两侧的数字
        text = text.replace("\u2212", "-")
        # 同理保留夹在字母或数字之间的 Unicode 连字符/破折号（如 10–20）
        text = _JOINING_DASH_RE.sub("-", text)
        text = _JOINING_APOSTROPHE_RE.sub("'", text)
        # 将文本转换为 ASCII 码表示形式
        text = self.convert_to_ascii(text)
        # 将文本转换为小写形式
        text = text.lower()
        # 规范化文本中的数字
        text = self.normalize_numbers(text)
        # 扩展文本中的缩写词
        text = self.expand_abbreviations(text)
        # 去除文本中的多余空白字符
        text = self.collapse_whitespace(text)
        # 移除文本中的双引号
        text = text.replace('"', "")

        # 返回处理后的文本
        return text

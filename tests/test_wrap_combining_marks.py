import unicodedata

import pytest

from videotrans.util.help_srt import simple_wrap


@pytest.mark.parametrize(
    ("text", "language"),
    [
        ("วันนี้อากาศดีมากเราจึงอยากไปเที่ยวทะเลด้วยกัน", "th"),
        ("ที่นี่คือสถานีรถไฟที่ใหญ่ที่สุดในกรุงเทพมหานคร", "th"),
        ("เมื่อวานนี้ฉันไปซื้อน้ำผลไม้ที่ตลาดใกล้บ้านแล้วก็กลับมา", "th"),
        ("ສະບາຍດີ, ເພື່ອນຮັກຂອງຂ້ອຍ, ຫວັງວ່າທຸກໆມື້ຂອງເຈົ້າຈະສວຍງາມ", "lo"),
        ("ខ្ញុំចង់ទៅផ្សារដើម្បីទិញបន្លែ និងផ្លែឈើសម្រាប់គ្រួសាររបស់ខ្ញុំ", "km"),
    ],
)
@pytest.mark.parametrize("maxlen", [15, 20])
def test_no_line_starts_with_a_mark(text, language, maxlen):
    lines = simple_wrap(text, maxlen, language).split("\n")

    assert len(lines) > 1
    assert not [ln for ln in lines if unicodedata.category(ln[0]).startswith("M")]
    # a Khmer COENG writes the next consonant under the one before it
    assert not [ln for ln in lines if ln.endswith("\u17d2")]
    assert "".join(lines) == text


@pytest.mark.parametrize("start", range(1, 30))
@pytest.mark.parametrize(
    ("language", "filler", "syllable"),
    [
        ("th", "ก", "ที่"),
        # THAI CHARACTER SARA AM is a letter to Unicode, but is written on the
        # consonant before it
        ("th", "ก", "น้ำ"),
        ("lo", "ກ", "ນ້ຳ"),
        ("km", "ក", "ស្ត្រី"),
        ("hi", "क", "क्षि"),
    ],
)
def test_syllable_is_kept_at_every_position(start, language, filler, syllable):
    text = filler * start + syllable + filler * 20

    lines = simple_wrap(text, 15, language).split("\n")

    assert any(syllable in line for line in lines)
    assert "".join(lines) == text

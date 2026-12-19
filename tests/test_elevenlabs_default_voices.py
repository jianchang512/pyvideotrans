import json
from pathlib import Path

import pytest

from videotrans.configure.config import ROOT_DIR
from videotrans.util.help_role import get_elevenlabs_role

NEW_VOICES = [
    ("Darian - Warm Grounded Storyteller", "gOupLcAkjEnguROwi4oS"),
    ("Talia - Warm Soft Guide", "OZ0L6eISlOejga3XjDFt"),
    ("Elara - Crisp Pro Narrator", "WQP7cQUF5aAS6Axh5yaa"),
    ("Baxter - Dry Calm Aussie", "jSuBIjxMKhqIfb0wCK1F"),
    ("Eldrin - Crisp British Baritone", "6WwXjDDEMyNmFG95zycZ"),
    ("Callum - Husky Trickster Infinity", "fs2OqxduwXgp9foh2xjK"),
    ("Elowen - Upbeat Modern Narrator", "dvbL7qkNGZY1IqPGZAjM"),
    ("Kaelen - Amateur Warrior", "10NkTYmU7tSz3Kkl3Lex"),
    ("Lawrence - Bright and Informative", "ktkP7Nsj67dw2zcplQYt"),
    ("Alicia - Polished Global Anchor", "BFd5oBc2DDna33pSi4Gf"),
    ("Maisie - Friendly Casual Neighbor", "QtY3JBOUKEB5xzrRfOKc"),
    ("Warren - Effortless and Cool", "7QN34D2r3hCNwbOYIeK0"),
    ("Jade - Upbeat and Natural", "g7LVvkPWALzPxOQbF6OE"),
    ("Eddie - Natural and Helpful", "l7kNoIfnJKPg7779LI2t"),
    ("Caleb - Trusted Guide", "AaOhDHYJ1XLZk74lXhdE"),
    ("Sawyer - Midnight Storyteller", "8dEUmyPMdDdK91vboYih"),
    ("Finley - Articulate Anchor", "fnYMz3F5gMEDGMWcH1ex"),
    ("Florence - Atmospheric Storyteller", "22N9cF8z0o7y23njdyaY"),
    ("Wyatt - Seasoned Mentor", "FrS6cKLB1wg4WYgPa9GW"),
]
SHIPPED_VOICES = {
    "Roger - Laid-Back Casual Resonant": "CwhRBWXzGAHq8TQ4Fs17",
    "Sarah - Mature Reassuring Confident": "EXAVITQu4vr4xnSDxMaL",
    "Laura - Enthusiast Quirky Attitude": "FGY2WhTYpPnrIDTdsKH5",
    "Charlie - Deep Confident Energetic": "IKne3meq5aSn9XLyUdCD",
    "George - Warm Captivating Storyteller": "JBFqnCBsd6RMkjVDRZzb",
    "Callum - Husky Trickster": "N2lVS1w4EtoT3dr4eOWO",
    "River - Relaxed Neutral Informative": "SAz9YHcvj6GT2YYXdXww",
    "Harry - Fierce Warrior": "SOYHLrjzK2X1ezoPC6cr",
    "Liam - Energetic Social Media Creator": "TX3LPaxmHKxFdv7VOQHJ",
    "Alice - Clear Engaging Educator": "Xb7hH8MSUJpSbSDYk0k2",
    "Matilda - Knowledgable Professional": "XrExE9yKIg1WjnnlVkGX",
    "Will - Relaxed Optimist": "bIHbv24MWmeRgasZH58o",
    "Jessica - Playful Bright Warm": "cgSgspJ2msm6clMCkdW9",
    "Eric - Smooth Trustworthy": "cjVigY5qzO86Huf0OWal",
    "Bella - Professional Bright Warm": "hpp4J3VqNfWAUOO0d1Us",
    "Chris - Charming Down-to-Earth": "iP95p4xoKVk53GoZ742B",
    "Brian - Deep Resonant and Comforting": "nPczCjzI2devNBz1zQrb",
    "Daniel - Steady Broadcaster": "onwK4e9ZLuTAKqWW03F9",
    "Lily - Velvety Actress": "pFZP5JQG7iQjIQuC4Bku",
    "Adam - Dominant Firm": "pNInz6obpgDQGcFmaJgB",
    "Bill - Wise Mature Balanced": "pqHfZKP75CvOlQylNhV4",
    "Coco Li": "Ca5bKgudqKJzq8YRFoAz",
}


def _load_voices():
    raw = (Path(ROOT_DIR) / "videotrans/voicejson/elevenlabs.json").read_text(encoding="utf-8")
    assert raw

    def unique_object(pairs):
        keys = [key for key, _ in pairs]
        assert len(keys) == len(set(keys))
        return dict(pairs)

    return json.loads(raw, object_pairs_hook=unique_object)


@pytest.mark.parametrize("new_name,new_id", NEW_VOICES)
def test_default_voice_addition(new_name, new_id):
    voice = _load_voices()[new_name]
    assert voice == {"name": new_name, "voice_id": new_id}


def test_new_voices_are_listed_and_other_shipped_voices_are_preserved():
    # Check the shipped file; "Test & update role" rewrites it locally.
    voices = _load_voices()
    roles = get_elevenlabs_role()
    preserved_voices = SHIPPED_VOICES.copy()
    preserved_voices.pop("Callum - Husky Trickster")
    assert all(new_name in roles for new_name, _ in NEW_VOICES)
    assert {
        key: voices[key]["voice_id"] for key in preserved_voices
    } == preserved_voices
    assert {new_id for _, new_id in NEW_VOICES}.isdisjoint(SHIPPED_VOICES.values())


def test_expiring_callum_is_replaced():
    voices = _load_voices()

    assert "Callum - Husky Trickster" not in voices
    assert all(voice["voice_id"] != "N2lVS1w4EtoT3dr4eOWO" for voice in voices.values())
    assert voices["Callum - Husky Trickster Infinity"] == {
        "name": "Callum - Husky Trickster Infinity",
        "voice_id": "fs2OqxduwXgp9foh2xjK",
    }

import contextlib
import re
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Union, Dict, List

import requests
from urllib3.exceptions import ConnectTimeoutError, ProxyError

from videotrans import VERSION
from videotrans.configure.config import tr, params, settings
from videotrans.configure.excepts import StopRetry, StopTask
from videotrans.tts._base import BaseTTS
from videotrans.util.help_misc import vail_file
from videotrans.util.help_role import get_aniwaffle_rolelist, save_aniwaffle_rolelist

API = 'https://aniwaffle.com/v1'
# How long one line may wait for a free slot, in seconds
MAX_WAIT = 600

# Voice tags (https://aniwaffle.com/docs/emotion-tags) and escaped characters stay as they are.
# Any other "[", "<" or "\" gets a backslash, otherwise the API refuses a line such as "[Music]".
_SPANS = 'happy|sad|angry|afraid|disgusted|surprised|embarrassed|aroused|whispering|shouting|center|(?:left|right):(?:near|far)'
_SOUNDS = 'sighing|gasping|panting|sniffing|laughing|groaning|crying|coughing|licking'
_MARKUP = re.compile(rf'(\\[\[\]<>\\]|</?(?:{_SPANS})>|\[(?:{_SOUNDS})\])|[\[<\\]')


def _headers() -> Dict[str, str]:
    key = str(params.get('aniwaffle_key', '')).strip()
    # requests quotes a malformed header value in its error message, which ends up in the log
    if not re.fullmatch(r'[!-~]+', key):
        raise StopTask('[Aniwaffle] ' + tr('The SK is empty or contains characters that are not allowed'))
    return {'Authorization': f'Bearer {key}', 'X-Aniwaffle-Client': f'pyvideotrans/{VERSION.lstrip("v")}'}


# Status, code and reason of an error answer, without the key
def _error(response) -> str:
    try:
        body = response.json()
        reason = f"{body['code']}: {body['detail']}"
    except (ValueError, KeyError, TypeError):
        reason = response.reason
    key = response.request.headers['Authorization'].split()[-1]
    return f"[Aniwaffle] HTTP {response.status_code} " + re.sub(r'[\s\x00-\x1f\x7f-\x9f]+', ' ', str(reason).replace(key, '***'))[:300]


# Save the built-in voices and the voices of the user's workspace as the role list
def update_roles() -> None:
    response = requests.get(f'{API}/voices', headers=_headers(), timeout=30, allow_redirects=False)
    if response.status_code != 200:
        raise StopTask(_error(response))
    roles = {}
    # Built-in voices first, so that they keep their plain names
    for it in sorted(response.json()['voices'], key=lambda it: not it['id'].startswith('builtin_')):
        # Voices of other suppliers cannot be used with the models of this channel
        if not {'pcm_24000', 'pcm_48000'} <= set(it.get('output_formats', [])):
            continue
        name = it['name'].strip()
        roles[f"{name} ({it['id'][:8]})" if name in roles else name] = it['id']
    if not roles:
        raise StopTask('[Aniwaffle] ' + tr('No usable voice in the answer'))
    save_aniwaffle_rolelist(roles)


@dataclass(repr=False)
class AniwaffleTTS(BaseTTS):
    def __post_init__(self):
        super().__post_init__()
        # A line over the character limit of the account stops the task.
        # Send the longest lines first, so that this happens before the others are paid for.
        self.queue_tts.sort(key=lambda it: len(it['text']), reverse=True)

    def _run(self, data_item: Union[Dict, List, None], idx: int = -1) -> Union[str, None]:
        payload = {
            'model': params.get('aniwaffle_tts_model'),
            # A voice ID also works, e.g. in cli.py
            'voice': get_aniwaffle_rolelist().get(data_item['role'], data_item['role']),
            'input': _MARKUP.sub(lambda m: m[0] if m[1] else '\\' + m[0], data_item['text']),
            'response_format': 'wav',
        }
        # Every retry of this line sends the same key, so the API never charges the line twice
        headers = _headers() | {'Idempotency-Key': str(uuid.uuid4())}
        attempts = int(settings.get('retry_nums', 2))
        give_up = time.monotonic() + MAX_WAIT
        failure = ''
        # True once an attempt may have been charged, whatever the later answers say
        charged = False
        while not self._exit():
            wait, last, error = 2, True, StopTask
            try:
                response = requests.post(f'{API}/audio/speech', json=payload, headers=headers, timeout=(15, 300), allow_redirects=False)
            except requests.RequestException as e:
                # Without a connection the text was not sent. In any other case only the answer may be lost.
                cause = getattr(e.args[0] if e.args else None, 'reason', None)
                if isinstance(cause, ProxyError):
                    cause = cause.original_error
                charged |= not isinstance(cause, ConnectTimeoutError)
                attempts -= 1
                last, reason = attempts < 1, f"[Aniwaffle] {tr('Unable to connect to API', API)}\n{e}"
            else:
                status = response.status_code
                if status == 200 and response.headers.get('Content-Type', '').startswith('audio/'):
                    return self._save(response.content, data_item['filename'])
                charged |= status in (200, 410) or status >= 500
                seconds = response.headers.get('Retry-After', '')
                wait = min(int(seconds), MAX_WAIT) if seconds.isdecimal() else wait
                reason = _error(response)
                if status == 429 or (status == 409 and 'idempotency_in_progress' in reason):
                    # No free slot, or this line is still being made: wait as long as the server says
                    last = time.monotonic() + wait > give_up
                elif status >= 500:
                    # Only this line fails. Dubbing it again sends a new request.
                    attempts -= 1
                    last, error, failure = attempts < 1, StopRetry, reason
                elif status == 410:
                    error, reason = StopRetry, failure or reason
                else:
                    reason += f"\n{data_item['text'][:60]}"
            if last:
                raise error(reason + (f"\n{tr('This line may already have been charged')}" if charged else ''))
            for _ in range(wait):
                if self._exit():
                    return
                time.sleep(1)

    # The line is paid for: a local failure stops the task, so that the next lines are not lost the same way
    def _save(self, audio: bytes, filename: str) -> None:
        reason = ''
        try:
            Path(filename + '-tmp.wav').write_bytes(audio)
            if self.convert_to_wav(filename + '-tmp.wav', filename) and vail_file(filename):
                return
        except Exception as e:
            reason = f'\n{e}'
        with contextlib.suppress(OSError):
            Path(filename).unlink()
        if not self._exit():
            raise StopTask(f"[Aniwaffle] {tr('Cannot save the audio file', filename)}{reason}\n{tr('This line may already have been charged')}")

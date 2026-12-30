import re
from dataclasses import dataclass

from openai import APIError

from videotrans.configure.config import params, tr
from videotrans.configure.excepts import StopTask
from videotrans.translator._openaicompat import OpenAICampat
from videotrans.util._srt_parse import srt_str_to_listdict


API_BASE = "https://xindu.xyz/v1"
_SRT_HEADER_RE = re.compile(r"(?m)^(\d+)[ \t]*\r?\n([^\r\n]+-->[^\r\n]+?)[ \t]*\r?$")


@dataclass(repr=False)
class Xindu(OpenAICampat):
    def __post_init__(self):
        self.ainame = "xindu"
        self.api_key = str(params.get("xindu_key") or "").strip()
        self.model_name = (self.model_name or params.get("xindu_model") or "").strip()
        self.max_tokens = params.get("xindu_max_token", 8192)
        if not self.api_key:
            raise StopTask(tr("Please input Secret"))
        if not self.api_key.isascii() or not self.api_key.isprintable():
            raise StopTask(tr("Xindu check key"))
        models = params.get("xindu_models")
        if not self.model_name or (isinstance(models, list) and models and self.model_name not in models):
            raise StopTask(tr("Xindu select model"))
        protocol = params.get("xindu_protocol", "responses")
        if protocol not in ("responses", "chat"):
            raise StopTask(tr("Xindu select model"))
        self.use_responses_api = protocol == "responses"
        self.api_url = f"{API_BASE}/responses" if self.use_responses_api else API_BASE
        super().__post_init__()

    def _on_invalid_srt_batch(self, reason: str):
        raise StopTask(tr("Xindu incomplete response"))

    def _item_task(self, data, prev_text=None, next_text=None):
        result = super()._item_task(data, prev_text, next_text)
        if not result:
            return result
        if self.aisendsrt:
            expected = _SRT_HEADER_RE.findall(data)
            if expected:
                cues = srt_str_to_listdict(result)
                if (
                    not cues
                    or len(cues) != len(expected)
                    or _SRT_HEADER_RE.findall(result) != expected
                    or any(not cue["text"].strip() for cue in cues)
                ):
                    raise StopTask(tr("Xindu incomplete response"))
        else:
            expected_lines = [line for line in data.strip().splitlines() if line.strip()]
            actual_lines = [line for line in result.strip().splitlines() if line.strip()]
            if len(actual_lines) < len(expected_lines):
                raise StopTask(tr("Xindu incomplete response"))
        return result

    def _create_responses(self, kwargs):
        # Reasoning models may reject temperature; let the model use its default.
        request = kwargs.copy()
        request.pop("temperature", None)
        response = self._send(super()._create_responses, request)
        if getattr(response, "status", None) != "completed" or not (getattr(response, "output_text", None) or "").strip():
            raise StopTask(tr("Xindu incomplete response"))
        return response

    def _create_completion(self, kwargs):
        request = kwargs.copy()
        tail = self.model_name.rsplit("/", 1)[-1]
        if re.match(r"^(gpt-|o\d)", tail, flags=re.I) and "max_tokens" in request:
            request["max_completion_tokens"] = request.pop("max_tokens")
        response = self._send(super()._create_completion, request)
        if (
            not getattr(response, "choices", None)
            or response.choices[0].finish_reason != "stop"
            or not (response.choices[0].message.content or "").strip()
        ):
            raise StopTask(tr("Xindu incomplete response"))
        return response

    def _send(self, create, request):
        try:
            return create(request)
        except APIError as exc:
            # Fail fast on permanent errors without echoing upstream bodies or keys.
            status = getattr(exc, "status_code", None)
            if status in (401, 403):
                raise StopTask(tr("Xindu check key")) from None
            if status == 402:
                raise StopTask(
                    tr("The server returned an error message: Insufficient balance", "Xindu", self.api_url)
                ) from None
            if status in (400, 404, 422):
                raise StopTask(tr("Xindu select model")) from None
            if status in (301, 302, 303, 307, 308):
                raise StopTask(f"[xindu] Refused HTTP {status} redirect from {self.api_url}.") from None
            raise

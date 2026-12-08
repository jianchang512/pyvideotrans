from dataclasses import dataclass
from videotrans.configure.config import params, tr
from videotrans.configure.excepts import StopTask
from videotrans.translator._openaicompat import OpenAICampat


@dataclass(repr=False)
class Infer(OpenAICampat):

    def __post_init__(self):
        self.ainame = 'infer'
        self.max_tokens = int(params.get('infer_max_token', 16384))
        # Keep the model chosen for this task; fall back to the channel setting.
        self.model_name = (self.model_name or '').strip() or params.get('infer_model', 'infer/gpt-6.2-sol:low-cost')
        self.api_url = 'https://infer.flow7.org/v1'
        # Never None: the OpenAI SDK would then fall back to OPENAI_API_KEY and send it to Infer.
        self.api_key = str(params.get('infer_key') or '').strip()

        super().__post_init__()

    def _create_completion(self, kwargs):
        if not self.api_key:
            raise StopTask(f'[{self.ainame}] {tr("Please input Secret")}')
        return super()._create_completion(kwargs)

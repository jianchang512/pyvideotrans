from dataclasses import dataclass
from videotrans.configure.config import params, tr
from videotrans.configure.excepts import StopTask
from videotrans.translator._openaicompat import OpenAICampat


@dataclass(repr=False)
class AnubisRouter(OpenAICampat):

    def __post_init__(self):
        self.ainame = 'anubisrouter'
        self.max_tokens = int(params.get('anubisrouter_max_token', 16384))
        # Keep the model chosen for this task; fall back to the channel setting.
        self.model_name = (self.model_name or '').strip() or params.get('anubisrouter_model', 'deepseek/deepseek-v4.1-flash')
        self.api_url = 'https://api.anubisrouter.com/v1'
        # Never None: the OpenAI SDK would then fall back to OPENAI_API_KEY and send it to Anubis Router.
        self.api_key = str(params.get('anubisrouter_key') or '').strip()

        super().__post_init__()

    def _create_completion(self, kwargs):
        if not self.api_key:
            raise StopTask(f'[{self.ainame}] {tr("Please input Secret")}')
        return super()._create_completion(kwargs)

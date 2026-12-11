from dataclasses import dataclass
from videotrans.configure.config import params
from videotrans.translator._openaicompat import OpenAICampat


@dataclass(repr=False)
class Atlara(OpenAICampat):

    def __post_init__(self):
        self.ainame = 'atlara'
        self.max_tokens = int(params.get('atlara_max_token', 16384))
        self.model_name = params.get('atlara_model', 'DeepSeek-V4.1-Flash')
        self.api_url = 'https://api.atlara.ai/v1'
        self.api_key = params.get('atlara_key', '')

        super().__post_init__()

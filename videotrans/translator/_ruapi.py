from dataclasses import dataclass
from videotrans.configure.config import params
from videotrans.translator._openaicompat import OpenAICampat


@dataclass(repr=False)
class RuAPI(OpenAICampat):

    def __post_init__(self):
        self.ainame = 'ruapi'
        self.max_tokens = int(params.get('ruapi_max_token', 16384))
        self.model_name = params.get('ruapi_model', 'deepseek-flash')
        self.api_url = 'https://www.ruapi.ai/v1'
        self.api_key = params.get('ruapi_key', '')

        super().__post_init__()

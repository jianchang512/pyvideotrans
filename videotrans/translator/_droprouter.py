from dataclasses import dataclass
from videotrans.configure.config import params
from videotrans.translator._openaicompat import OpenAICampat


@dataclass(repr=False)
class DropRouter(OpenAICampat):

    def __post_init__(self):
        self.ainame = 'droprouter'
        self.max_tokens = int(params.get('droprouter_max_token', 16384))
        self.model_name = params.get('droprouter_model', 'deepseek-v4.1-flash')
        self.api_url = 'https://droprouter.com/v1'
        self.api_key = params.get('droprouter_key', '')

        super().__post_init__()

from dataclasses import dataclass
from videotrans.configure.config import params
from videotrans.translator._openaicompat import OpenAICampat


@dataclass(repr=False)
class Haryai(OpenAICampat):

    def __post_init__(self):
        self.ainame = 'haryai'
        self.max_tokens = int(params.get('haryai_max_token', 16384))
        self.model_name = params.get('haryai_model', 'deepseek-flash')
        self.api_url = 'https://api.haryai.com/v1'
        self.api_key = params.get('haryai_key', '')

        super().__post_init__()

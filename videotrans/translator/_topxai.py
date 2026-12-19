from dataclasses import dataclass
from videotrans.configure.config import params
from videotrans.translator._openaicompat import OpenAICampat


@dataclass(repr=False)
class TopxAI(OpenAICampat):

    def __post_init__(self):
        self.ainame = 'topxai'
        self.max_tokens = int(params.get('topxai_max_token', 16384))
        self.model_name = params.get('topxai_model', 'topx-pip')
        self.api_url = 'https://api.topxai.xyz/v1'
        self.api_key = params.get('topxai_key', '')

        super().__post_init__()

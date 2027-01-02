from dataclasses import dataclass
from videotrans.configure.config import params
from videotrans.translator._openaicompat import OpenAICampat


@dataclass(repr=False)
class Fluence(OpenAICampat):

    def __post_init__(self):
        self.ainame = 'fluence'
        self.max_tokens = int(params.get('fluence_max_token', 8192))
        self.model_name = params.get('fluence_model', 'deepseek/deepseek-v4.1-flash')
        self.api_url = 'https://api.fluence.cloud/v1'
        self.api_key = params.get('fluence_key', '')

        super().__post_init__()

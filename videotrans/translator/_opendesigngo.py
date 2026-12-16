from dataclasses import dataclass
from videotrans.configure.config import params
from videotrans.translator._openaicompat import OpenAICampat


@dataclass(repr=False)
class OpenDesignGo(OpenAICampat):

    def __post_init__(self):
        self.ainame = 'opendesigngo'
        self.max_tokens = int(params.get('opendesigngo_max_token', 16384))
        self.model_name = params.get('opendesigngo_model', 'deepseek-v4.1-flash')
        self.api_url = 'https://amr-link.open-design.ai/v1'
        self.api_key = params.get('opendesigngo_key', '')

        super().__post_init__()

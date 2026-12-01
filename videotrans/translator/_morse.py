from dataclasses import dataclass
from videotrans.configure.config import params
from videotrans.translator._openaicompat import OpenAICampat


@dataclass(repr=False)
class Morse(OpenAICampat):

    def __post_init__(self):
        self.ainame = 'morse'
        self.max_tokens = int(params.get('morse_max_token', 16384))
        self.model_name = params.get('morse_model', 'deepseek/deepseek-v4.1-flash')
        self.api_url = 'https://inference.trymorse.ai/v1'
        self.api_key = params.get('morse_key', '')

        super().__post_init__()

from dataclasses import dataclass
from videotrans.configure.config import params
from videotrans.translator._openaicompat import OpenAICampat


@dataclass(repr=False)
class Dory2Metal(OpenAICampat):

    def __post_init__(self):
        self.ainame = 'dory2metal'
        self.max_tokens = int(params.get('dory2metal_max_token') or 8192)
        self.model_name = params.get('dory2metal_model', 'dory2-4b')
        self.api_url = params.get('dory2metal_api', 'http://127.0.0.1:8427/v1')
        self.api_key = 'dory2-metal'  # the server needs none, the OpenAI client does
        self.reasoning_effort = 'none'

        super().__post_init__()

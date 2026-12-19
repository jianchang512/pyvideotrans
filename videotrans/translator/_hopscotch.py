from dataclasses import dataclass
from videotrans.configure.config import params
from videotrans.translator._openaicompat import OpenAICampat


@dataclass(repr=False)
class Hopscotch(OpenAICampat):

    def __post_init__(self):
        self.ainame = 'hopscotch'
        self.max_tokens = int(params.get('hopscotch_max_token', 16384))
        self.model_name = params.get('hopscotch_model', 'z-ai/glm-5.3')
        self.api_url = 'https://api.hopscotchlabs.ai/v1'
        self.api_key = params.get('hopscotch_key', '')

        super().__post_init__()

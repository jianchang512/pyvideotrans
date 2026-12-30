from dataclasses import dataclass
from videotrans.configure.config import params
from videotrans.translator._openaicompat import OpenAICampat


@dataclass(repr=False)
class Nodecode(OpenAICampat):

    def __post_init__(self):
        self.ainame = 'nodecode'
        self.max_tokens = int(params.get('nodecode_max_token', 16384))
        self.model_name = params.get('nodecode_model', 'nodecode-cyber-v1')
        self.api_url = 'https://api.nodecode.ai/v1'
        self.api_key = params.get('nodecode_key', '')

        super().__post_init__()

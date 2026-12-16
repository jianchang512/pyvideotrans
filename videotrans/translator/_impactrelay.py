from dataclasses import dataclass
from videotrans.configure.config import params
from videotrans.translator._openaicompat import OpenAICampat


@dataclass(repr=False)
class ImpactRelay(OpenAICampat):

    def __post_init__(self):
        self.ainame = 'impactrelay'
        self.max_tokens = int(params.get('impactrelay_max_token', 16384))
        self.model_name = params.get('impactrelay_model', 'deepseek-v4.1-flash-free')
        self.api_url = 'https://api.impact-relay.com/v1'
        self.api_key = params.get('impactrelay_key', '')

        super().__post_init__()

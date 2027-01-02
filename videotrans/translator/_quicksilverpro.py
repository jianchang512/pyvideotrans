from dataclasses import dataclass
from videotrans.configure.config import params
from videotrans.translator._openaicompat import OpenAICampat


@dataclass(repr=False)
class QuickSilverPro(OpenAICampat):

    def __post_init__(self):
        self.ainame = 'quicksilverpro'
        self.max_tokens = int(params.get('quicksilverpro_max_token', 16384))
        self.model_name = params.get('quicksilverpro_model', 'deepseek-v4.1-flash-1214')
        self.api_url = 'https://api.quicksilverpro.io/v1'
        self.api_key = params.get('quicksilverpro_key', '')

        super().__post_init__()

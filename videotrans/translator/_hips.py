from dataclasses import dataclass

from videotrans.configure.config import params
from videotrans.configure.constants import HIPS_MODELS
from videotrans.translator._openaicompat import OpenAICampat


@dataclass(repr=False)
class HIPS(OpenAICampat):

    def __post_init__(self):
        self.ainame = 'hips'
        self.max_tokens = params.get('hips_max_token', 16384)
        self.model_name = params.get('hips_model', HIPS_MODELS.split(',')[0])
        self.api_url = 'https://ai.hips.com/v1'
        self.api_key = params.get('hips_key', '')

        super().__post_init__()

    def _create_completion(self, kwargs):
        # These models are called without a custom temperature
        model = str(kwargs.get('model', ''))
        if model.startswith('claude-') or model == 'deepseek-v4.1-flash-uncensored-fast':
            kwargs.pop('temperature', None)
        return super()._create_completion(kwargs)

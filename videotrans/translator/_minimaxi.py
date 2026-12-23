
from dataclasses import dataclass
from videotrans.configure.config import params
from videotrans.translator._openaicompat import OpenAICampat

@dataclass(repr=False)
class MiniMax(OpenAICampat):

    def __post_init__(self):
        self.ainame ="minimaxi"
        self.api_key = params.get('minimaxi_key', '')
        self.max_tokens =int(params.get('minimaxi_max_token',8192))
        self.model_name =params.get('minimaxi_text_model', 'MiniMax-M3')
        api_url = params.get('minimaxi_api', 'api.minimax.io')
        if not api_url.startswith('https'):
            api_url = 'https://' +api_url
        if not api_url.endswith('/v1'):
            api_url = api_url.strip('/')+"/v1"
        self.api_url=api_url
        super().__post_init__()

        effort=params.get('minimaxi_reasoning_effort')
        if self.model_name == 'MiniMax-M4':
            # M4 fixes temperature at 1 and cannot disable thinking.
            self.temperature = 1.0
            if effort == 'none':
                effort = 'low'
        if effort!='default':
            self.reasoning_effort=effort
            self.extra_body={"thinking": {"type": "adaptive" if effort !='none' else "disabled"}}


from pathlib import Path
from typing import Union, List, Type

from videotrans.configure.config import logger, settings, params,ROOT_DIR
from videotrans.configure.constants import LLAMA_MODEL_MAP
from videotrans.translator._base import BaseTrans
from videotrans import get_class
from videotrans.translator._constants import (
    GOOGLE_INDEX, MICROSOFT_INDEX, ID_NAME_DICT, SHOW_MODEL_LIST, LLAMA_CPP_INDEX
)
from videotrans.translator._lang_utils import get_source_target_code


def _check_gorm(name='google'):
    import requests
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.5 Mobile/15E148 Safari/604.1',
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8,zh-TW;q=0.7,zh-HK;q=0.6,ja;q=0.5",
            "Cache-Control": "no-cache",
            "Pragma": "no-cache",
            "sec-ch-ua-mobile": "?1",
            "sec-ch-ua-model": "iPhone",
            "sec-ch-ua-platform": "iOS",
            "sec-ch-ua-platform-version": "18.5"
        }
        # 自定义 cookie，规避 google 429
        if Path(f'{ROOT_DIR}/google-cookie.txt').is_file():
            headers['cookie']=Path(f'{ROOT_DIR}/google-cookie.txt').read_text(encoding="utf-8")
        res=requests.get(f"https://translate.google.com/m", timeout=5,verify=settings.get("verify_ssl",False),headers=headers)
        return res.status_code
    except Exception as e:
        logger.exception(f'检测 {name} 翻译失败:{e}', exc_info=True)
    return 0


# 翻译,先根据翻译通道和目标语言，取出目标语言代码
def run(*, translate_type=0,
        text_list=None,
        is_test=False,
        source_code="",
        target_code="",
        uuid=None,is_cuda=False,model_name=None) -> Union[List, str, None]:
    translate_type = int(translate_type)
    real_source_code, real_target_code = get_source_target_code(show_source=source_code,show_target=target_code, translate_type=translate_type)
    kwargs = {
        "text_list": text_list,
        "source_code": real_source_code or 'auto',
        "target_code": real_target_code,
        "common_target_code": target_code,# 记录原始语言代码
        "uuid": uuid,
        "is_test": is_test,
        "is_cuda":is_cuda,
        "translate_type": translate_type,
        "model_name":model_name
    }
    logger.debug(f'字幕翻译前参数:{[{k:v} for k,v in kwargs.items() if k !="text_list"]}')

    # 未设置代理并且检测google失败，则使用微软翻译
    if translate_type == GOOGLE_INDEX:
        _rs=_check_gorm(name='google')
        logger.debug(f'测试Google翻译测试返回status_code={_rs}')
        if _rs == 200:
            from videotrans.translator._google import Google
            return Google(**kwargs).run()


        logger.warning(f'检测google翻译失败:status_code={_rs}，改为使用微软翻译')
        translate_type = MICROSOFT_INDEX
        kwargs['translate_type']=translate_type
    _cls: Union[Type[BaseTrans], None] = get_class(translate_type,"translator",ID_NAME_DICT)
    if _cls is None:
        raise RuntimeError(f'No this Translation Channel:{translate_type}')
    return _cls(**kwargs).run()#type:ignore



# 翻译,先根据翻译通道和目标语言，取出目标语言代码
def get_model_transobj(*, translate_type=0, uuid=None) -> Union[List, str, None]:
    translate_type = int(translate_type)
    # ai渠道下，target_language_name 是语言名称
    # 其他渠道下是语言代码
    # source_code 是原语言代码

    kwargs = {
        "uuid": uuid,
        "translate_type": translate_type
    }


    _cls: Union[Type[BaseTrans], None] = get_class(translate_type,"translator",ID_NAME_DICT)
    if _cls is None:
        raise RuntimeError(f'No this Translation Channel:{translate_type}')

    return _cls(**kwargs)


# 根据模型渠道判断是否需要显示模型下拉列表，若需要则返回 list
def get_model_list(*,translate_type=0):
    if translate_type not in SHOW_MODEL_LIST:return None,None
    model_list,current_model=None,None

    provider = ID_NAME_DICT.get(translate_type)
    win = provider.win if provider else None
    set_key_name = f'{win}_model'
    if win and settings.get(set_key_name) is None and isinstance(params.get(f'{win}_models'), list):
        # Channels with key-scoped dynamic catalogs store models in params without
        # merging models selected under unrelated translation channels.
        selected = (params.get(set_key_name) or '').strip()
        models = [m.strip() for m in params.get(f'{win}_models', []) if isinstance(m, str) and m.strip()]
        if not models and selected:
            models = [selected]
        return models, (selected if selected and selected in models else None)

    current_model = params.get("translate_model_name")
    if translate_type==LLAMA_CPP_INDEX:
        model_list = list(LLAMA_MODEL_MAP.keys())

    elif isinstance(settings.get(set_key_name),str):
        model_list=settings.get(set_key_name).strip().split(',')
    # 被设置为默认的模型

    if isinstance(params.get(set_key_name),str):
        current_model=params.get(set_key_name).strip()

    # 保存上次使用的模型
    _last_translate_model_name=params.get('translate_model_name')
    if _last_translate_model_name and model_list and _last_translate_model_name in model_list:
        current_model=_last_translate_model_name
    return model_list,current_model if current_model and model_list and current_model in model_list else None
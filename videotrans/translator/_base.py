import re
import time,os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Union

from tenacity import RetryError

from videotrans import translator
from videotrans.configure._paths import ROOT_DIR
from videotrans.configure.base import BaseCon
from videotrans.configure.config import tr, settings, logger, TEMP_ROOT
from videotrans.task.taskcfg import SrtItem
from videotrans.util._srt_parse import srt_str_to_listdict
from videotrans.util.help_srt import get_subtitle_from_srt,cleartext
from videotrans.util.help_misc import get_md5, serial, get_prompt


_LINE_INDEX = re.compile(r'^\s*\[\s*(\d{1,3})\s*]\s?')
_SRT_HEADER_RE = re.compile(r'(?m)^(\d+)[ \t]*\r?\n([^\r\n]+-->[^\r\n]+?)[ \t]*\r?$')


def _align_indexed_lines(lines: list[str], batch_size: int) -> list[str]:
    """仅在编号明确为从零开始且无歧义时，按批次内的编号还原译文位置。"""
    indexed = {}
    for line in lines:
        match = _LINE_INDEX.match(line)
        if not match:
            return lines
        index = int(match.group(1))
        if index >= batch_size or index in indexed:
            return lines
        indexed[index] = line
    if 0 not in indexed:
        return lines
    return [indexed.get(index, '') for index in range(batch_size)]


@dataclass(repr=False)
class BaseTrans(BaseCon):
    # 翻译渠道
    translate_type: int = 0
    # 存放待翻译的字幕列表字典
    text_list: List[SrtItem] = None
    # 唯一任务id
    uuid: Optional[str] = None
    # 测试时不使用缓存
    is_test: bool = False
    # 原始语言代码
    source_code: str = ""
    # 目标语言代码
    target_code: str = ""
    # 目标语言通用代码，对应 LANG_CODE 键
    common_target_code:str=''

    # 翻译API 地址
    api_url: str = field(default="")
    api_key:str=""
    # 模型名
    model_name: str = field(default="")
    # 同时翻译的字幕行数量
    trans_thread: int = 5
    # 翻译后暂停秒
    wait_sec: float = float(settings.get('translation_wait', 0))
    local_dir: str = None
    is_cuda:bool=False

    #  是AI翻译渠道并且选中了以完整srt格式字幕发送
    aisendsrt: bool = False
    ainame:str=None
    prompt: str = None
    temperature:float=1.0
    max_tokens:int=8192
    reasoning_effort:str=None
    extra_body:Union[dict,None]=None

    def __post_init__(self):
        super().__post_init__()
        Path(TEMP_ROOT + f'/translate_cache').mkdir(parents=True, exist_ok=True)
        self.aisendsrt = settings.get('aisendsrt', False) and self.translate_type in translator.AI_TRANS_CHANNELS

    # 当是AI翻译渠道并且选中了`发送完整字幕`：data是  SRT格式字幕字符串
    # 当传统翻译渠道或未选`发送完整字幕`：data是 多行字幕文本字符串
    def _item_task(self, data: str,prev_text=None,next_text=None)->str:
        raise NotImplementedError()

    # 实际操作 run  -> run_text|run_srt -> _item_task
    def run(self) -> List[SrtItem]:
        self.trans_thread = int(settings.get('aitrans_thread', 20)) if self.aisendsrt else int(settings.get('trans_thread', 5))
        logger.debug(f'{self=}')
        try:
            if hasattr(self, '_download'):
                self.signal(text=tr("check or download models"))
                self._download()
                self.signal(text=tr("Transation subtitles"))
            if not self.aisendsrt:
                # 是文字列表  [str,...]
                source_text = [t['text'].replace("\n", " ") for t in self.text_list]
                return self._run_text(
                    [source_text[i:i + self.trans_thread] for i in range(0, len(source_text), self.trans_thread)])
            # 是srt格式字幕列表 [SrtItem,...]
            return self._run_srt(
                    [self.text_list[i:i + self.trans_thread] for i in range(0, len(self.text_list), self.trans_thread)])        
        except RetryError as e:
            raise e.last_attempt.exception()
        except (OSError,FileNotFoundError) as e:
            _e=str(e)
            if self.local_dir and ("no file named model.safetensors" in _e or os.path.basename(self.local_dir) in _e):
               from videotrans.configure.excepts import DownloadModelsError
               raise  DownloadModelsError(tr('model incomplete error',self.local_dir,tr('Help document'))+f'\n{self=}')
            raise
        finally:
            if hasattr(self, '_unload'):
                self._unload()


    def _run_text(self, split_source_text: List[List[str]]):
        # 传统翻译渠道或AI翻译渠道以按行形式翻译
        """
        split_source_text=[
            ["字幕文本1","字幕文本2",...],
            ["字幕文本1","字幕文本2",...],
            ["字幕文本1","字幕文本2",...],
            ...
        ]
        """

        target_list = []
        logger.debug(f'以纯文本行形式翻译，每次翻译{self.trans_thread}行，翻译后暂停{self.wait_sec}s')
        
        for i, it in enumerate(split_source_text):
            """ it=['你好啊我的朋友','第二行']  此时 _item_task 接收的是 list[str] """
            if self._exit(): return
            self.signal(text=tr('starttrans') + f' {i} ')
            result = self._get_cache(it)
            if not result:
                prev_text,next_text=None,None
                if i>0:
                    prev_text="\n".join(split_source_text[i-1][-3:])
                if i<len(split_source_text)-1:
                    next_text="\n".join(split_source_text[i+1][:3])

                result =  self._item_task("\n".join( [ f'[{j}] {t}' for j,t in enumerate(it)] ),prev_text=prev_text,next_text=next_text )
                result = result or ''
                self._set_cache(it, result)

            sep_res = result.strip().split("\n")
            logger.debug(f'原始行数:{len(it)=},翻译后行数:{len(sep_res)=}')
            sep_res = _align_indexed_lines(sep_res, len(it))
            for x, result_item in enumerate(sep_res):
                text = _LINE_INDEX.sub('', result_item.strip())
                if x < len(it):
                    target_list.append(text)
                    self.signal(text=text + "\n", type='subtitle')
                elif text:
                    target_list[-1]+=' '+text
                    logger.warning(f'译文行数多于原始行数，将多出的并入最后一行: {text=}')

            # 行数不匹配填充空行
            _diff=len(it) - len(sep_res)
            if _diff>0:
                logger.debug(f'译文行数少于原文{_diff}行，补充空白行: \n{it=}\n{sep_res=}')
                tmp = ["" for x in range(_diff)]
                target_list += tmp
            time.sleep(self.wait_sec)
        _target_len=len(target_list)
        _text_len=len(self.text_list)
        for i in range(_target_len):
            if i < _text_len:
                self.text_list[i]['text']=target_list[i]
        if _text_len>_target_len:
            for i in range(_target_len,_text_len):
                self.text_list[i]['text']=''
                logger.warning(f'第{i}条字幕缺失译文，置为空')
        _empty_line = 0
        for item in self.text_list:
            if not item['text'].strip():
                _empty_line += 1
        if self.text_list and _empty_line >= len(self.text_list):
            from videotrans.configure.excepts import TranslateSrtError
            raise TranslateSrtError(tr("Translate result is empty") + f'\n{self=}')
        return self.text_list


    def _on_invalid_srt_batch(self, reason: str):
        from videotrans.configure.excepts import TranslateSrtError
        raise TranslateSrtError(reason)

    def _validate_srt_batch(self, batch: List[SrtItem], source_srt: str, translated_srt: str) -> List[SrtItem]:
        expected_headers = _SRT_HEADER_RE.findall(source_srt)
        actual_headers = _SRT_HEADER_RE.findall(translated_srt)
        cues = srt_str_to_listdict(translated_srt)
        if (
            not cues
            or len(cues) != len(batch)
            or actual_headers != expected_headers
            or any(src['text'].strip() and not dst['text'].strip() for src, dst in zip(batch, cues))
        ):
            self._on_invalid_srt_batch(
                tr("Translate result is empty")
                if not translated_srt.strip()
                else "Translated SRT batch must preserve original cue count, cue numbers, and timestamps with non-empty text."
            )
        for src, dst in zip(batch, cues):
            dst['line'] = src['line']
        return cues

    # 发送完整字幕格式内容进行翻译
    # 此时 _item_task 接收的是 srt 格式的字符串
    def _run_srt(self, split_source_text: List[List[SrtItem]]):
        """
        split_source_text=[
            [{text:"",start_time:"",line:""},{...},...]
            ...
        ]
        """
        logger.debug(f'以SRT字幕块翻译，每次翻译 {self.trans_thread} 条字幕块，翻译后暂停{self.wait_sec}s')
        from videotrans.configure.excepts import TranslateSrtError
        raws_list = []
        for i, it in enumerate(split_source_text):
            if self._exit(): return
            self.signal(text=tr('starttrans') + f' {i} ')
            # 组成合法的srt格式字符串
            srt_str = "\n\n".join(
                [f"{srt_dict['line']}\n{srt_dict['time']}\n{srt_dict['text'].strip()}" for srt_dict in it])
            prev_text,next_text=None,None
            if i>0:
                prev_text="\n\n".join(
                [f"{srt_dict['line']}\n{srt_dict['time']}\n{srt_dict['text'].strip()}" for srt_dict in split_source_text[i-1][-3:]])
            if i<len(split_source_text)-1:
                next_text="\n\n".join(
                [f"{srt_dict['line']}\n{srt_dict['time']}\n{srt_dict['text'].strip()}" for srt_dict in split_source_text[i+1][:3]])

            cues = None
            result = self._get_cache(srt_str)
            if result:
                try:
                    cues = self._validate_srt_batch(it, srt_str.strip(), result)
                except Exception as exc:
                    logger.warning(f'Discarding invalid cached SRT batch {i}: {exc}')
                    result = None
            if not result:
                result = self._item_task(srt_str.strip(),prev_text,next_text)
                if not result or not result.strip():
                    raise TranslateSrtError(tr("Translate result is empty")+f'\n{self=}')
                cues = self._validate_srt_batch(it, srt_str.strip(), result)
                self._set_cache(srt_str, result)

            self.signal(text=result, type='subtitle')
            raws_list.extend(cues)
            time.sleep(self.wait_sec)

        _empty_line = 0
        for it in raws_list:
            if not it['text'].strip():
                _empty_line += 1
        if _empty_line >= len(raws_list):
            raise TranslateSrtError(tr("Translate result is empty")+f'\n{self=}')
        logger.debug(f'原始字幕行数：{len(self.text_list)}, 翻译后行数:{len(raws_list)}')
        return raws_list

    # 若需下载模型，子类应实现，下载到 ｛ROOT_DIR｝/models 目录内
    def _download(self):
        pass

    def _set_cache(self, it, res_str):
        if not res_str.strip(): return
        file_cache = TEMP_ROOT + f'/translate_cache/{self._get_key(it)}.txt'
        Path(file_cache).write_text(res_str, encoding='utf-8')

    def _get_cache(self, it) -> Union[str,None]:
        if self.is_test: return
        file_cache = TEMP_ROOT + f'/translate_cache/{self._get_key(it)}.txt'
        if Path(file_cache).exists():
            logger.debug(f'本次跳过翻译，使用缓存')
            return Path(file_cache).read_text(encoding='utf-8')
        return

    def _get_key(self, it) -> str:
        it=serial(it)
        cache_context = ''
        if self.prompt or self.ainame:
            effective_prompt = self._get_prompt() if self.ainame else ''
            cache_context = f'-{self.prompt or ""}-{effective_prompt}'
        return get_md5(f'{self.translate_type}-{self.api_url}-{self.aisendsrt}-{self.model_name}-{self.source_code}-{self.target_code}-{it}-{settings.get("ultimate_mini")}{cache_context}')

    # 组装提示词 SRT
    def _get_prompt(self,text:str=None,prev_text:str=None,next_text:str=None):
        if not self.text_list: return '' # LLM  error correction or LLM re-segment
        lang_prompt=context_info=last_prompt=''
        lang_prompt_file=f'{ROOT_DIR}/videotrans/prompts/language_prompts/{self.common_target_code}.txt'
        if Path(lang_prompt_file).exists():
            # 本语言格式要求
            lang_prompt=Path(lang_prompt_file).read_text(encoding='utf-8')
        if settings.get('ultimate_mini'):
            # 极致精简
            last_prompt=Path(f'{ROOT_DIR}/videotrans/prompts/fragment/last_prompt.txt').read_text(encoding="utf-8")
        if prev_text or next_text:
            # 前后相邻字幕
            context_info+='<CONTEXT>'
            if prev_text:
                context_info+=f'\nPREV: \n{prev_text}\n'
            if next_text:
                context_info+=f'\nNEXT: \n{next_text}\n'
            context_info+='</CONTEXT>'
        prompt=get_prompt(ainame=self.ainame,aisendsrt=self.aisendsrt).replace('{lang}',self.target_code).replace('{lang_prompt}',lang_prompt).replace('{last_prompt}',last_prompt).replace('{batch_input}', f'{text}').replace('{context_info}',context_info)
        logger.debug(f'_get_prompt:{self.ainame=},{self.aisendsrt=},{self.target_code=},{lang_prompt=},{last_prompt=},{context_info=}')
        return prompt

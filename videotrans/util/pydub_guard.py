# pydub_guard.py
from pydub import AudioSegment

_original_export = AudioSegment.export

# WAV(RIFF) 的硬上限：form_length = 36 + data_bytes 必须能放进 32-bit unsigned
MAX_WAV_DATA_BYTES = 0xFFFFFFFF - 36


def _safe_export(self, out_f=None, format="mp3", **kwargs):
    if format != "wav":
        return _original_export(self, out_f=out_f, format=format, **kwargs)

    # 估算 PCM 数据量
    sample_width = 2  # pydub 默认 16-bit PCM
    data_bytes = int(self.duration_seconds * self.frame_rate) * sample_width * self.channels

    if data_bytes <= MAX_WAV_DATA_BYTES:
        # 未超限，走原路径
        return _original_export(self, out_f=out_f, format=format, **kwargs)

    # ---------- 超限：改用 soundfile 写入 RF64 格式 ----------
    import soundfile as sf
    import numpy as np
    from pathlib import Path

    # 解析输出路径（兼容 out_f 是文件路径或文件对象的情况）
    if out_f is not None:
        # 如果调用方传了 out_f，优先使用它
        path = out_f.name if hasattr(out_f, "name") else out_f
    else:
        # pydub 允许不传 out_f，此时通常返回 BytesIO，但大文件场景建议显式传路径
        raise ValueError(
            "[pydub_guard] 导出超过 4 GiB 的 WAV 时，必须显式提供 out_f（文件路径）。"
        )

    path = Path(path).with_suffix(".wav")  # 确保后缀为 .wav，RF64 文件通常也用 .wav

    # 将 AudioSegment 转为 soundfile 可接受的 numpy 数组
    # get_array_of_samples() 返回一维数组；需要根据通道数 reshape
    samples = np.array(self.get_array_of_samples(), dtype=np.int16)

    if self.channels > 1:
        samples = samples.reshape(-1, self.channels)

    # 写入 RF64 格式（突破 4 GiB 限制）
    sf.write(
        str(path),
        samples,
        samplerate=self.frame_rate,
        format="RF64",       # RF64 是 WAV 的扩展，兼容 64-bit 大小字段
        subtype="PCM_16",    # 与 pydub 默认的 16-bit PCM 保持一致
    )

    return str(path)
from pydub import AudioSegment

# WAV(RIFF) 的硬上限：form_length = 36 + data_bytes 必须能放进 32-bit unsigned
MAX_WAV_DATA_BYTES = 0xFFFFFFFF - 36

# 如果已经被打过补丁，就不再重复包装
if not getattr(AudioSegment.export, "_pydub_guard_patched", False):
    _original_export = AudioSegment.export

    def _safe_export(self, out_f=None, format="mp3", **kwargs):
        if format != "wav":
            return _original_export(self, out_f=out_f, format=format, **kwargs)

        # 估算 PCM 数据量（pydub 默认 16-bit PCM）
        sample_width = 2
        data_bytes = int(self.duration_seconds * self.frame_rate) * sample_width * self.channels

        if data_bytes <= MAX_WAV_DATA_BYTES:
            return _original_export(self, out_f=out_f, format=format, **kwargs)

        # ---------- 超限：改用 soundfile 写入 RF64 格式 ----------
        import soundfile as sf
        import numpy as np

        if out_f is None:
            raise ValueError(
                "[pydub_guard] 导出超过 4 GiB 的 WAV 时必须显式提供 out_f（文件路径或文件对象）。"
            )

        samples = np.asarray(self.get_array_of_samples(), dtype=np.int16)
        if self.channels > 1:
            samples = samples.reshape(-1, self.channels)

        if hasattr(out_f, "write"):
            # 文件对象：soundfile 支持直接写入文件对象
            sf.write(out_f, samples, samplerate=self.frame_rate,
                     format="RF64", subtype="PCM_16")
            return out_f

        # 路径：分块写入，避免一次性再复制一份巨大数组造成内存峰值
        chunk_frames = self.frame_rate * 60  # 每块 60 秒
        with sf.SoundFile(str(out_f), mode="w",
                          samplerate=self.frame_rate,
                          channels=self.channels,
                          format="RF64", subtype="PCM_16") as f:
            for i in range(0, len(samples), chunk_frames):
                f.write(samples[i:i + chunk_frames])

        return str(out_f)

    # 替换
    _safe_export._pydub_guard_patched = True
    AudioSegment.export = _safe_export
from collections import OrderedDict
from pathlib import Path
from typing import Dict, Tuple

import librosa
import numpy as np


class AnalysisService:
    def __init__(self, max_audio_cache: int = 5, max_spec_cache: int = 20):
        self.max_audio_cache = max_audio_cache
        self.max_spec_cache = max_spec_cache
        self.audio_cache: OrderedDict[str, Tuple[np.ndarray, int]] = OrderedDict()
        self.spec_cache: OrderedDict[str, np.ndarray] = OrderedDict()

    def _touch_cache(self, cache: OrderedDict, key, value, max_size: int):
        # 维护简易 LRU：每次命中/写入都放到末尾，超限时淘汰最旧项。
        cache[key] = value
        cache.move_to_end(key)
        while len(cache) > max_size:
            cache.popitem(last=False)

    def load_audio(self, wav_path: Path) -> Tuple[np.ndarray, int]:
        key = str(wav_path.resolve())
        if key in self.audio_cache:
            # 命中缓存时不重复解码音频文件。
            self.audio_cache.move_to_end(key)
            return self.audio_cache[key]
        y, sr = librosa.load(key, sr=None)
        self._touch_cache(self.audio_cache, key, (y, sr), self.max_audio_cache)
        return y, sr

    def stft_db(self, wav_path: Path, n_fft: int, win_length: int, hop_length: int) -> Tuple[np.ndarray, int]:
        key = f"{wav_path.resolve()}::{n_fft}:{win_length}:{hop_length}"
        if key in self.spec_cache:
            # 参数相同直接复用频谱结果，避免重复 STFT 计算。
            self.spec_cache.move_to_end(key)
            y, sr = self.load_audio(wav_path)
            return self.spec_cache[key], sr

        y, sr = self.load_audio(wav_path)
        spec = librosa.amplitude_to_db(
            np.abs(librosa.stft(y, n_fft=n_fft, win_length=win_length, hop_length=hop_length)),
            ref=np.max,
        )
        self._touch_cache(self.spec_cache, key, spec, self.max_spec_cache)
        return spec, sr

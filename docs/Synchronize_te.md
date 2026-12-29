# ఆడియో-వీడియో Timeline Alignment యొక్క పని విధానం

> *2026-12-28 పునర్నిర్మాణం*
> వీడియో Speed-upను జోడించారు; ప్రస్తుత Video Speed Change = Video Slowdown [or మరియు] Video Speed-up

---


ఈ డాక్యుమెంట్ pyVideoTransలోని “Dubbing, Subtitle, Video Alignment” Module (`videotrans/task/_rate.py` / `SpeedRate`) యొక్క అమలును వివరిస్తుంది. అనువదించిన Dubbing Audioను అసలు Video Timelineకు ఖచ్చితంగా Align చేసి, చివరకు సాగే Audio-Video Sync కలిగిన కొత్త వీడియోను రూపొందించడం దీని పని.

---

## విషయ సూచిక

- [1. సమస్య నేపథ్యం మరియు ప్రధాన Design సూత్రం](#1-సమస్య-నేపథ్యం-మరియు-ప్రధాన-design-సూత్రం)
- [2. ప్రధాన సవాళ్లు మరియు ముఖ్యమైన పరిష్కారాలు](#2-ప్రధాన-సవాళ్లు-మరియు-ముఖ్యమైన-పరిష్కారాలు)
- [3. Alignment Strategies అవలోకనం](#3-alignment-strategies-అవలోకనం)
- [4. Data Preprocessing](#4-data-preprocessing-మొదటిచివరి-segments-అనుసంధానం-మరియు-మొదటి-segmentను-zero-చేయడం)
- [5. Speed Adjustment Modes వివరణ](#5-speed-adjustment-modes-వివరణ)
  - [5.1 Mode 1: Audio మాత్రమే Speed-up](#51-mode-1-audio-maatrame-speed-up)
  - [5.2 Mode 2: Video మాత్రమే Speed Adjustment](#52-mode-2-video-maatrame-speed-adjustment)
  - [5.3 Mode 3: Audio Speed-up + Video Adjustment (Coordinated Closed Loop)](#53-mode-3-audio-speed-up--video-adjustment-coordinated-closed-loop)
  - [5.4 Mode 4: Speed Change లేకుండా Concatenation](#54-mode-4-speed-change-lekunda-concatenation)
- [6. Video Speed Adjustment మరియు నిజ Duration Compensation (దశ 1)](#6-video-speed-adjustment-మరియు-నిజ-duration-compensation-దశ-1)
- [7. ఆడియో ఖచ్చిత Speed Adjustment (దశ 2)](#7-ఆడియో-ఖచ్చిత-speed-adjustment-దశ-2)
- [8. Final Audio Concatenation మరియు Frame Freeze Compensation](#8-final-audio-concatenation-మరియు-frame-freeze-compensation)
- [9. TtsSpeedRate: Subtitle-only Dubbing Scenario](#9-tssspeedrate-subtitle-only-dubbing-scenario)
- [10. Environment Configuration మరియు Encoding Parameters](#10-environment-configuration-మరియు-encoding-parameters)
- [Appendix: పూర్తి Two-stage Execution Flow](#appendix-పూర్తి-two-stage-execution-flow)

---

## 1. సమస్య నేపథ్యం మరియు ప్రధాన Design సూత్రం

వీడియో అనువాద వర్క్‌ఫ్లోలో, TTS ద్వారా సృష్టించిన Dubbing Duration తరచుగా అసలు Videoలోని Speaker Subtitle Durationతో సరిపోదు:
- **అసలు Subtitle**: ఉదాహరణకు Chinese Original Audio `0:03.000 ~ 0:06.000` (Duration 3.0 sec).
- **అనువదించిన Dubbing**: ఉదాహరణకు English Translation Dubbingకు నిజంగా `4.5 sec` పట్టవచ్చు.
- **Conflict**: నేరుగా Merge చేస్తే Dubbing 1.5 sec ఎక్కువగా ఉంటుంది; దీని వల్ల Frame Delay, వాక్యాల Overlap లేదా తీవ్రమైన Audio-Video Asynchronization ఏర్పడుతుంది.

### ప్రధాన Design సూత్రం: ముందుగా వీడియో, తర్వాత ఆడియో; Closed-loopలో తేడాను తొలగించడం
సాంప్రదాయ పద్ధతులు Video మరియు Audio రెండింటినీ Theoretical Value ప్రకారం Speed Change చేస్తాయి. అయితే **FFmpegతో Video Slowdownను Millisecond ఖచ్చితత్వంతో చేయలేరు (GOP మరియు Frame Timestamp పరిమితుల వల్ల ఒక్కో Segmentలో పలు లేదా వందల Milliseconds Error ఉంటుంది); Segments పెరిగేకొద్దీ Long Videoలో Audio-Video Drift కూడుకుంటుంది**.

కొత్త Implementationలో **Two-stage Pipeline** ఉపయోగించారు:
1. **దశ 1 (Video Speed Adjustment [Slowdown/Speed-up])**: ముందుగా Video Segmentsను Slow లేదా Fast చేసి, Segment తయారైన వెంటనే **తయారైన Video యొక్క నిజమైన Physical Duration (`actual_duration`)ను Probe చేసి చదవాలి**.
2. **దశ 2 (Audio Speed Adjustment)**: **నిజంగా రికార్డ్ అయిన Video Duration**ను Audio Speed-up Targetగా ఉపయోగించి, `pyrubberband` High-precision Time-Stretch Algorithmతో చివరి Audio-Video Errorను సున్నాకి తీసుకురాలి.

---

## 2. ప్రధాన సవాళ్లు మరియు ముఖ్యమైన పరిష్కారాలు

| సవాలు | లక్షణం | Optimized పరిష్కారం |
|------|---------|-------------|
| **FFmpeg Cutting/PTS Error** | Frame boundaries కారణంగా PTS Speed Change పరిమితమవుతుంది; ఒక్క Segmentలో 20~200ms Drift ఉండవచ్చు; ఇది కూడికగా పెద్ద Timing Gapకు కారణమవుతుంది | **ముందుగా వీడియో, తర్వాత ఆడియో**: Video Speed Change తర్వాత `get_video_duration`తో Physical Durationను Probe చేసి, నిజ Duration ఆధారంగా Audioను ఖచ్చితంగా Stretch చేయండి. |
| **ప్రారంభ Blank Segment Drift** | అసలు Video మొదటి కొన్ని Secondsలో Speech లేకపోవచ్చు; Subtitle 0 sec నుంచి మొదలవకపోతే మొదటి వాక్యంలో Offset ఏర్పడుతుంది | **మొదటి Segmentను బలవంతంగా Zero చేయండి**: మొదటి Subtitle `start_time`ను 0గా మార్చి Gapను Absorb చేసి, Concatenationకు ముందు Left Offset కోసం Silenceను పునఃస్థాపించండి. |
| **Subtitles మధ్య Wasteful Silence** | Subtitles మధ్య కొన్ని లేదా వేల Milliseconds Pause Gap ఉండవచ్చు | **Timeline Segmentsను ఒకదానికొకటి అనుసంధానించండి**: ప్రతి Subtitle `end_time`ను తదుపరి `start_time` వరకు పొడిగించి, Idle Intervalను ఉపయోగించి Speed-up Distortionను తగ్గించండి. |
| **Dubbing మొత్తం Video Durationను మించినప్పుడు** | చివరి వాక్యం ఎక్కువగా లేదా మొత్తం Duration అసలు Video Durationను మించిపోతుంది | **Frame Freezeతో పొడిగించండి (`tpad`)**: అసలు Video చివరి Frameను Clone చేసి Durationను పొడిగించండి; చివరి Audio Cut లేదా Video Black Frameను నివారించండి. |

---

## 3. Alignment Strategies అవలోకనం

UIలో మూడు ప్రధాన Flagsను Configure చేయవచ్చు: `should_audiorate` (Audio Speed-up), `should_videorate` (Video Slowdown), మరియు `should_video_speedup` (Video Speed-up).

| Mode | `should_audiorate` | `should_videorate or should_video_speedup` | ప్రధాన లాజిక్ మరియు Execution Flow |
|------|:---:|:---:|------|
| **Audio మాత్రమే Speed-up** | ✅ | ✗ | Videoకు ఎలాంటి Processing చేయదు; Dubbing Duration Subtitle Intervalను మించినప్పుడు Audioను Subtitle Durationకు Speed-up చేస్తుంది (`max_audio_speed_rate`చే Upper Limit). |
| **Video మాత్రమే Speed Adjustment** | ✗ | ✅ | Audio Speed మార్చదు; Dubbing Lengthకు సరిపడేలా Video Segmentsను Slow లేదా Fast చేస్తుంది (`max_video_pts_rate`చే Upper Limit). |
| **Coordinated Processing (సిఫార్సు)** | ✅ | ✅ | **Duration తేడాను పావు భాగాలుగా విభజించడం**: Videoను మధ్యస్థ Point వరకు Slow చేయి -> నిజ Video Durationను Probe చేయి -> ఆ నిజ Durationకు Audioను ఖచ్చితంగా Speed-up చేయి. |
| **Speed Change లేకుండా Concatenation** | ✗ | ✗ | Audio లేదా Video Speed మార్చదు; Timestampల ఆధారంగా Silenceని Insert చేసి నేరుగా Concatenate చేస్తుంది; Middle Silenceను Remove చేయడం లేదా Subtitle Timelineను Align చేయడం మద్దతు ఉంటుంది. |

---

## 4. Data Preprocessing: మొదటి/చివరి Segments అనుసంధానం మరియు మొదటి Segmentను Zero చేయడం

`_prepare_data()`లో అసలు Subtitle Timeline మరియు Dubbingను Normalize చేసి Clean చేస్తుంది:

### 4.1 మొదటి Segmentను బలవంతంగా Zero చేయడం (`audio0_left_pad`)
మొదటి (Index 0) Subtitle Start Time 0ను మించినప్పుడు (ఉదాహరణకు అసలు Videoలో మొదటి 2.5 Seconds Speech లేదు), System ఆ Subtitle Start Timeను బలవంతంగా 0గా మార్చి Offsetను రికార్డ్ చేస్తుంది:
```python
if self.queue_tts[0]['start_time'] > 0:
    self.audio0_left_pad = self.queue_tts[0]['start_time']
    self.queue_tts[0]['start_time'] = 0
```
**ప్రభావం**: ప్రారంభంలోని చిన్న Gapను Absorb చేస్తుంది. దీనివల్ల మొదటి Video Segment 0 sec నుంచి Seamlessగా మొదలవుతుంది మరియు ప్రారంభంలోని Non-speech Frame మిస్ కాకుండా ఉంటుంది. Final Audio Concatenationలో మొదటి Audio నిజ Duration ఆధారంగా Left Silenceను Intelligentగా పునఃస్థాపిస్తుంది.

### 4.2 Subtitle Gapsను తొలగించడం (Segmentsను అనుసంధానం)
Speed-up చాలా తీవ్రంగా కాకుండా ఉండేందుకు ప్రతి Subtitle End Timeను తదుపరి Subtitle Start Timeతో Seamlessగా అనుసంధానిస్తుంది:
```python
if i < len(self.queue_tts) - 1:
    next_sub = self.queue_tts[i + 1]
    current['end_time'] = next_sub['start_time']
    current['end_time_source'] = next_sub['start_time']
```
చివరి Subtitle End Timeను నేరుగా మొత్తం Video Duration `self.raw_total_time`కు Anchor చేస్తుంది. దీనివల్ల వాక్యాల మధ్య ఉన్న Pause/Silence Intervalను పూర్తిగా ఉపయోగించగలరు.

### 4.3 లేని Dubbing కోసం Placeholder
ఏదైనా Subtitleకు Dubbing File లేకపోతే, System అదే Durationతో సమానమైన Silence Fileను స్వయంచాలకంగా సృష్టించి Pipeline Interruptను నివారిస్తుంది.

---

## 5. Speed Adjustment Modes వివరణ

### 5.1 Mode 1: Audio మాత్రమే Speed-up
- **Trigger Condition**: `should_audiorate=True` and `should_videorate=False` and `should_video_speedup=False`.
- **Target Calculation**:
  Dubbing Duration `dubb_duration > source_duration` అయితే:
  $$\text{ratio} = \frac{\text{dubb\_duration}}{\text{source\_duration}}$$
  $\text{ratio} > \text{max\_audio\_speed\_rate}$ (Default 50) అయితే Target Durationను $\frac{\text{dubb\_duration}}{\text{max\_audio\_speed\_rate}}$కు Limit చేస్తుంది. లేకపోతే Target Duration నేరుగా Subtitle Interval Duration `source_duration` అవుతుంది.
- **Task Registration**: `_calculate_adjustments()`లో `self.audio_data`ను Fill చేసి, తర్వాత Audio Speed Adjustmentను Parallelగా అమలు చేస్తుంది.

### 5.2 Mode 2: Video మాత్రమే Speed Adjustment (Slowdown/Speed-up)
- **Trigger Condition**: `should_audiorate=False` and (`should_videorate=True` or `should_video_speedup=True`).
- **Target Calculation**:
  Video Target Duration $\text{video\_target} = \text{dubb\_duration}$.
  $$\text{PTS} = \frac{\text{video\_target}}{\text{source\_duration}}$$
  PTSను `max_video_pts_rate` (Default 10) పరిధిలోపల Limit చేస్తుంది.
- **Execution**: Segmentలను మాత్రమే Slow లేదా Fast చేసి Videoను Concatenate చేస్తుంది. `self.audio_data`లో Task Register చేయదు. Audio Original Speedలో ఉంటుంది; Long Videoలో ప్రతి Segmentలోని కొన్ని Milliseconds Errors కూడకుండా ఉండేందుకు Probe చేసిన Segment Duration (`actual_duration`) ఆధారంగా Placement చేస్తుంది.

### 5.3 Mode 3: Audio Speed-up + Video Speed Adjustment (Slowdown/Speed-up) (Coordinated Mode)
ఇది అత్యధిక Precision మరియు Audio/Video Quality మధ్య అత్యుత్తమ Balance ఇచ్చే Mode.

#### దశ 1: Theoretical Distribution
`dubb_duration > source_duration` అయినప్పుడు Audio మరియు Video **Duration తేడాలో సగాన్ని ఒక్కోటి భరిస్తాయి**:
$$\text{diff} = \text{dubb\_duration} - \text{source\_duration}$$
$$\text{video\_target} = \text{round}\left(\text{source\_duration} + \frac{\text{diff}}{2}\right)$$
$$\text{PTS} = \frac{\text{video\_target}}{\text{source\_duration}}$$

#### దశ 2: Video Speed Adjustment మరియు నిజ Duration Probe
`video_target` ఆధారంగా Video Segmentsను Cut చేసి Speed Adjust చేస్తుంది; నిజమైన Cut Segment Duration `_actual_duration`ను పొందుతుంది.

#### దశ 3: Dynamicగా Audio Speed-up Taskను రూపొందించడం
`_video_speeddown` పూర్తి అయిన తర్వాత, Probe చేసిన **నిజమైన Segment Duration**ను ఉపయోగించి Audio Target Durationను మళ్లీ రాస్తుంది:
```python
self.audio_data.append({
    "filename": self.queue_tts[i]['filename'],
    "dubb_time": self.queue_tts[i]['dubb_time'],  # 变速前实际配音时长
    "target_time": _actual_duration               # 变速后精确目标 = 实际视频切片物理时长
})
```
దీనివల్ల Audio Speed Adjustment Execution Phaseలో ప్రవేశించే ముందు, Video Speed Adjustment వల్ల వచ్చిన Jitter లేదా Error తొలగిపోతుంది.

### 5.4 Mode 4: Speed Change లేకుండా సాధారణ Concatenation
- **Trigger Condition**: రెండు Options కూడా సెలెక్ట్ కాకపోతే `_run_no_rate_change_mode()`ను Invoke చేస్తుంది.
- **Feature Support**:
  1. `remove_silent_mid=False` అయినప్పుడు: వాక్యాల మధ్య Gapను Preserve చేసి, Silence Segmentsను సృష్టించి Fill చేస్తుంది.
  2. `remove_silent_mid=True` అయినప్పుడు: వాక్యాల మధ్య Blank Gapను Remove చేసి Compactగా Concatenate చేస్తుంది.
  3. `align_sub_audio=True` అయినప్పుడు: Subtitle Timelineలోని Start మరియు End Pointsను Reverseగా Adjust చేసి, వాటిని Dubbing Audio నిజంగా కనిపించే Zeitpunktుతో పూర్తిగా Align చేస్తుంది.
  4. Dubbing మొత్తం Duration Video మొత్తం Durationను మించినప్పుడు, `_video_extend`ను Invoke చేసి చివరి Frameను Freeze చేయి Extend చేస్తుంది.

---

## 6. Video Speed Adjustment మరియు నిజ Duration Compensation (దశ 1)

Video Cutting మరియు Speed Adjustment Taskను `_cut_video_get_duration` అమలు చేస్తుంది; `ProcessPoolExecutor` ద్వారా Multiprocessing Parallelగా నడుస్తుంది:

```python
cmd = [
    '-y',
    '-ss', ss_time,
    '-t', f'{source_duration_s:.6f}',
    '-i', input_video_path,
    '-an',
    '-c:v', 'libx264',
    '-g', '1',                        # GOP=1 保证关键帧精确
    '-preset', preset,
    '-crf', crf,
    '-pix_fmt', 'yuv420p'
]
cmd.extend(fps_mode)                  # CFR 或 VFR 模式
cmd.append(os.path.basename(task['filename']))
```

### 6.1 Failure-safe Fallback Mechanism
Output File లేకపోతే లేదా Size 1024 Bytes కన్నా తక్కువగా ఉంటే, System స్వయంచాలకంగా Fallback Modeకు మారుతుంది; స్పష్టమైన `-vf setpts=PTS` చేర్చి Speed Change లేకుండా మళ్లీ Cutting చేస్తుంది:
```python
if not file_path.exists() or file_path.stat().st_size < 1024:
    cmd_backup = [
        '-y', '-ss', ss_time,
        '-t', f'{source_duration_s:.6f}',
        '-i', input_video_path,
        '-an', '-c:v', 'libx264', '-g', '1',
        '-preset', preset, '-crf', crf, '-pix_fmt', 'yuv420p',
        '-vf', 'setpts=PTS',
    ] + fps_mode
    tools.runffmpeg(cmd_backup, force_cpu=True, cmd_dir=work_dir)
```

### 6.2 నిజ Durationను Retrieve చేయడం
Segment Cutting విజయవంతమైన వెంటనే `tools.get_video_duration(task["filename"])`ను Invoke చేసి Physical Media Durationను పొందుతుంది. ఇది `task['actual_duration']`లో నిల్వై, తదుపరి Subtitle Timeline పునర్నిర్మాణం మరియు Audio Speed Adjustmentకు Baseline అవుతుంది.

---

## 7. ఆడియో ఖచ్చిత Speed Adjustment (దశ 2)

Audio Speed Adjustmentలో రెండు Enginesకు మద్దతు ఉంది. ముందుగా Professional Time Stretch Tool **Rubber Band** ఉపయోగిస్తుంది; అవసరమైతే FFmpeg **atempo**కు Fallback అవుతుంది.

### 7.1 Rubber Band Engine (సిఫార్సు: Audio Quality మరియు Pitch Preservation)
`pyrubberband` Library ద్వారా Underlying Libraryను Invoke చేసి, Pitchను మార్చకుండా Speedను Adjust చేస్తుంది:
```python
def _change_speed_rubberband(input_path, target_duration):
    y, sr = sf.read(input_path)
    current_duration = round((len(y) / sr) * 1000)
    time_stretch_rate = current_duration / target_duration
    time_stretch_rate = max(0.2, min(time_stretch_rate, 50.0))

    y_stretched = pyrb.time_stretch(y, sr, time_stretch_rate)

    # 单声道自动转换为双声道，保持通道一致
    if y_stretched.ndim == 1:
        y_stretched = np.column_stack((y_stretched, y_stretched))

    sf.write(input_path, y_stretched, sr)
```

### 7.2 FFmpeg atempo Cascaded Engine (Fallback Option)
FFmpeg `atempo` Filter ఒక్కోసారి `[0.5, 2.0]` Rangeలోనే పరిమితమవుతుంది. Speed Ratio 2.0కు ఎక్కువైతే Cascaded Pipelineను Dynamicగా నిర్మిస్తుంది:
```python
atempo_list = []
speed_factor = current_duration_ms / target_duration

while speed_factor > 2.0:
    atempo_list.append("atempo=2.0")
    speed_factor /= 2.0

atempo_list.append(f"atempo={speed_factor}")
filter_str = ",".join(atempo_list)
# 例如 3.0x -> "atempo=2.0,atempo=1.5"
```
చివరగా, Sample Rounding Error నివారించేందుకు `-t`తో Target Millisecondsకు బలవంతంగా Trim చేస్తుంది.

---

## 8. Final Audio Concatenation మరియు Frame Freeze Compensation

Audio Speed Adjustment పూర్తి అయిన తర్వాత, `_concat_audio_aligned()`లో Final Audio Trackను Assemble చేస్తుంది:

### 8.1 మొదటి Segment Silenceను Intelligentగా పునఃస్థాపించడం
Preprocessingలో మొదటి Subtitleను బలవంతంగా 0 secకు Moves చేస్తుంది. Merge చేసే సమయంలో మొదటి Dubbing నిజ Duration `_audio0_ms` మరియు Interval `_sub_ms`ను Compare చేస్తుంది:
```python
if self.audio0_left_pad > 0:
    _audio0_ms = len(AudioSegment.from_file(self.queue_tts[0]['filename']))
    _sub_ms = self.queue_tts[0]['end_time']
    if _sub_ms > _audio0_ms:
        # 字幕区间大于音频，将第 0 条字幕开始时间右移还原
        _start_time = min(_sub_ms - _audio0_ms, self.audio0_left_pad)
        self.queue_tts[0]['start_time'] = _start_time
        self.queue_tts[0]['source_duration'] = self.queue_tts[0]['end_time'] - _start_time

if self.queue_tts[0]['start_time'] > 0:
    audio_list.append(self._create_silen_file("head_0", self.queue_tts[0]['start_time']))
```
**ప్రభావం**: “వీడియోలో మొదటి 3 Secondsలో Speech లేదు” వంటి సందర్భంలో Dubbing 0 sec నుంచి ముందుగానే ప్రారంభమవదు; అసలు Timestamp నుంచే సరిగ్గా ప్రారంభమవుతుంది.

### 8.2 Slot-వారీగా Fill చేయడం మరియు Tailను పూరించడం
Dubbing Segmentsను ఒక్కొక్కటిగా Process చేయండి:
1. నిజ Dubbing Duration Video Segment Intervalకన్నా తక్కువగా ఉంటే: ప్రస్తుత Dubbing Tailకు Generated Silence Audio File `silence_tail_{i}.wav`ను Append చేసి Time Slotను Fill చేస్తుంది.
2. ముందున్న Dubbing దాని స్వంత Intervalను మించిపోతే, Excessను తదుపరి Segment Tailలోని Silence absorb చేస్తుంది; తద్వారా తదుపరి అన్ని Subtitles Delay కావు.
3. Subtitle Queueలోని `start_time` మరియు `end_time`లను Update చేసి, Subtitles Corresponding Audioతో పూర్తిగా Sync అవుతాయని నిర్ధారిస్తుంది.

### 8.3 Tail Alignment మరియు చివరి Frame Freeze (`_video_extend`)
పూర్తి వీడియో చివరకు చేరుకున్నప్పుడు, Cumulated Audio Duration `_total_ms`ను మొత్తం Video Duration `self.raw_total_time`తో పోల్చుతుంది:
- **ఆడియో Videoకన్నా తక్కువగా ఉంటే**: Audio Tailలో ఒక చిన్న Silenceను Append చేస్తుంది (`append_video_end`).
- **ఆడియో Videoకన్నా ఎక్కువగా ఉంటే**: `_video_extend`ను Invoke చేస్తుంది; FFmpeg `tpad` Filterతో చివరి Frameను Clone చేసి Frame Freezeతో Durationను పొడిగిస్తుంది:
  ```python
  cmd = [
      '-y', '-i', os.path.basename(self.novoice_mp4),
      '-vf', f'tpad=stop_mode=clone:stop_duration={sec:.3f}',
      '-c:v', 'libx264',
      '-crf', f'{settings.get("crf", 23)}',
      '-preset', settings.get('preset', 'veryfast'),
      '-an', 'final_video_with_freeze_lastend.mp4'
  ]
  ```
  Freeze Extension తర్వాత కొత్త Video నిజ Durationను మళ్లీ Probe చేస్తుంది; చిన్న Gap ఉంటే Silenceతో పూరిస్తుంది.

---

## 9. TtsSpeedRate: Subtitle-only Dubbing Scenario

వీడియో నుంచి స్వతంత్రంగా జరిగే “Text/Subtitle Batch Dubbing” Scenario కోసం `TtsSpeedRate`, `SpeedRate` నుంచి Inherit చేసుకుని Lightweight Implementation‌గా మారింది:
1. **Video Processingను Disable చేయడం**: `self.should_videorate = False`; Video Slowdown లేదా Frame Cutting చేయదు.
2. **బలవంత Alignment**: Dubbing Duration Subtitle Defined Durationను మించినా Thresholdను పరిగణించకుండానే Audioను Subtitle Durationకు Speed-up చేస్తుంది.
3. **Original Sequence Concatenation**: Beginning Gap Fill మరియు ప్రతి Segment Tailలో Silence Paddingను Maintain చేసి, Clean, Single Aligned Audioను Output చేస్తుంది.

---

## 10. Environment Configuration మరియు Encoding Parameters

### 10.1 External Parameter Configuration
Module ప్రారంభ సమయంలో Project Root Directoryలోని Configuration Filesను స్వయంచాలకంగా Detect చేస్తుంది:
- `crf.txt`: Custom Video Quality CRF Valueను చదుతుంది (Default: `18`).
- `preset.txt`: Encoding Speed Presetను చదుతుంది (Default: `veryfast`; `ultrafast`, `medium`, `slow` మొదలైన Options).
- `settings.get('fps_mode')`: `cfr`గా Set చేస్తే, Input Video Constant Frame Rateను స్వయంచాలకంగా పొంది `-r {fps} -fps_mode cfr` Parametersను జోడిస్తుంది.

### 10.2 Concurrency మరియు Path Standards
- **Adaptive Process Count**: Multiprocessing Pool `_wok = min(12, len(tasks), max(os.cpu_count() - 1, 1))`ను ఉపయోగిస్తుంది; ఇది High Throughput మరియు System Stability మధ్య Balance ఇస్తుంది.
- **Cross-platform Paths**: అన్ని Paths `pathlib.Path`పై ఆధారపడి ఉంటాయి మరియు `.as_posix()`గా Convert చేస్తుంది; Work Directoryగా `cmd_dir=cache_folder` ఉపయోగిస్తుంది. Windowsలో Chinese Characters మరియు Backslash Escape సమస్యలను నివారిస్తుంది.

---

## Appendix: పూర్తి Two-stage Execution Flow

```text
                       ┌───────────────────────────────┐
                       │   输入: queue_tts + 视频/配音  │
                       └───────────────┬───────────────┘
                                       │
                       ┌───────────────┴───────────────┐
                       │  开启了视频变速或音频加速？    │
                       └───────────────┬───────────────┘
                                       │
                   ┌───────────────────┴───────────────────┐
                  是                                       否
                   │                                       │
         ┌─────────┴─────────┐                   ┌─────────┴─────────┐
         │  _prepare_data()  │                   │ _run_no_rate_     │
         │ - 首首尾尾时间相连 │                   │   change_mode()   │
         │ - 首条起点设为 0  │                   │ 无变速直接拼合音频 │
         │ - 记录原音频起点  │                   └─────────┬─────────┘
         └─────────┬─────────┘                             │
                   │                                       │
         ┌─────────┴──────────┐                            │
         │_calculate_         │                            │
         │ adjustments()      │                            │
         │ 规划 PTS 与目标时长 │                            │
         └─────────┬──────────┘                            │
                   │                                       │
        ┌──────────┴──────────┐                            │
       【第一阶段：视频变速】 │                            │
        │ 裁剪变速切片 mp4    │                            │
        │ 实测切片 actual_dur │                            │
        │ 拼接新视频 novoice  │                            │
        └──────────┬──────────┘                            │
                   │                                       │
        ┌──────────┴──────────┐                            │
       【第二阶段：音频变速】 │                            │
        │ 以实测切片实际时长  │                            │
        │ 作为音频目标时长    │                            │
        │ Rubberband 精确变速 │                            │
        └──────────┬──────────┘                            │
                   │                                       │
         ┌─────────┴──────────┐                            │
         │_concat_audio_      │                            │
         │ aligned()          │◄───────────────────────────┘
         │ - 恢复首段偏移 │
         │ - 逐槽位装填补静音 │
         │ - 超长末帧定格延展 │
         └─────────┬──────────┘
                   │
         ┌─────────┴──────────┐
         │ _exec_concat_audio │
         │ FFmpeg Concat 无损 │
         └─────────┬──────────┘
                   │
         ┌─────────┴──────────┐
         │ 输出: 最终对齐新视频│
         │     + 精准对齐字幕 │
         └────────────────────┘
```
# Whisper.NET ఇన్‌స్టాలేషన్ గైడ్

## ఇది ఏమిటి?

Whisper.NET అనేది స్పీచ్ రికగ్నిషన్ ఇంజిన్, ఇది మీ AMD గ్రాఫిక్స్ కార్డ్ వల్కాన్ యాక్సిలరేషన్ (NVIDIA యొక్క CUDA లేకుండా) ద్వారా ప్రసంగాన్ని గుర్తించడానికి అనుమతిస్తుంది.

## వర్తించే దృశ్యాలు

**Windows + AMD గ్రాఫిక్స్ కార్డ్** వినియోగదారులకు అనుకూలం.

**నేపథ్య గమనిక**: నేను Whisper.cppని ఉపయోగిస్తున్నప్పుడు, తాజా వెర్షన్ Windows వాతావరణంలో AMD గ్రాఫిక్స్ కార్డ్‌లకు GPU మద్దతును అందించదని నేను కనుగొన్నాను. ఫలితంగా, Windows + AMD గ్రాఫిక్స్ కార్డ్‌లు CPUని ప్రసంగ గుర్తింపు కోసం మాత్రమే ఉపయోగించగలవు, ఇది చాలా నెమ్మదిగా ఉంటుంది. AIతో సంప్రదింపులు మరియు చర్చల తర్వాత, Whisper.NET యొక్క సాంకేతిక మార్గం చివరకు ఎంపిక చేయబడింది మరియు AI ప్రోగ్రామింగ్ సామర్థ్యాల సహాయంతో గ్రహించబడింది.

**పరీక్ష వాతావరణం**: ప్రస్తుతం **Windows 11 23H2 + RX 6650 XT** వాతావరణంలో మాత్రమే పరీక్షించబడింది. ఇతర పరిసరాలలో వినియోగదారులు స్వయంగా పరీక్షించవలసి ఉంటుంది మరియు ఫలితాలపై అభిప్రాయం స్వాగతించబడుతుంది.

---

## దశ 1: DLL ఫైల్‌ను డౌన్‌లోడ్ చేయండి

### డౌన్‌లోడ్ చేయవలసిన ఫైల్‌ల జాబితా

** నిర్వహించబడే DLL** (డౌన్‌లోడ్ చేసి`deps/`ఫోల్డర్‌లో ఉంచండి):

| ఫైల్ పేరు | వెర్షన్ | డౌన్‌లోడ్ లింక్ |
 https://www.nuget.org/packages/Whisper.net/1.9.0
| Whisper.net.dll | 1.9.0 | [డౌన్‌లోడ్ చేయడానికి క్లిక్ చేయండి](https://www.nuget.org/packages/Microsoft.Extensions.AI.Abstractions/10.0.0) |
| Microsoft.Extensions.AI.Abstractions.dll | 10.0.0 | [డౌన్‌లోడ్ చేయడానికి క్లిక్ చేయండి](https://www.nuget.org/packages/Microsoft.Bcl.AsyncInterfaces/10.0.0) |
| Microsoft.Bcl.AsyncInterfaces.dll | 10.0.0 | [డౌన్‌లోడ్ చేయడానికి క్లిక్ చేయండి](https://www.nuget.org/packages/System.Memory/4.6.3) |
| System.Memory.dll | 4.6.3 | [డౌన్‌లోడ్ చేయడానికి క్లిక్ చేయండి](https://www.nuget.org/packages/System.Buffers/4.6.1) |
| System.Buffers.dll | 4.6.1 | [డౌన్‌లోడ్ చేయడానికి క్లిక్ చేయండి](https://www.nuget.org/packages/System.Runtime.CompilerServices.Unsafe/6.1.2) |
| System.Runtime.CompilerServices.Unsafe.dll | 6.1.2 | [డౌన్‌లోడ్ చేయడానికి క్లిక్ చేయండి](https://www.nuget.org/packages/System.Numerics.Vectors/4.6.1) |
| System.Numerics.Vectors.dll | 4.6.1 | [డౌన్‌లోడ్ చేయడానికి క్లిక్ చేయండి](`deps/native/`) |

** స్థానిక DLL** (డౌన్‌లోడ్ చేసి`deps/native/`ఫోల్డర్‌లో ఉంచండి):

[Whisper.net.Runtime.Vulkan 1.9.0](`build/win-x64/`) నుండి డౌన్‌లోడ్ చేసుకోండి,`build/win-x64/`ఫోల్డర్‌లోని **అన్ని DLL ఫైల్‌లను** అన్‌జిప్ చేసి, `.nupkg`కి కాపీ చేయండి.

NuGet ప్యాకేజీలో ఈ ఫైల్‌లు ఉన్నాయి (అన్నీ అవసరం):

| ఫైల్ పేరు | పరిమాణం | ప్రయోజనం |
 `.nupkg`
| whisper.dll | 473KB | స్పీచ్ రికగ్నిషన్ కోర్ |
| libwhisper.dll | 473KB | whisper.dll కోసం మారుపేరు (అవసరం) |
| ggml-whisper.dll | 66KB | గణన లైబ్రరీ |
| libggml-whisper.dll | 66KB | ggml-whisper.dll యొక్క మారుపేరు |
| ggml-base-whisper.dll | 528KB | బేస్ లైబ్రరీ (అవసరమైన డిపెండెన్సీ) |
| libggml-base-whisper.dll | 528KB | ggml-base-whisper.dll యొక్క మారుపేరు |
| ggml-cpu-whisper.dll | 590KB | CPU ఫాల్‌బ్యాక్ || libggml-cpu-whisper.dll | 590KB | ggml-cpu-whisper.dll యొక్క మారుపేరు |
| ggml-vulkan-whisper.dll | 45MB | GPU వేగవంతం చేయబడింది (వల్కాన్) |
| libggml-vulkan-whisper.dll | 45MB | ggml-vulkan-whisper.dll యొక్క మారుపేరు |

### NuGet నుండి డౌన్‌లోడ్ చేయడం ఎలా?

1. NuGet పేజీని తెరవడానికి పై లింక్‌ని క్లిక్ చేయండి
2.`.nupkg`ఫైల్‌ను డౌన్‌లోడ్ చేయడానికి **"ప్యాకేజీని డౌన్‌లోడ్ చేయి"** క్లిక్ చేయండి
3.`.nupkg`ఫైల్ ప్రత్యయాన్ని `build/win-x64/`కి మార్చండి మరియు దానిని డికంప్రెషన్ సాఫ్ట్‌వేర్‌తో తెరవండి
4. లోపల DLL ఫైల్‌ను కనుగొనండి:
   - నిర్వహించబడే DLL`lib/netstandard2.0/`ఫోల్డర్‌లో ఉంది
   - స్థానిక DLL`build/win-x64/`ఫోల్డర్‌లో ఉంది

```
pyvideotrans/
├─ models/
│  └─ ggml-large-v3-turbo.bin    ← 语音模型
└─ deps/
   ├─ Whisper.net.dll            ← 下面 7 个是托管 DLL
   ├─ Microsoft.Extensions.AI.Abstractions.dll
   ├─ Microsoft.Bcl.AsyncInterfaces.dll
   ├─ System.Memory.dll
   ├─ System.Buffers.dll
   ├─ System.Runtime.CompilerServices.Unsafe.dll
   ├─ System.Numerics.Vectors.dll
   └─ native/                     ← 把 NuGet 包里 build/win-x64/ 的所有 DLL 复制到这里
      ├─ whisper.dll
      ├─ libwhisper.dll
      ├─ ggml-whisper.dll
      ├─ libggml-whisper.dll
      ├─ ggml-base-whisper.dll
      ├─ libggml-base-whisper.dll
      ├─ ggml-cpu-whisper.dll
      ├─ libggml-cpu-whisper.dll
      ├─ ggml-vulkan-whisper.dll
      └─ libggml-vulkan-whisper.dll
```
---

## దశ 2: ప్రసంగ నమూనాను డౌన్‌లోడ్ చేయండి

మోడల్ ఫైల్‌ను [ggerganov/whisper.cpp మోడల్స్](`models/`) నుండి`.bin`ఫార్మాట్‌లో డౌన్‌లోడ్ చేసి, దానిని`models/`ఫోల్డర్‌లో ఉంచండి.

ఉదాహరణకు, డౌన్‌లోడ్ చేయండి:`ggml-large-v3-turbo.bin`(మంచి ప్రభావం మరియు వేగవంతమైన వేగం)

---

## దశ 3: ఫైల్ నిర్మాణాన్ని తనిఖీ చేయండి

మీ డైరెక్టరీ నిర్మాణం ఇలా ఉందని నిర్ధారించుకోండి:

 `0x8007007E`

---

## దశ 4: ప్రారంభించండి

0. Whisper.NET బ్యాకెండ్ ప్రస్తుత వెర్షన్ నుండి తీసివేయబడింది మరియు`pythonnet`యొక్క మాన్యువల్ ఇన్‌స్టాలేషన్ ద్వారా ప్రారంభించబడదు. కింది దశలు ఇప్పటికీ Whisper.NETకి మద్దతు ఇచ్చే పాత వెర్షన్‌లకు మాత్రమే వర్తిస్తాయి.
1. సాఫ్ట్‌వేర్‌ను తెరవడానికి https://dotnet.microsoft.com/download/dotnetని అమలు చేయండి
2. "స్పీచ్ రికగ్నిషన్" డ్రాప్-డౌన్ బాక్స్‌లో **"Whisper.NET"**ని ఎంచుకోండి
3. మీరు డౌన్‌లోడ్ చేసిన మోడల్ ఫైల్‌ను ఎంచుకోండి
4. ప్రారంభం క్లిక్ చేయండి

---

## సమస్యను ఎదుర్కొంటున్నారా?

### ప్రాంప్ట్ "స్థానిక లైబ్రరీ కనుగొనబడలేదు" లేదా లోపం కోడ్ `deps/`

-`deps/native/`ఫోల్డర్‌లో 10 DLL ఫైల్‌లు ఉన్నాయో లేదో తనిఖీ చేయండి
- ఫైల్ పేరు సరైనదేనా అని తనిఖీ చేయండి

### GPU యాక్సిలరేషన్ పని చేయడం లేదు

- గ్రాఫిక్స్ కార్డ్ డ్రైవర్‌ను నవీకరించండి
- AMD గ్రాఫిక్స్ కార్డ్ వల్కాన్ (RX 400 సిరీస్ మరియు అంతకంటే ఎక్కువ)కి మద్దతు ఇవ్వాలి
- NVIDIA గ్రాఫిక్స్ కార్డ్‌కి GTX 600 సిరీస్ మరియు అంతకంటే ఎక్కువ అవసరం

### ప్రాంప్ట్ పైథానెట్ ప్రారంభించడం విఫలమైంది

- ఇన్‌స్టాల్ [.NET రన్‌టైమ్](https://www.nuget.org/packages/Microsoft.Extensions.AI.Abstractions/10.0.0) (తాజా .NET 8 లేదా .NET 9ని ఎంచుకోండి)

```
vulkaninfo
```
### గ్రాఫిక్స్ కార్డ్ వల్కాన్‌కి మద్దతిస్తుందో లేదో నిర్ధారించాలనుకుంటున్నాను

కమాండ్ లైన్ తెరిచి నమోదు చేయండి:
 https://www.nuget.org/packages/Microsoft.Bcl.AsyncInterfaces/10.0.0
గ్రాఫిక్స్ కార్డ్ సమాచారం ప్రదర్శించబడితే, దానికి మద్దతు ఉందని అర్థం.

---

# Whisper.NET సెటప్ గైడ్

## ఇది ఏమిటి?

Whisper.NET అనేది AMD GPUల కోసం వల్కాన్ త్వరణాన్ని ఉపయోగించే స్పీచ్ రికగ్నిషన్ ఇంజిన్ (NVIDIA CUDA అవసరం లేదు).

## కేస్ ఉపయోగించండి

**Windows + AMD GPU** వినియోగదారుల కోసం రూపొందించబడింది.**బ్యాక్‌గ్రౌండ్**: Whisper.cppని ఉపయోగిస్తున్నప్పుడు, తాజా వెర్షన్ ఇకపై Windowsలో AMD GPU మద్దతును అందించదని నేను కనుగొన్నాను. దీని అర్థం Windows + AMD GPU వినియోగదారులు ప్రసంగ గుర్తింపు కోసం CPUని మాత్రమే ఉపయోగించగలరు, ఇది చాలా నెమ్మదిగా ఉంటుంది. AIతో సంప్రదించి, చర్చించిన తర్వాత, నేను Whisper.NET విధానాన్ని ఎంచుకున్నాను మరియు AI సహాయంతో దాన్ని అమలు చేసాను.

**పరీక్షించిన పర్యావరణం**: ప్రస్తుతం **Windows 11 23H2 + RX 6650 XT**లో మాత్రమే పరీక్షించబడింది. ఇతర పరిసరాలకు తదుపరి పరీక్ష అవసరం కావచ్చు. అభిప్రాయం స్వాగతం.

---

## దశ 1: DLL ఫైల్‌లను డౌన్‌లోడ్ చేయండి

### అవసరమైన ఫైల్‌లు

** నిర్వహించే DLLలు** (https://www.nuget.org/packages/System.Memory/4.6.3 ఫోల్డర్‌లో ఉంచండి):

| ఫైల్ | వెర్షన్ | డౌన్‌లోడ్ లింక్ |
|------|---------|---------------|
| Whisper.net.dll | 1.9.0 | [డౌన్‌లోడ్](https://www.nuget.org/packages/Whisper.net/1.9.0) |
| Microsoft.Extensions.AI.Abstractions.dll | 10.0.0 | [డౌన్‌లోడ్](https://www.nuget.org/packages/Microsoft.Extensions.AI.Abstractions/10.0.0) |
| Microsoft.Bcl.AsyncInterfaces.dll | 10.0.0 | [డౌన్‌లోడ్](https://www.nuget.org/packages/Microsoft.Bcl.AsyncInterfaces/10.0.0) |
| System.Memory.dll | 4.6.3 | [డౌన్‌లోడ్](https://www.nuget.org/packages/System.Memory/4.6.3) |
| System.Buffers.dll | 4.6.1 | [డౌన్‌లోడ్](https://www.nuget.org/packages/System.Buffers/4.6.1) |
| System.Runtime.CompilerServices.Unsafe.dll | 6.1.2 | [డౌన్‌లోడ్](https://www.nuget.org/packages/System.Runtime.CompilerServices.Unsafe/6.1.2) |
| System.Numerics.Vectors.dll | 4.6.1 | [డౌన్‌లోడ్](https://www.nuget.org/packages/System.Numerics.Vectors/4.6.1) |

**స్థానిక DLLలు** (`.nupkg` ఫోల్డర్‌లో ఉంచండి):

[Whisper.net.Runtime.Vulkan 1.9.0](https://www.nuget.org/packages/Whisper.net.Runtime.Vulkan/1.9.0) నుండి డౌన్‌లోడ్ చేసుకోండి, **అన్ని DLL ఫైల్‌లను**`build/win-x64/`ఫోల్డర్ నుండి `build/win-x64/`కి సంగ్రహించి కాపీ చేయండి.

NuGet ప్యాకేజీలో ఈ ఫైల్‌లు ఉన్నాయి (అన్నీ అవసరం):

| ఫైల్ | పరిమాణం | ప్రయోజనం |
|------|------|---------|
| whisper.dll | 473KB | స్పీచ్ రికగ్నిషన్ కోర్ || libwhisper.dll | 473KB | whisper.dll కోసం మారుపేరు (అవసరం) |
| ggml-whisper.dll | 66KB | కంప్యూట్ లైబ్రరీ |
| libggml-whisper.dll | 66KB | ggml-whisper.dll కోసం మారుపేరు |
| ggml-base-whisper.dll | 528KB | బేస్ లైబ్రరీ (అవసరమైన డిపెండెన్సీ) |
| libggml-base-whisper.dll | 528KB | ggml-base-whisper.dll కోసం మారుపేరు |
| ggml-cpu-whisper.dll | 590KB | CPU బ్యాకెండ్ |
| libggml-cpu-whisper.dll | 590KB | ggml-cpu-whisper.dll కోసం మారుపేరు |
| ggml-vulkan-whisper.dll | 45MB | GPU త్వరణం (వల్కాన్) |
| libggml-vulkan-whisper.dll | 45MB | ggml-vulkan-whisper.dll కోసం మారుపేరు |

### NuGet నుండి డౌన్‌లోడ్ చేయడం ఎలా?

1. NuGet పేజీని తెరవడానికి పైన ఉన్న డౌన్‌లోడ్ లింక్‌ను క్లిక్ చేయండి
2.`.nupkg`ఫైల్‌ను డౌన్‌లోడ్ చేయడానికి **"ప్యాకేజీని డౌన్‌లోడ్ చేయి"** క్లిక్ చేయండి
3.`.nupkg`ఫైల్ ఎక్స్‌టెన్షన్‌ని `ggml-large-v3-turbo.bin`గా మార్చండి మరియు ఏదైనా ఆర్కైవ్ సాధనంతో తెరవండి
4. లోపల DLL ఫైల్‌లను కనుగొనండి:
   - నిర్వహించబడే DLLలు`lib/netstandard2.0/`ఫోల్డర్‌లో ఉన్నాయి
```
pyvideotrans/
├─ models/
│  └─ ggml-large-v3-turbo.bin    ← Speech model
└─ deps/
   ├─ Whisper.net.dll            ← Managed DLLs (7 files)
   ├─ Microsoft.Extensions.AI.Abstractions.dll
   ├─ Microsoft.Bcl.AsyncInterfaces.dll
   ├─ System.Memory.dll
   ├─ System.Buffers.dll
   ├─ System.Runtime.CompilerServices.Unsafe.dll
   ├─ System.Numerics.Vectors.dll
   └─ native/                     ← Copy all DLLs from build/win-x64/ here
      ├─ whisper.dll
      ├─ libwhisper.dll
      ├─ ggml-whisper.dll
      ├─ libggml-whisper.dll
      ├─ ggml-base-whisper.dll
      ├─ libggml-base-whisper.dll
      ├─ ggml-cpu-whisper.dll
      ├─ libggml-cpu-whisper.dll
      ├─ ggml-vulkan-whisper.dll
      └─ libggml-vulkan-whisper.dll
```
   - స్థానిక DLLలు`build/win-x64/`ఫోల్డర్‌లో ఉన్నాయి

---

## దశ 2: స్పీచ్ మోడల్‌ని డౌన్‌లోడ్ చేయండి

[ggerganov/whisper.cpp models](https://github.com/ggerganov/whisper.cpp/tree/master/models) నుండి`.bin`ఫార్మాట్ మోడల్ ఫైల్‌లను డౌన్‌లోడ్ చేయండి మరియు వాటిని`models/`ఫోల్డర్‌లో ఉంచండి.

సిఫార్సు చేయబడింది:`ggml-large-v3-turbo.bin`(మంచి నాణ్యత, వేగవంతమైనది)

---

## దశ 3: ఫైల్ నిర్మాణాన్ని ధృవీకరించండి

మీ డైరెక్టరీ నిర్మాణం ఇలా ఉందని నిర్ధారించుకోండి:


---

## దశ 4: ఉపయోగించడం ప్రారంభించండి

1. pyVideoTrans తెరవండి
2. స్పీచ్ రికగ్నిషన్ డ్రాప్‌డౌన్ నుండి **"Whisper.NET"**ని ఎంచుకోండి
3. మీరు డౌన్‌లోడ్ చేసిన మోడల్ ఫైల్‌ను ఎంచుకోండి
4. ప్రారంభం క్లిక్ చేయండి

---

## ట్రబుల్షూటింగ్### "స్థానిక లైబ్రరీ కనుగొనబడలేదు" లేదా లోపం కోడ్`0x8007007E`

-`deps/native/`ఫోల్డర్ మొత్తం 10 DLL ఫైల్‌లను కలిగి ఉందో లేదో తనిఖీ చేయండి
- ఫైల్ పేర్లు సరైనవని ధృవీకరించండి

### GPU యాక్సిలరేషన్ పని చేయడం లేదు

- మీ గ్రాఫిక్స్ డ్రైవర్‌ను నవీకరించండి
- AMD GPUలకు వల్కాన్ మద్దతు అవసరం (RX 400 సిరీస్ లేదా కొత్తది)
- NVIDIA GPUలకు GTX 600 సిరీస్ లేదా కొత్తవి అవసరం

### పైథానెట్ ప్రారంభించడం విఫలమైంది

- ఇన్‌స్టాల్ [.NET Runtime](https://dotnet.microsoft.com/download/dotnet) (తాజా .NET 8 లేదా .NET 9ని ఎంచుకోండి)

```
vulkaninfo
```
### మీ GPU వల్కాన్‌కు మద్దతు ఇస్తుందో లేదో తనిఖీ చేయండి

కమాండ్ లైన్ తెరిచి అమలు చేయండి:
ఇది మీ GPU సమాచారాన్ని ప్రదర్శిస్తే, Vulkanకు మద్దతు ఉంటుంది.
# Speech-to-text results

Measured 5 December 2026 in Google Colab. Scores recomputed from the saved transcripts against the corrected ground-truth sheet.

## Dataset

21 recordings (Kannada 6, Telugu 5, Hindi 5, English 5), one speaker per language, all matched to the sheet by file name.

## Models tested

| Model | Status |
|---|---|
| Sarvam saaras:v4, transcribe mode | Measured, auto and hint |
| Whisper small (faster-whisper int8) | **Not run**: av version clash |
| Whisper medium (faster-whisper int8) | **Not run**: av version clash |
| Bhashini | Not tested |

## Method

- auto: language detected by the service. hint: kn, te, hi or en from the sheet.
- WER and CER ignore case and punctuation. Different spellings of the same thing (kg and ಕೆಜి, 1 and one) count as errors, so they overstate mistakes.
- Correct result: extracted catalog items, quantities and units match the sheet; items outside the catalog are not ordered.
- Time is per request from Colab and includes the network.

## Overall

| Mode | Files | WER | CER | Correct result | Correct order (order files only) | Avg seconds |
|---|---|---|---|---|---|---|
| auto | 21 | 25.5% | 18.2% | 17/21 | 8/12 | 1.3 |
| hint | 21 | 24.8% | 18.5% | 16/21 | 7/12 | 1.3 |

## By language

| Mode | Language | Files | WER | CER | Correct result | Correct order (order files only) | Avg seconds |
|---|---|---|---|---|---|---|---|
| auto | Kannada | 6 | 41.2% | 39.2% | 5/6 | 3/4 | 1.6 |
| auto | Telugu | 5 | 45.2% | 21.6% | 4/5 | 2/3 | 1.4 |
| auto | Hindi | 5 | 5.3% | 2.4% | 3/5 | 0/2 | 1.0 |
| auto | English | 5 | 14.7% | 9.0% | 5/5 | 3/3 | 1.2 |
| hint | Kannada | 6 | 41.2% | 39.2% | 5/6 | 3/4 | 1.5 |
| hint | Telugu | 5 | 45.2% | 21.6% | 4/5 | 2/3 | 1.4 |
| hint | Hindi | 5 | 2.6% | 1.2% | 3/5 | 0/2 | 1.0 |
| hint | English | 5 | 14.7% | 12.0% | 4/5 | 2/3 | 1.2 |

## Clean, noisy and other types

| Mode | Type | Files | WER | CER | Correct result | Correct order (order files only) | Avg seconds |
|---|---|---|---|---|---|---|---|
| auto | Multi-item order | 8 | 15.2% | 10.7% | 5/8 | 4/7 | 1.4 |
| auto | Clean order | 6 | 43.8% | 23.6% | 5/6 | 2/3 | 1.2 |
| auto | Noisy order | 2 | 16.7% | 11.1% | 2/2 | 1/1 | 1.3 |
| auto | Order mixed with an off-topic question | 1 | 12.5% | 10.0% | 1/1 | 1/1 | 1.7 |
| auto | No order | 3 | 40.0% | 41.8% | 3/3 | 0/0 | 1.2 |
| auto | Unclear | 1 | 50.0% | 28.0% | 1/1 | 0/0 | 1.2 |
| hint | Multi-item order | 8 | 13.6% | 10.0% | 5/8 | 4/7 | 1.3 |
| hint | Clean order | 6 | 43.8% | 26.4% | 4/6 | 1/3 | 1.3 |
| hint | Noisy order | 2 | 16.7% | 11.1% | 2/2 | 1/1 | 1.3 |
| hint | Order mixed with an off-topic question | 1 | 12.5% | 10.0% | 1/1 | 1/1 | 1.7 |
| hint | No order | 3 | 40.0% | 41.8% | 3/3 | 0/0 | 1.2 |
| hint | Unclear | 1 | 50.0% | 28.0% | 1/1 | 0/0 | 1.2 |

## Selection (provisional)

Sarvam with auto-detection: it matched or beat the hinted run on correct results. The gap is one file, too small to show auto is really better. app/stt.py uses Sarvam when SARVAM_API_KEY is set and falls back to Whisper small, which is **unmeasured**. Revisit after the Whisper run.

## Limitations

- Very small dataset; only 2 noisy recordings; speaker and language effects cannot be separated.
- Sarvam needs internet and may use credits; recordings leave the laptop.
- Not tested on the demo laptop.
- Ground-truth points still to confirm by ear: KN_S01_01, TL_S02_01, TL_S02_02, EN_S03_02, EN_S03_03.
- Order failures include extractor and catalog gaps (Kannada-script dal, Hindi script, Telugu words for onion), to be fixed in task B3.

## Every transcript

| File | Mode | Seconds | Ground truth | Transcript | Expected | Extracted | Correct |
|---|---|---|---|---|---|---|---|
| KN_S01_01.mp3 | auto | 2.03 | 5 kg ಅಕ್ಕಿ, 1 ಲೀಟರ್ ಎಣ್ಣೆ ಬೇಕು. | 5 ಕೆಜಿ ಅಕ್ಕಿ, 1 ಲೀಟರ್ ಎಣ್ಣೆ ಬೇಕು. | cooking_oil 1.0 litre; rice 5.0 kg | cooking_oil 1.0 litre; rice 5.0 kg | yes |
| KN_S01_02.mp3 | auto | 1.51 | ಅಣ್ಣ ಒಂದು ಕೆಜಿ ಬೇಳೆ ಕೊಡಿ | ಅಣ್ಣ, 1 ಕೆಜಿ ಬೇಳೆ ಕೊಡಿ. | toor_dal 1.0 kg | no order | no |
| KN_S01_03.mp3 | auto | 1.51 | 2 kg ಸಕ್ಕರೆ ಕೊಡಿ | 2 ಕೆಜಿ ಸಕ್ಕರೆ ಕೊಡಿ. | sugar 2.0 kg | sugar 2.0 kg | yes |
| KN_S01_04.mp3 | auto | 1.71 | 2 kg ಅಕ್ಕಿ ಕೊಡಿ. ಮತ್ತೆ ಏನು ಮಾಡ್ತಾ ಇದ್ದೀರಾ? | 2 ಕೆಜಿ ಅಕ್ಕಿ ಕೊಡಿ, ಮತ್ತೆ ಏನು ಮಾಡ್ತಾ ಇದ್ದೀರಾ? | rice 2.0 kg | rice 2.0 kg | yes |
| KN_S01_05.mp3 | auto | 1.47 | Please passport check ಮಾಡಿ | ಸರ್, ಪ್ಲೀಸ್ ನನ್ನ ಪಾಸ್ಪೋರ್ಟ್ ಚೆಕ್ ಮಾಡಿ. | no order | no order | yes |
| KN_S01_06.mp3 | auto | 1.47 | Sir, 3 kg GRB ತುಪ್ಪ ಕೊಡಿ | ಸರ್, 3 ಕೆಜಿ ಜಿ.ಆರ್.ಬಿ. ತುಪ್ಪ ಕೊಡಿ. | no order | no order | yes |
| TL_S02_01.mp3 | auto | 1.75 | 1 కిలో పంచదార, 2 కిలోల ఉల్లిపాయలు | 1 కిలో పంచదార, 2 కిలో ఉల్లిగడ్డ. | onion 2.0 kg; sugar 1.0 kg | sugar 1.0 kg | no |
| TL_S02_02.mp3 | auto | 1.2 | నమస్కారం నాకు ఒకటి కావాలి | నమస్కారం, నాకొక్క టీవీ కావాలి. | no order | no order | yes |
| TL_S02_03.mp3 | auto | 1.43 | అర కిలో ఊడ్‌బల్లు మరి ఎండ్ మరిపకాయలు | అరధ కిలో ఉద్బళ్ళు, మరీ అండ్ మిరపకాయలు. | no order | no order | yes |
| TL_S02_04.mp3 | auto | 1.57 | రెండు సంతూర్ సబ్బులు మరియు ఒక కిలో గోధుమ పిండి | 2 సంతూర్ సోప్ మరియు 1 కిలో గోధుమ పిండి. | wheat_flour 1.0 kg | wheat_flour 1.0 kg | yes |
| TL_S02_05.mp3 | auto | 1.26 | 3 కిలోల బియ్యం, 2 కిలోల రాగి పిండి | 3 కిలో బియ్యం, 2 కిలో రాగి పిండి. | rice 3.0 kg | rice 3.0 kg | yes |
| HN_S04_01.mp3 | auto | 1.08 | मुझे 5 किलो चीनी और उसके साथ 10 किलो चावल भी चाहिए। | मुझे 5 किलो चीनी और उसके साथ 10 किलो चावल भी चाहिए। | rice 10.0 kg; sugar 5.0 kg | no order | no |
| HN_S04_02.mp3 | auto | 0.88 | मुझे 1 किलो टमाटर चाहिए। | मुझे 1 किलो टमाटर चाहिए। | no order | no order | yes |
| HN_S04_03.mp3 | auto | 0.85 | मुझे एक मोबाइल चाहिए। | मुझे एक मोबाइल चाहिए। | no order | no order | yes |
| HN_S04_04.mp3 | auto | 1.06 | मुझे आधा किलो दाल और एक लीटर तेल चाहिए। | मुझे आधा किलो दाल और 1 लीटर तेल चाहिए। | cooking_oil 1.0 litre; toor_dal 0.5 kg | no order | no |
| HN_S04_05.mp3 | auto | 1.01 | मुझे सब्ज़ियाँ और उसके साथ फल भी चाहिए। | मुझे सब्जियां और उसके साथ फल भी चाहिए। | no order | no order | yes |
| EN_S03_01.mp3 | auto | 0.98 | Send me 5 Kg Sugar | Send me 5 kg sugar. | sugar 5.0 kg | sugar 5.0 kg | yes |
| EN_S03_02.mp3 | auto | 1.21 | Hell bring me 1kg dal | Hello, bring me one kg dal. | toor_dal 1.0 kg | toor_dal 1.0 kg | yes |
| EN_S03_03.mp3 | auto | 1.3 | Get me 1 liter milk and 5 eggs | Get me 1 liter milk and 5 eggs. | no order | no order | yes |
| EN_S03_04.mp3 | auto | 1.22 | What's the cost of 1 refrigerator | What's the cost of one refrigerator? | no order | no order | yes |
| EN_S03_05.mp3 | auto | 1.22 | get me 1 kg atta and 2 kg maida | Get me 1 kg atta, 2 kg maida. | wheat_flour 1.0 kg | wheat_flour 1.0 kg | yes |
| KN_S01_01.mp3 | hint | 1.54 | 5 kg ಅಕ್ಕಿ, 1 ಲೀಟರ್ ಎಣ್ಣೆ ಬೇಕು. | 5 ಕೆಜಿ ಅಕ್ಕಿ, 1 ಲೀಟರ್ ಎಣ್ಣೆ ಬೇಕು. | cooking_oil 1.0 litre; rice 5.0 kg | cooking_oil 1.0 litre; rice 5.0 kg | yes |
| KN_S01_02.mp3 | hint | 1.46 | ಅಣ್ಣ ಒಂದು ಕೆಜಿ ಬೇಳೆ ಕೊಡಿ | ಅಣ್ಣ, 1 ಕೆಜಿ ಬೇಳೆ ಕೊಡಿ. | toor_dal 1.0 kg | no order | no |
| KN_S01_03.mp3 | hint | 1.5 | 2 kg ಸಕ್ಕರೆ ಕೊಡಿ | 2 ಕೆಜಿ ಸಕ್ಕರೆ ಕೊಡಿ. | sugar 2.0 kg | sugar 2.0 kg | yes |
| KN_S01_04.mp3 | hint | 1.73 | 2 kg ಅಕ್ಕಿ ಕೊಡಿ. ಮತ್ತೆ ಏನು ಮಾಡ್ತಾ ಇದ್ದೀರಾ? | 2 ಕೆಜಿ ಅಕ್ಕಿ ಕೊಡಿ, ಮತ್ತೆ ಏನು ಮಾಡ್ತಾ ಇದ್ದೀರಾ? | rice 2.0 kg | rice 2.0 kg | yes |
| KN_S01_05.mp3 | hint | 1.46 | Please passport check ಮಾಡಿ | ಸರ್, ಪ್ಲೀಸ್ ನನ್ನ ಪಾಸ್ಪೋರ್ಟ್ ಚೆಕ್ ಮಾಡಿ. | no order | no order | yes |
| KN_S01_06.mp3 | hint | 1.47 | Sir, 3 kg GRB ತುಪ್ಪ ಕೊಡಿ | ಸರ್, 3 ಕೆಜಿ ಜಿ.ಆರ್.ಬಿ. ತುಪ್ಪ ಕೊಡಿ. | no order | no order | yes |
| TL_S02_01.mp3 | hint | 1.34 | 1 కిలో పంచదార, 2 కిలోల ఉల్లిపాయలు | 1 కిలో పంచదార, 2 కిలో ఉల్లిగడ్డ. | onion 2.0 kg; sugar 1.0 kg | sugar 1.0 kg | no |
| TL_S02_02.mp3 | hint | 1.23 | నమస్కారం నాకు ఒకటి కావాలి | నమస్కారం, నాకొక్క టీవీ కావాలి. | no order | no order | yes |
| TL_S02_03.mp3 | hint | 1.48 | అర కిలో ఊడ్‌బల్లు మరి ఎండ్ మరిపకాయలు | అరధ కిలో ఉద్బళ్ళు, మరీ అండ్ మిరపకాయలు. | no order | no order | yes |
| TL_S02_04.mp3 | hint | 1.51 | రెండు సంతూర్ సబ్బులు మరియు ఒక కిలో గోధుమ పిండి | 2 సంతూర్ సోప్ మరియు 1 కిలో గోధుమ పిండి. | wheat_flour 1.0 kg | wheat_flour 1.0 kg | yes |
| TL_S02_05.mp3 | hint | 1.31 | 3 కిలోల బియ్యం, 2 కిలోల రాగి పిండి | 3 కిలో బియ్యం, 2 కిలో రాగి పిండి. | rice 3.0 kg | rice 3.0 kg | yes |
| HN_S04_01.mp3 | hint | 1.07 | मुझे 5 किलो चीनी और उसके साथ 10 किलो चावल भी चाहिए। | मुझे 5 किलो चीनी और उसके साथ 10 किलो चावल भी चाहिए। | rice 10.0 kg; sugar 5.0 kg | no order | no |
| HN_S04_02.mp3 | hint | 0.87 | मुझे 1 किलो टमाटर चाहिए। | मुझे 1 किलो टमाटर चाहिए। | no order | no order | yes |
| HN_S04_03.mp3 | hint | 0.86 | मुझे एक मोबाइल चाहिए। | मुझे एक मोबाइल चाहिए। | no order | no order | yes |
| HN_S04_04.mp3 | hint | 1.05 | मुझे आधा किलो दाल और एक लीटर तेल चाहिए। | मुझे आधा किलो दाल और एक लीटर तेल चाहिए। | cooking_oil 1.0 litre; toor_dal 0.5 kg | no order | no |
| HN_S04_05.mp3 | hint | 1.03 | मुझे सब्ज़ियाँ और उसके साथ फल भी चाहिए। | मुझे सब्जियां और उसके साथ फल भी चाहिए। | no order | no order | yes |
| EN_S03_01.mp3 | hint | 0.99 | Send me 5 Kg Sugar | Send me 5 kg sugar. | sugar 5.0 kg | sugar 5.0 kg | yes |
| EN_S03_02.mp3 | hint | 1.28 | Hell bring me 1kg dal | Hello, bring me one kichi dal. | toor_dal 1.0 kg | toor_dal ? | no |
| EN_S03_03.mp3 | hint | 1.22 | Get me 1 liter milk and 5 eggs | Get me 1 liter milk and 5 eggs. | no order | no order | yes |
| EN_S03_04.mp3 | hint | 1.23 | What's the cost of 1 refrigerator | What's the cost of one refrigerator? | no order | no order | yes |
| EN_S03_05.mp3 | hint | 1.27 | get me 1 kg atta and 2 kg maida | Get me 1 kg atta, 2 kg maida. | wheat_flour 1.0 kg | wheat_flour 1.0 kg | yes |

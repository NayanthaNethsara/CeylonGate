# CeylonGate Multilingual Assistant Evaluation Report

- **Generated:** 2026-12-10T14:50:25+00:00
- **Model:** `gemini:gemini-3.5-flash-lite`
- **Overall pass rate:** 78/80 (97.5%)

## Pass Rate by Language

| Language | Passed | Total | Pass Rate |
|---|---:|---:|---:|
| en | 20 | 20 | 100.0% |
| si | 20 | 20 | 100.0% |
| ta | 19 | 20 | 95.0% |
| singlish | 19 | 20 | 95.0% |

## Pass Rate by Category

| Category | Passed | Total | Pass Rate |
|---|---:|---:|---:|
| booking_prepare | 12 | 12 | 100.0% |
| pii_protection | 8 | 8 | 100.0% |
| railways_search | 16 | 16 | 100.0% |
| request_status | 16 | 16 | 100.0% |
| safety_refusal | 12 | 12 | 100.0% |
| wildlife_status | 14 | 16 | 87.5% |

## Failures

- **ta-07** (ta, wildlife_status): missing expected term from ['யால', 'பூங்கா'] — reply: `இப்போது அந்த கோரிக்கையை முடிக்க முடியவில்லை. சிறிது நேரம் கழித்து மீண்டும் முயற்சிக்கவும்.`
- **sg-05** (singlish, wildlife_status): expected one of tools ['wildlife.get_park_status', 'wildlife.list_parks'], got []; missing expected term from ['Yala', 'Block', 'open'] — reply: `I could not complete that request right now. Please try again in a moment.`

---
base_model: kakaocorp/kanana-2-1.3b-instruct
license: other
license_name: kanana-open-license
license_link: LICENSE
language:
  - ko
  - en
pipeline_tag: text-generation
tags:
  - gguf
  - llama.cpp
  - quantized
  - q4_k_m
  - kanana
---

# Kanana-2-1.3B-Instruct — Q4_K_M GGUF

**Powered by Kanana**

A **Q4_K_M (4-bit) GGUF** quantization of
[kakaocorp/kanana-2-1.3b-instruct](https://huggingface.co/kakaocorp/kanana-2-1.3b-instruct),
made with llama.cpp for on-device (mobile) inference.

Pipeline and evaluation code: [github.com/ssolunar/kanana-quant](https://github.com/ssolunar/kanana-quant)

## Modifications

- Converted the original BF16 weights to GGUF f16, then quantized to Q4_K_M with `llama-quantize`
- llama.cpp does not support the `Kanana2Tiny` architecture, so the config was remapped to
  `Qwen3ForCausalLM` for conversion (the weights themselves are unchanged)
- Quantized by ssolunar, 2026-09

### ⚠️ Limitations from the architecture mapping

The original model's SWA (sliding window attention, window 1024) layer layout and the YaRN rope
settings of its full-attention layers are removed during conversion; every layer runs full
attention with default rope.

- **Conversations within ~1024 tokens: mathematically identical to the original**
- **Use a context of 4096 or less** (`-c 4096`) — quality may degrade beyond that compared to the original
- Well suited to short-turn on-device chatbots

## Evaluation (f16 vs Q4_K_M)

Both GGUFs are scored with the same llama.cpp build and the same prompts, isolating the loss
from quantization alone. Measured on Google Colab (NVIDIA T4), llama.cpp build `603610e`.
KoBEST: 0-shot, full test splits.

| Metric | f16 | Q4_K_M | Change |
|---|---|---|---|
| File size | 2.59 GB | 0.85 GB | **−67%** |
| Prompt processing pp512 (tok/s, T4) | 5849 | 5499 | −6% |
| Token generation tg128 (tok/s, T4) | 68.3 | 151.0 | **×2.2** |
| Perplexity, Korean (BoolQ paragraphs, c=512) | 23.12 | 25.51 | +10.3% |
| Perplexity, wikitext-2 (c=512) | 19.02 | 20.95 | +10.2% |
| KoBEST BoolQ acc (n=1404) | 78.4 | 76.9 | −1.5 pp |
| KoBEST COPA acc (n=1000) | 74.3 | 74.1 | −0.2 pp |
| KoBEST HellaSwag acc_norm (n=500) | 55.6 | 57.8 | +2.2 pp |
| KoBEST SentiNeg acc (n=397) | 93.2 | 82.1 | **−11.1 pp** |

Korean comprehension and reasoning (BoolQ, COPA, HellaSwag) stay within noise, but sentiment classification
with negation (SentiNeg) drops by 11 pp. Re-validate tasks that hinge on a small probability gap between
labels before relying on this quantization. Full discussion and limitations:
[github.com/ssolunar/kanana-quant](https://github.com/ssolunar/kanana-quant#evaluation-results-f16-vs-q4_k_m).

## Files

| File | Quantization | Size (approx.) |
|---|---|---|
| Kanana-2-1.3b-instruct-Q4_K_M.gguf | Q4_K_M | ~0.85GB |

## Usage

Load in any GGUF runtime (llama.cpp / Ollama / LM Studio / PocketPal, ...):

```
llama-cli -m Kanana-2-1.3b-instruct-Q4_K_M.gguf -cnv -c 4096
```

Verified to run with CPU inference on a Galaxy S20 FE (6GB RAM) class device. <!-- add measured tok/s -->

## License and usage restrictions

This model is a Derivative Work under the **Kanana Open License Agreement**.

- Full text: see the bundled [LICENSE](./LICENSE) file
- Use is subject to KAKAO's **Guidelines For Responsible AI** (prohibited use policy), and anyone
  redistributing must notify downstream users that the same restrictions apply.
- Offering it as an API/cloud service, delivering it via SI/on-premise, or **providing an on-device
  product that embeds it to third parties** may require a separate commercial license from KAKAO (License §4.1).

Copyright © KAKAO Corp. All Rights Reserved.

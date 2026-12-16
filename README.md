# Kanana-2-1.3B-Instruct 4-bit Quantization (GGUF Q4_K_M)

A pipeline that quantizes [kakaocorp/kanana-2-1.3b-instruct](https://huggingface.co/kakaocorp/kanana-2-1.3b-instruct)
to **Q4_K_M GGUF** for on-device (mobile) inference, plus an evaluation of what the quantization costs.

**Powered by Kanana**

📦 Quantized model: [ssolunar/Kanana-2-1.3b-instruct-Q4_K_M-GGUF](https://huggingface.co/ssolunar/Kanana-2-1.3b-instruct-Q4_K_M-GGUF)

## TL;DR

Q4_K_M cuts the file size by **67%** and makes token generation **2.2× faster**, at the cost of **+10% perplexity**.
Korean reading comprehension and reasoning (KoBEST BoolQ / COPA / HellaSwag) stay within ±2 pp,
but negation-aware sentiment classification (**KoBEST SentiNeg) drops by 11 pp**.

## How the conversion works

- llama.cpp's `convert_hf_to_gguf.py` does not support this model's custom architecture (`Kanana2TinyForCausalLM`).
- Since the model structure is compatible with Qwen3, `config.json` is remapped to `Qwen3ForCausalLM` before conversion (`scripts/convert_qwen3map.sh`).

This drops the original SWA (sliding window attention, window 1024) layer layout and the
YaRN rope settings, so every layer runs full attention with default rope:

- **Conversations within ~1024 tokens: mathematically identical to the original**
- **Use a context of 4096 or less** (`-c 4096`)
- Well suited to short-turn on-device chatbots

## Evaluation results (f16 vs Q4_K_M)

Both GGUFs are scored with the same llama.cpp build and the same prompts, so the comparison isolates
**only the loss from quantization (f16 → Q4_K_M)**. Raw outputs are in [`results/`](results/).

| Metric | f16 | Q4_K_M | Change |
|---|---|---|---|
| File size | 2.59 GB | 0.85 GB | **−67%** |
| Prompt processing pp512 (tok/s) | 5849 | 5499 | −6% |
| Token generation tg128 (tok/s) | 68.3 | 151.0 | **×2.2** |
| Perplexity, Korean (BoolQ paragraphs, c=512) | 23.12 ± 0.29 | 25.51 ± 0.32 | **+10.3%** |
| Perplexity, wikitext-2 (c=512) | 19.02 ± 0.15 | 20.95 ± 0.17 | **+10.2%** |
| KoBEST BoolQ acc (n=1404) | 78.4 | 76.9 | −1.5 pp |
| KoBEST COPA acc (n=1000) | 74.3 | 74.1 | −0.2 pp |
| KoBEST HellaSwag acc_norm (n=500) | 55.6 | 57.8 | +2.2 pp |
| KoBEST SentiNeg acc (n=397) | 93.2 | 82.1 | **−11.1 pp** |

**Setup.** Google Colab, NVIDIA T4, llama.cpp build `603610e` (CUDA, all layers offloaded).
KoBEST: 0-shot, full test splits, log-likelihood scoring of each answer choice
(prompt formats follow the lm-evaluation-harness KoBEST tasks).

### Discussion

**Generation speed scales with memory, not compute.** Generating a token reads every weight once, so it is
memory-bandwidth bound: a 3× smaller model generates 2.2× faster (the gap is dequantization and fixed overhead).
Prompt processing is compute bound, so it gains nothing and even loses 6% to the extra dequantization work.

**Perplexity loss is larger than the commonly quoted "a few %".** Those figures mostly come from 7B+ models.
A 1.3B model has less redundancy per weight, so the same rounding error costs more. The loss is almost
identical in Korean (+10.3%) and English (+10.2%), which suggests the damage is spread evenly rather than
concentrated in one language's representations.

**Most task accuracy survives.** BoolQ, COPA and HellaSwag move by at most 2.2 pp, within about one to two
standard errors (≈1.1–2.2 pp), and HellaSwag even goes up — noise in both directions. A 10% perplexity
increase spread over the whole vocabulary rarely flips which answer has the highest probability.

**SentiNeg is the exception (−11.1 pp, ≈5 standard errors).** The 50-sample pilot showed the same direction
(92 → 88). SentiNeg asks the model to choose between two single words, "부정" (negative) and "긍정" (positive),
for sentences that contain negation. Hypothesis: quantization error shifts the model's prior preference between
those two label tokens, and negated sentences have small probability margins, so a small bias flips many answers
regardless of how well the sentence is understood. This is not verified yet: checking whether Q4_K_M's errors
lean toward one label requires saving per-item predictions.

**Takeaway.** For short-turn chat on a phone, Q4_K_M is a good trade: a third of the memory and twice the speed
with general comprehension intact. Tasks decided by a small probability gap between labels (such as
sentiment with negation) should be re-validated before relying on the quantized model.

### Limitations

- The original model card reports no KoBEST scores, so whether the f16 GGUF reproduces the original model's accuracy is not checked here.
- The effect of the Qwen3 mapping (SWA/YaRN removal) is not covered: both sides of the comparison use it.
- Speeds were measured on a T4 GPU, not on the target mobile CPU.
- The Korean perplexity text reuses the BoolQ paragraphs, so it is only valid for comparing f16 against Q4_K_M, not against other models.
- KoBEST is public and may appear in the model's training data; this affects both models equally.

## Requirements

- Linux (or Colab), Python 3.10+
- git, cmake, a C++ compiler (without cmake, `pip install cmake ninja` works)
- ~10GB free disk (original ~2.6GB + f16 GGUF ~2.6GB + Q4_K_M ~0.85GB + build)
- No GPU needed for conversion/quantization (CPU only). Evaluation is much faster on a GPU.

## Usage

### Local (Linux)

```bash
git clone https://github.com/ssolunar/kanana-quant.git
cd kanana-quant
bash scripts/quantize.sh          # set up env → build llama.cpp → download model
                                  # (step [4/6] conversion fails due to unsupported arch — expected)
bash scripts/convert_qwen3map.sh  # Qwen3 mapping → f16 GGUF → Q4_K_M quantization → smoke test
```

### Colab

```python
!git clone https://github.com/ssolunar/kanana-quant.git
%cd kanana-quant
!bash scripts/quantize.sh
!bash scripts/convert_qwen3map.sh
```

This produces `Kanana-2-1.3b-instruct-Q4_K_M.gguf` (~0.85GB).
Load it in any GGUF runtime (llama.cpp / Ollama / LM Studio / PocketPal, ...):

```bash
./llama.cpp/build/bin/llama-cli -m Kanana-2-1.3b-instruct-Q4_K_M.gguf -cnv -c 4096
```

### Evaluation

```bash
LIMIT=1500 bash scripts/eval.sh   # LIMIT = max samples per KoBEST task; 1500 covers every full test split
```

Results are written to `results/` (set `RESULTS=` to change it, e.g. a mounted Google Drive folder on Colab).
For GPU speed and perplexity numbers, build llama.cpp with `-DGGML_CUDA=ON`.
KoBEST runs through `llama-cpp-python`; if no prebuilt CUDA wheel matches your Python version it falls back to
CPU, which takes a few hours for the full test splits.

### Upload to Hugging Face (optional)

```bash
bash scripts/upload_hf.sh <your-hf-username>   # requires: hf auth login (write token)
```

## Repository layout

- `scripts/quantize.sh` — environment setup, llama.cpp build, original model download
- `scripts/convert_qwen3map.sh` — Qwen3 architecture mapping + Q4_K_M quantization (core)
- `scripts/eval.sh`, `scripts/eval_kobest.py` — f16 vs Q4_K_M evaluation (perplexity, KoBEST, speed)
- `scripts/upload_hf.sh` — uploads the quantized model + license files to HF
- `results/` — raw evaluation outputs
- `release/` — files shipped with the model (MODEL_CARD, NOTICE, LICENSE)
- `test/prompts.txt` — Korean test prompts for before/after quality comparison

## License

The original model and the quantized model (a Derivative Work) are governed by the
**Kanana Open License Agreement** ([release/LICENSE](release/LICENSE)). Obligations when redistributing:

- Keep the `Kanana-` prefix in the model name
- Include the full LICENSE and NOTICE files, and display "Powered by Kanana"
- State that the model was modified (quantized), and notify users that the Responsible AI guidelines apply

Providing a **product that embeds the model to third parties** may require a separate commercial
license from KAKAO under License §4.1(iii).

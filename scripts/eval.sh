#!/usr/bin/env bash
# 양자화 품질 평가: f16 GGUF vs Q4_K_M GGUF (같은 조건, 같은 llama.cpp)
#   1) 파일 크기  2) 속도(llama-bench)  3) perplexity (한국어 + wikitext-2)  4) KoBEST 0-shot
# 사전 조건: scripts/convert_qwen3map.sh 완료 (두 .gguf가 레포 루트에 있어야 함)
# Colab: 결과를 Drive에 두려면 먼저 drive.mount 후 RESULTS=/content/drive/MyDrive/kanana-eval 로 지정
# 사용: bash scripts/eval.sh            (LIMIT=500 기본, 환경변수로 조절)
set -euo pipefail
cd "$(cd "$(dirname "$0")/.." && pwd)"
source .venv/bin/activate 2>/dev/null || true

LIMIT=${LIMIT:-500}
RESULTS=${RESULTS:-results}
BIN=./llama.cpp/build/bin
MODELS=(kanana-2-1.3b-instruct-f16.gguf Kanana-2-1.3b-instruct-Q4_K_M.gguf)
mkdir -p "$RESULTS"

for m in "${MODELS[@]}"; do [ -f "$m" ] || { echo "없음: $m (convert_qwen3map.sh 먼저)"; exit 1; }; done
pip install -q "llama-cpp-python" --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cu124 \
  || pip install -q llama-cpp-python   # GPU 휠 실패 시 CPU 빌드(느림)

python scripts/eval_kobest.py --make-ppl-corpus "$RESULTS/ppl_ko.txt"
if [ ! -f "$RESULTS/wiki.test.raw" ]; then
  # 실패해도 한국어 PPL/KoBEST는 계속 진행 (wikitext PPL만 건너뜀)
  (bash llama.cpp/scripts/get-wikitext-2.sh >/dev/null && mv wikitext-2-raw/wiki.test.raw "$RESULTS/") || echo "wikitext-2 다운로드 실패, 건너뜀"
fi

ls -l "${MODELS[@]}" | tee "$RESULTS/sizes.txt"
for m in "${MODELS[@]}"; do
  tag=${m%.gguf}
  echo "=== $tag ==="
  $BIN/llama-bench -m "$m" -p 512 -n 128 -ngl 99 -o md | tee "$RESULTS/$tag.bench.md"
  $BIN/llama-perplexity -m "$m" -f "$RESULTS/ppl_ko.txt" -c 512 -ngl 99 2>&1 | tail -3 | tee "$RESULTS/$tag.ppl_ko.txt"
  [ -f "$RESULTS/wiki.test.raw" ] && $BIN/llama-perplexity -m "$m" -f "$RESULTS/wiki.test.raw" -c 512 -ngl 99 2>&1 | tail -3 | tee "$RESULTS/$tag.ppl_wiki.txt"
  python scripts/eval_kobest.py "$m" --limit "$LIMIT" --out "$RESULTS/$tag.kobest.json"
done
echo "완료: $RESULTS/ 의 결과를 README '평가 결과' 표에 옮기고 고찰을 작성하세요."

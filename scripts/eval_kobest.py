"""KoBEST(boolq/copa/hellaswag/sentineg) 0-shot loglikelihood 평가 + 한국어 perplexity 코퍼스 생성.
f16 GGUF와 Q4_K_M GGUF를 같은 코드/같은 프롬프트로 채점해 '양자화로 인한 손실'만 분리한다.
(프롬프트 형식은 lm-evaluation-harness kobest 태스크를 따름)
사용: python scripts/eval_kobest.py MODEL.gguf [--limit N] [--out results/x.json]
      python scripts/eval_kobest.py --make-ppl-corpus results/ppl_ko.txt
"""
import argparse, json, sys, urllib.request
import numpy as np

URL = "https://huggingface.co/datasets/skt/kobest_v1/resolve/main/{}/test.jsonl"


def load(task):
    return [json.loads(l) for l in urllib.request.urlopen(URL.format(task), timeout=60).read().decode().splitlines()]


def build(task, d):
    """-> (context, [continuations], gold_idx)"""
    if task == "boolq":
        return f"{d['paragraph']} 질문: {d['question']} 답변:", [" 아니오", " 예"], d["label"]
    if task == "sentineg":
        return f"문장: {d['sentence']} 긍부정:", [" 부정", " 긍정"], d["label"]
    if task == "copa":
        conn = {"원인": " 왜냐하면", "결과": " 그래서"}[d["question"]]
        ctx = d["premise"].rstrip(".?!") + conn
        return ctx, [" " + d["alternative_1"], " " + d["alternative_2"]], d["label"]
    if task == "hellaswag":
        return d["context"], [" " + d[f"ending_{i}"] for i in range(1, 5)], d["label"]


def loglik(llm, ctx, cont, n_ctx):
    c = llm.tokenize(ctx.encode(), add_bos=True)
    t = llm.tokenize(cont.encode(), add_bos=False)
    c = c[-(n_ctx - len(t)):]  # 길면 context 앞부분을 자름
    ids = c + t
    llm.reset()
    llm.eval(ids)
    # 정답 토큰을 예측하는 위치의 logits만 log-softmax (전체 시퀀스×vocab 계산은 느림)
    rows = np.asarray(llm.scores[len(c) - 1 : len(ids) - 1], dtype=np.float64)
    m = rows.max(-1, keepdims=True)
    lp = rows - (m + np.log(np.exp(rows - m).sum(-1, keepdims=True)))
    return sum(lp[i, tok] for i, tok in enumerate(t)), len(cont)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("model", nargs="?")
    ap.add_argument("--limit", type=int, default=500)
    ap.add_argument("--out")
    ap.add_argument("--make-ppl-corpus")
    a = ap.parse_args()

    if a.make_ppl_corpus:  # BoolQ 지문을 이어붙여 한국어 perplexity용 텍스트 생성
        open(a.make_ppl_corpus, "w", encoding="utf-8").write("\n".join(d["paragraph"] for d in load("boolq")))
        return

    from llama_cpp import Llama
    n_ctx = 2048
    llm = Llama(model_path=a.model, n_ctx=n_ctx, logits_all=True, n_gpu_layers=-1, verbose=False)
    res = {}
    for task in ["boolq", "copa", "hellaswag", "sentineg"]:
        data = load(task)[: a.limit]
        acc = accn = 0
        for d in data:
            ctx, conts, gold = build(task, d)
            s = [loglik(llm, ctx, c, n_ctx) for c in conts]
            acc += int(np.argmax([x[0] for x in s]) == gold)
            accn += int(np.argmax([x[0] / x[1] for x in s]) == gold)  # 글자 수 정규화
        res[task] = {"n": len(data), "acc": acc / len(data), "acc_norm": accn / len(data)}
        print(task, res[task], flush=True)
    if a.out:
        json.dump(res, open(a.out, "w"), indent=2)


if __name__ == "__main__":
    sys.exit(main())

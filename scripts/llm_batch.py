"""GPU batch job: answer extraction requests with vLLM and guided JSON decoding.

Standalone on purpose (only vLLM + stdlib), so it runs in the stock vLLM image.

Input:  <dir>/requests.jsonl  one {"key", "system", "user"} per line
        <dir>/schema.json     JSON schema of the answer
Output: <dir>/answers.jsonl   one {"key", "answer"} per line (appended, resumable)
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dir", type=Path, required=True)
    parser.add_argument("--model", default="Qwen/Qwen2.5-14B-Instruct-AWQ")
    parser.add_argument("--max-model-len", type=int, default=8192)
    parser.add_argument("--chunk", type=int, default=256)
    parser.add_argument("--limit", type=int, default=0, help="only the first N open requests")
    args = parser.parse_args()

    from vllm import LLM, SamplingParams
    from vllm.sampling_params import GuidedDecodingParams

    schema = json.loads((args.dir / "schema.json").read_text())
    requests = [json.loads(line) for line in (args.dir / "requests.jsonl").open()]
    answers_path = args.dir / "answers.jsonl"
    done = set()
    if answers_path.exists():
        done = {json.loads(line)["key"] for line in answers_path.open()}
    todo = [r for r in requests if r["key"] not in done]
    if args.limit:
        todo = todo[: args.limit]
    print(f"{len(requests)} requests, {len(done)} done, {len(todo)} to do", flush=True)
    if not todo:
        return

    llm = LLM(
        model=args.model,
        max_model_len=args.max_model_len,
        enable_prefix_caching=True,  # system prompt + field list are shared
        gpu_memory_utilization=0.90,
    )
    params = SamplingParams(
        temperature=0.0,
        max_tokens=2048,
        guided_decoding=GuidedDecodingParams(json=schema),
    )
    for start in range(0, len(todo), args.chunk):
        chunk = todo[start : start + args.chunk]
        started = time.time()
        conversations = [
            [{"role": "system", "content": r["system"]}, {"role": "user", "content": r["user"]}]
            for r in chunk
        ]
        outputs = llm.chat(conversations, params, use_tqdm=False)
        with answers_path.open("a") as fh:
            for request, output in zip(chunk, outputs, strict=True):
                fh.write(
                    json.dumps({"key": request["key"], "answer": output.outputs[0].text}) + "\n"
                )
        print(f"{start + len(chunk)}/{len(todo)} in {time.time() - started:.0f}s", flush=True)


if __name__ == "__main__":
    main()

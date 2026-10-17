"""GPU batch job: answer extraction requests with vLLM and guided JSON decoding.

Standalone on purpose (only vLLM + stdlib), so it runs in the stock vLLM image.

Input:  <dir>/requests.jsonl  one {"key", "system", "user"[, "schema_id"]} per line
        <dir>/schemas.json    {schema_id: JSON schema} (per-request schemas), or
        <dir>/schema.json     one JSON schema for all requests
Output: <dir>/answers.jsonl   one {"key", "answer"} per line, valid JSON only (resumable)
        <dir>/errors.jsonl    requests whose output was not valid JSON (skipped unless
                              --retry-errors)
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
    parser.add_argument("--retry-errors", action="store_true")
    parser.add_argument("--tensor-parallel", type=int, default=1, help="GPUs per model")
    parser.add_argument("--priority", type=Path, help="file with keys to process first")
    # Without this option the JSON grammar allows unlimited whitespace and models can get
    # stuck emitting it until max_tokens (seen with Qwen2.5-14B: 18/20 broken answers).
    parser.add_argument("--backend", default="xgrammar:disable-any-whitespace")
    args = parser.parse_args()

    from vllm import LLM, SamplingParams
    from vllm.sampling_params import GuidedDecodingParams

    schemas_path = args.dir / "schemas.json"
    schemas = (
        json.loads(schemas_path.read_text())
        if schemas_path.exists()
        else {None: json.loads((args.dir / "schema.json").read_text())}
    )
    requests = [json.loads(line) for line in (args.dir / "requests.jsonl").open()]
    answers_path = args.dir / "answers.jsonl"
    errors_path = args.dir / "errors.jsonl"
    done = _done(answers_path)
    if not args.retry_errors:
        done |= _done(errors_path)
    todo = [r for r in requests if (r["key"], r.get("text_hash")) not in done]
    if args.priority and args.priority.exists():
        first = {json.loads(line)["key"] for line in args.priority.open()}
        # stable sort: priority listings first; request keys may carry a "#part" suffix
        todo.sort(key=lambda r: r["key"].split("#")[0] not in first)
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
        guided_decoding_backend=args.backend,  # engine-level since vLLM V1
        tensor_parallel_size=args.tensor_parallel,
    )
    params = {
        schema_id: SamplingParams(
            temperature=0.0,
            max_tokens=2048,
            guided_decoding=GuidedDecodingParams(json=schema),
        )
        for schema_id, schema in schemas.items()
    }
    for start in range(0, len(todo), args.chunk):
        chunk = todo[start : start + args.chunk]
        started = time.time()
        conversations = [
            [{"role": "system", "content": r["system"]}, {"role": "user", "content": r["user"]}]
            for r in chunk
        ]
        chunk_params = [params[r.get("schema_id")] for r in chunk]
        outputs = llm.chat(conversations, chunk_params, use_tqdm=False)
        valid = 0
        with answers_path.open("a") as good, errors_path.open("a") as bad:
            for request, output in zip(chunk, outputs, strict=True):
                text = output.outputs[0].text
                record = {
                    "key": request["key"],
                    "text_hash": request.get("text_hash"),
                    "answer": text,
                }
                target = good if _is_json_object(text) else bad
                target.write(json.dumps(record) + "\n")
                valid += target is good
        elapsed = time.time() - started
        print(
            f"{start + len(chunk)}/{len(todo)} in {elapsed:.0f}s, valid {valid}/{len(chunk)}",
            flush=True,
        )


def _done(path: Path) -> set[tuple[str, str | None]]:
    """(key, text_hash) pairs already processed; a changed text is processed again."""
    if not path.exists():
        return set()
    return {(r["key"], r.get("text_hash")) for r in map(json.loads, path.open())}


def _is_json_object(text: str) -> bool:
    try:
        return isinstance(json.loads(text), dict)
    except json.JSONDecodeError:
        return False


if __name__ == "__main__":
    main()

import argparse
import fcntl
import hashlib
import json
import math
import os
import time
from dataclasses import asdict
from pathlib import Path

import torch
import transformers
from transformers import AutoModelForCausalLM, AutoTokenizer

from grade import score_answer
from protocols import PROTOCOLS, WORDS, render_prompt

DATASET = Path("data/cases.jsonl")
MODEL_REVISION = "c1899de289a04d12100db370d81485cdf75e47ca"
MODEL_ID = "Qwen/Qwen3-0.6B"
SEED = 886
BATCH_SIZE = 16
SAMPLE_SETTINGS = {"temperature": 0.6, "top_p": 0.95, "top_k": 20, "min_p": 0.0}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def result(case, prediction, status, choice=None, slot=None, **fields):
    return {
        "prompt_id": case["prompt_id"],
        "prediction": prediction,
        "status": status,
        "choice": choice,
        "slot": slot,
        "raw": None,
        "limit": False,
        "probabilities": None,
        **fields,
    }


class Model:
    def __init__(self):
        if not torch.cuda.is_available():
            raise RuntimeError("Slurm task has no visible CUDA GPU")
        snapshot = Path.home() / ".cache/huggingface/hub/models--Qwen--Qwen3-0.6B/snapshots" / MODEL_REVISION
        self.tokenizer = AutoTokenizer.from_pretrained(snapshot, local_files_only=True)
        self.tokenizer.padding_side = "left"
        self.model = AutoModelForCausalLM.from_pretrained(
            snapshot,
            local_files_only=True,
            dtype=torch.float16,
            device_map={"": "cuda:0"},
        ).eval()
        self.device = self.model.device
        self.think_end = self.tokenizer.convert_tokens_to_ids("</think>")
        eos = self.model.generation_config.eos_token_id
        self.eos_ids = {eos} if isinstance(eos, int) else set(eos or [])

    @torch.inference_mode()
    def predict(self, cases, protocol, batch_seed):
        prompts, options = zip(*(render_prompt(case, protocol) for case in cases))
        rendered = [
            self.tokenizer.apply_chat_template(
                [{"role": "user", "content": prompt}],
                tokenize=False,
                add_generation_prompt=True,
                enable_thinking=protocol.thinking,
            )
            for prompt in prompts
        ]
        if protocol.method == "likelihood":
            return self.score_candidates(cases, rendered, options)

        inputs = self.tokenizer(rendered, padding=True, add_special_tokens=False, return_tensors="pt").to(self.device)
        if protocol.sample:
            torch.manual_seed(batch_seed)
        settings = SAMPLE_SETTINGS if protocol.sample else {"temperature": None, "top_p": None, "top_k": None}
        generated = self.model.generate(
            **inputs,
            do_sample=protocol.sample,
            max_new_tokens=protocol.max_new_tokens,
            pad_token_id=self.tokenizer.pad_token_id,
            **settings,
        )
        batch_ids = generated[:, inputs.input_ids.shape[1]:].tolist()
        outputs = []
        for case, choices, ids in zip(cases, options, batch_ids):
            stop = next((i for i, token in enumerate(ids) if token in self.eos_ids), None)
            limit = stop is None and len(ids) == protocol.max_new_tokens
            ids = ids if stop is None else ids[:stop]
            raw = self.tokenizer.decode(ids, skip_special_tokens=False)
            fields = {"raw": raw, "limit": limit, "generated_tokens": len(ids), "options": choices}
            if protocol.thinking:
                if self.think_end not in ids:
                    status = "thinking_truncated" if limit else "missing_thinking_end"
                    outputs.append(result(case, None, status, **fields))
                    continue
                end = len(ids) - 1 - ids[::-1].index(self.think_end)
                ids = ids[end + 1:]
            answer = self.tokenizer.decode(ids, skip_special_tokens=True)
            prediction, status, choice, slot, exact = score_answer(answer, protocol, choices)
            outputs.append(result(case, prediction, status, choice, slot, answer=answer, exact=exact, **fields))
        return outputs

    def score_candidates(self, cases, rendered, options):
        contexts = self.tokenizer(rendered, add_special_tokens=False).input_ids
        candidates = [list(choices) if choices else [(word, word) for word in WORDS] for choices in options]
        completed = [prompt + choice for prompt, choices in zip(rendered, candidates) for choice, _ in choices]
        sequences = self.tokenizer(completed, add_special_tokens=False).input_ids
        suffixes = []
        for sequence, context in zip(sequences, (ids for ids in contexts for _ in range(2))):
            if sequence[:len(context)] != context or len(sequence) == len(context):
                raise ValueError("Candidate changes tokenization at the chat-template boundary")
            suffixes.append(sequence[len(context):])

        if all(len(suffix) == 1 for suffix in suffixes):
            inputs = self.tokenizer.pad({"input_ids": contexts}, padding=True, return_tensors="pt").to(self.device)
            logits = self.model(**inputs, use_cache=False, logits_to_keep=1).logits[:, -1, :].float()
            candidate_ids = torch.tensor(suffixes, device=self.device).view(-1, 2)
            log_scores = logits.log_softmax(dim=-1).gather(1, candidate_ids).flatten().tolist()
        else:
            max_length = max(map(len, suffixes))
            inputs = self.tokenizer.pad({"input_ids": sequences}, padding=True, return_tensors="pt").to(self.device)
            logits = self.model(**inputs, use_cache=False, logits_to_keep=max_length + 1).logits
            log_scores = []
            for i, suffix in enumerate(suffixes):
                row = logits[i, -len(suffix) - 1:-1, :].float().log_softmax(dim=-1)
                ids = torch.tensor(suffix, device=self.device).unsqueeze(1)
                log_scores.append(row.gather(1, ids).sum().item())

        outputs = []
        for i, (case, choices) in enumerate(zip(cases, candidates)):
            scores = log_scores[2 * i:2 * i + 2]
            peak = max(scores)
            relative = [math.exp(score - peak) for score in scores]
            probabilities = {word: value / sum(relative) for (_, word), value in zip(choices, relative)}
            fields = {
                "probabilities": probabilities,
                "candidate_mass": math.exp(peak) * sum(relative),
                "candidates": [
                    {"choice": choice, "word": word, "log_probability": score, "token_ids": tokens}
                    for (choice, word), score, tokens in zip(choices, scores, suffixes[2 * i:2 * i + 2])
                ],
                "options": options[i],
            }
            if scores[0] == scores[1]:
                outputs.append(result(case, None, "candidate_tie", **fields))
            else:
                slot = int(scores[1] > scores[0])
                choice, word = choices[slot]
                outputs.append(result(case, word, "valid", choice, slot if options[i] else None, **fields))
        return outputs


def read_completed(file, cases):
    file.seek(0)
    content = file.read()
    if content and not content.endswith("\n"):
        length = content.rfind("\n") + 1
        file.truncate(len(content[:length].encode("utf-8")))
        file.flush()
        content = content[:length]
    completed = set()
    expected = {case["prompt_id"] for case in cases}
    for line in content.splitlines():
        row_id = json.loads(line)["prompt_id"]
        if row_id not in expected or row_id in completed:
            raise ValueError(f"Unexpected or duplicate prediction: {row_id}")
        completed.add(row_id)
    return completed


def evaluate(model, protocol, cases, run_dir, dataset_hash):
    run_dir.mkdir(parents=True, exist_ok=True)
    output_path = run_dir / f"{protocol.name}.jsonl"
    metadata_path = run_dir / f"{protocol.name}.meta.json"
    metadata = {
        "protocol": protocol.name,
        "settings": asdict(protocol),
        "sampling": SAMPLE_SETTINGS if protocol.sample else None,
        "dataset_sha256": dataset_hash,
        "model_id": MODEL_ID,
        "model_revision": MODEL_REVISION,
        "experiment_sha256": {name: sha256(Path(name)) for name in ("run_protocol.py", "protocols.py", "grade.py")},
        "seed": SEED,
        "batch_size": BATCH_SIZE,
        "dtype": str(model.model.dtype),
        "torch": torch.__version__,
        "transformers": transformers.__version__,
        "expected_rows": len(cases),
    }
    start = time.monotonic()
    with output_path.open("a+", encoding="utf-8") as output:
        fcntl.flock(output, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if metadata_path.exists():
            if json.loads(metadata_path.read_text(encoding="utf-8")) != metadata:
                raise ValueError(f"Run settings changed for {protocol.name}")
        else:
            temp = metadata_path.with_suffix(".tmp")
            temp.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
            temp.replace(metadata_path)
        completed = read_completed(output, cases)
        print(f"{protocol.name}: starting ({len(completed)}/{len(cases)} saved)")
        for index in range(0, len(cases), BATCH_SIZE):
            batch = cases[index:index + BATCH_SIZE]
            missing = [case for case in batch if case["prompt_id"] not in completed]
            if not missing:
                continue
            # Regenerate the original batch on resume to keep sampled rows aligned.
            rows = model.predict(batch, protocol, SEED + index)
            pending = [row for row in rows if row["prompt_id"] not in completed]
            output.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in pending)
            output.flush()
            os.fsync(output.fileno())
            completed.update(row["prompt_id"] for row in pending)
            if index // BATCH_SIZE % 5 == 0 or len(completed) == len(cases):
                print(f"{protocol.name}: {len(completed)}/{len(cases)} in {time.monotonic() - start:.1f}s")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("run_id")
    parser.add_argument("--index", type=int, choices=range(len(PROTOCOLS)))
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    if not args.run_id.replace("-", "").replace("_", "").isalnum():
        parser.error("run ID may only contain letters, digits, hyphens, and underscores")
    if args.smoke == (args.index is not None):
        parser.error("Specify exactly one of --smoke or --index")

    all_cases = [json.loads(line) for line in DATASET.read_text(encoding="utf-8").splitlines()]
    if len(all_cases) != 1300 or len({case["prompt_id"] for case in all_cases}) != len(all_cases):
        raise ValueError("Expected 1,300 frozen cases with unique IDs")
    dataset_hash = sha256(DATASET)
    if args.smoke:
        temporal = [case for case in all_cases if case["kind"] == "temporal"]
        controls = [case for case in all_cases if case["kind"] == "control"]
        cases = temporal[:8] + controls[:4]
        protocols = PROTOCOLS
    else:
        cases = all_cases
        protocols = (PROTOCOLS[args.index],)
    model = Model()
    print(f"{MODEL_ID}@{MODEL_REVISION} on {torch.cuda.get_device_name()} ({model.model.dtype})")
    for protocol in protocols:
        evaluate(model, protocol, cases, Path("results") / args.run_id, dataset_hash)


if __name__ == "__main__":
    main()

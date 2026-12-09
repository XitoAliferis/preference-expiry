import math

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from .grade import score_answer
from .protocols import WORDS, render_prompt

SAMPLE_SETTINGS = {"temperature": 0.6, "top_p": 0.95, "top_k": 20, "min_p": 0.0}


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


class Runner:
    """Run one checkpoint on a batch of prompts, then grade its answers."""

    def __init__(self, snapshot):
        if not torch.cuda.is_available():
            raise RuntimeError("Slurm task has no visible CUDA GPU")
        self.tokenizer = AutoTokenizer.from_pretrained(snapshot, local_files_only=True)
        self.tokenizer.padding_side = "left"
        self.model = AutoModelForCausalLM.from_pretrained(
            snapshot,
            local_files_only=True,
            dtype=torch.float16,
            device_map={"": "cuda:0"},
        ).eval()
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

        inputs = self.tokenizer(rendered, padding=True, add_special_tokens=False, return_tensors="pt").to(self.model.device)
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
                ids = ids[len(ids) - ids[::-1].index(self.think_end):]
            answer = self.tokenizer.decode(ids, skip_special_tokens=True)
            prediction, status, choice, slot, exact = score_answer(answer, protocol, choices)
            outputs.append(result(case, prediction, status, choice, slot, answer=answer, exact=exact, **fields))
        return outputs

    def candidate_logits(self, token_ids, positions):
        inputs = self.tokenizer.pad(
            {"input_ids": token_ids}, padding=True, return_tensors="pt",
        ).to(self.model.device)
        return self.model(**inputs, use_cache=False, logits_to_keep=positions).logits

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
            logits = self.candidate_logits(contexts, 1)[:, -1, :].float()
            candidate_ids = torch.tensor(suffixes, device=self.model.device).view(-1, 2)
            log_scores = logits.log_softmax(dim=-1).gather(1, candidate_ids).flatten().tolist()
        else:
            max_length = max(map(len, suffixes))
            logits = self.candidate_logits(sequences, max_length + 1)
            log_scores = []
            for i, suffix in enumerate(suffixes):
                row = logits[i, -len(suffix) - 1:-1, :].float().log_softmax(dim=-1)
                ids = torch.tensor(suffix, device=self.model.device).unsqueeze(1)
                log_scores.append(row.gather(1, ids).sum().item())

        outputs = []
        for i, (case, choices) in enumerate(zip(cases, candidates)):
            scores = log_scores[2 * i:2 * i + 2]
            peak = max(scores)
            relative = [math.exp(score - peak) for score in scores]
            total = sum(relative)
            probabilities = {word: value / total for (_, word), value in zip(choices, relative)}
            fields = {
                "probabilities": probabilities,
                "candidate_mass": math.exp(peak) * total,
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

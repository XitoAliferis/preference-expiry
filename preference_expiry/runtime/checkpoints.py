from pathlib import Path

CACHE = Path(__file__).resolve().parent / "model_cache/hub"
REVISIONS = {
    "0.6b": "c1899de289a04d12100db370d81485cdf75e47ca",
    "1.7b": "70d244cc86ccca08cf5af4e1e306ecf908b1ad5e",
    "4b": "1cfa9a7208912126459214e8b04321603b3df60c",
    "8b": "b968826d9c46dd6066d109eabc6255188de91218",
}


def model_id(size):
    return f"Qwen/Qwen3-{size.upper()}"


def snapshot(size):
    folder = f"models--{model_id(size).replace('/', '--')}/snapshots/{REVISIONS[size]}"
    local = CACHE / folder
    old_cache = Path.home() / ".cache/huggingface/hub" / folder
    return old_cache if size == "0.6b" and not local.exists() else local


def download(size):
    from huggingface_hub import snapshot_download

    snapshot_download(
        model_id(size), revision=REVISIONS[size], cache_dir=CACHE, token=False,
        allow_patterns=["*.json", "*.txt", "*.safetensors"],
    )

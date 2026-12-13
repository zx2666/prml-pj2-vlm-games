"""Check the selected adapter changed and that the full HF export is loadable."""

import argparse
import json
from math import isfinite
from pathlib import Path

from safetensors import safe_open
from transformers import AutoConfig, AutoProcessor


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("model", type=Path)
    args = parser.parse_args()

    state = json.loads((args.checkpoint / "trainer_state.json").read_text(encoding="utf-8"))
    loss = state["best_metric"]
    if loss is None or not isfinite(loss):
        raise ValueError("The selected checkpoint does not have a finite validation loss")
    best_path = state.get("best_model_checkpoint")
    if not best_path or Path(best_path).resolve() != args.checkpoint.resolve():
        raise ValueError("The selected checkpoint does not match the validation-selected path")

    with safe_open(args.checkpoint / "adapter_model.safetensors", framework="pt") as adapter:
        updated = any(
            adapter.get_tensor(name).count_nonzero().item()
            for name in adapter.keys()
            if ".lora_B." in name
        )
    if not updated:
        raise ValueError("The selected LoRA checkpoint has no updated B matrix")

    index = args.model / "model.safetensors.index.json"
    shards = (
        set(json.loads(index.read_text(encoding="utf-8"))["weight_map"].values())
        if index.exists() else {"model.safetensors"}
    )
    for shard in sorted(shards):
        with safe_open(args.model / shard, framework="pt") as weights:
            if not weights.keys():
                raise ValueError(f"Empty model shard: {shard}")
    config = AutoConfig.from_pretrained(args.model, local_files_only=True)
    processor = AutoProcessor.from_pretrained(args.model, local_files_only=True)
    if config.model_type != "qwen2_5_vl" or not processor.chat_template:
        raise ValueError("Expected Qwen2.5-VL with a usable chat template")
    print(json.dumps({
        "checkpoint": str(args.checkpoint),
        "optimizer_steps_at_checkpoint": state["global_step"],
        "domain_validation_loss": loss,
        "model": str(args.model),
        "weight_shards": sorted(shards),
        "lora_parameters_updated": updated,
    }, indent=2))


if __name__ == "__main__":
    main()

"""Merge the LoRA adapter into the unquantized base model, ready for GGUF conversion.

Usage: python scripts/merge_adapter.py --adapter runs/llm/r16/adapter --out runs/llm/merged
"""

import argparse
from pathlib import Path

import torch
import yaml
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

ROOT = Path(__file__).parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adapter", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    config = yaml.safe_load((ROOT / "configs" / "llm.yaml").read_text(encoding="utf-8"))
    base = AutoModelForCausalLM.from_pretrained(
        config["base_model"], revision=config["base_revision"], dtype=torch.float16
    )
    merged = PeftModel.from_pretrained(base, str(args.adapter)).merge_and_unload()
    merged.save_pretrained(args.out)
    AutoTokenizer.from_pretrained(
        config["base_model"], revision=config["base_revision"]
    ).save_pretrained(args.out)
    print(f"merged model in {args.out}")


if __name__ == "__main__":
    main()

"""Fine-tune the code model with QLoRA (4-bit NF4) using peft and trl.

Usage, on a Kaggle GPU:
  python scripts/train_qlora.py --name smoke --smoke 40
  python scripts/train_qlora.py --name r16 --resume
  python scripts/train_qlora.py --name r8 --set rank=8 --set alpha=16 --limit 4000
`--tiny` replaces the model by a very small random one, to test the script without a GPU.
"""

import argparse
import json
import time
from pathlib import Path
from typing import Any

import torch
import yaml
from datasets import Dataset
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
from transformers import AutoModelForCausalLM, AutoTokenizer
from trl import SFTConfig, SFTTrainer

from prguard.llm.training_data import IGNORE, encode_example

ROOT = Path(__file__).parents[1]
TARGETS = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]


def load_examples(path: Path, tokenizer: Any, max_length: int, limit: int | None) -> tuple:
    encoded, dropped = [], 0
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if limit and len(encoded) >= limit:
                break
            item = json.loads(line)
            result = encode_example(tokenizer, item["messages"], item["target"], max_length)
            if result is None:
                dropped += 1
                continue
            if len(encoded) < 20:  # the loss must cover exactly the target reply
                reply = [t for t in result["labels"] if t != IGNORE]
                text = tokenizer.decode(reply[:-1])
                if text != item["target"] or reply[-1] != tokenizer.eos_token_id:
                    raise SystemExit("the unmasked labels do not decode to the target")
            encoded.append(result)
    return Dataset.from_list(encoded), dropped


def pad(batch: list[dict[str, list[int]]], pad_id: int) -> dict[str, torch.Tensor]:
    longest = max(len(item["input_ids"]) for item in batch)

    def stack(key: str, value: int) -> torch.Tensor:
        return torch.tensor([i[key] + [value] * (longest - len(i[key])) for i in batch])

    mask = [[1] * len(i["input_ids"]) + [0] * (longest - len(i["input_ids"])) for i in batch]
    return {
        "input_ids": stack("input_ids", pad_id),
        "attention_mask": torch.tensor(mask),
        "labels": stack("labels", IGNORE),
    }


def load_model(config: dict[str, Any], tiny: bool) -> tuple[Any, Any, bool]:
    """Return model, tokenizer and whether bf16 is used."""
    tokenizer = AutoTokenizer.from_pretrained(
        config["base_model"], revision=config["base_revision"]
    )
    if tiny:
        from transformers import Qwen2Config, Qwen2ForCausalLM

        small = Qwen2Config(
            vocab_size=len(tokenizer),
            hidden_size=16,
            intermediate_size=32,
            num_hidden_layers=1,
            num_attention_heads=2,
            num_key_value_heads=2,
            max_position_embeddings=config["max_length"],
        )
        return Qwen2ForCausalLM(small), tokenizer, False

    from transformers import BitsAndBytesConfig

    if not torch.cuda.is_available():
        raise SystemExit("QLoRA needs a GPU. Use --tiny to test the script without one.")
    # bf16 from Ampere (compute capability 8) on. A T4 is older, so it uses fp16.
    bf16 = torch.cuda.get_device_capability()[0] >= 8
    dtype = torch.bfloat16 if bf16 else torch.float16
    model = AutoModelForCausalLM.from_pretrained(
        config["base_model"],
        revision=config["base_revision"],
        quantization_config=BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_use_double_quant=True,
            bnb_4bit_compute_dtype=dtype,
        ),
        dtype=dtype,
        device_map={"": 0},
    )
    return prepare_model_for_kbit_training(model), tokenizer, bf16


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True)
    parser.add_argument("--data", type=Path, default=ROOT / "data" / "processed")
    parser.add_argument("--out", type=Path, default=ROOT / "runs" / "llm")
    parser.add_argument("--set", action="append", default=[], metavar="KEY=VALUE")
    parser.add_argument("--smoke", type=int, help="train on N examples for one epoch")
    parser.add_argument("--limit", type=int, help="data subset, for the ablation")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--tiny", action="store_true")
    args = parser.parse_args(argv)
    config = yaml.safe_load((ROOT / "configs" / "llm.yaml").read_text(encoding="utf-8"))
    for item in args.set:
        key, _, value = item.partition("=")
        if key not in config:
            raise SystemExit(f"unknown setting: {key}")
        config[key] = yaml.safe_load(value)

    torch.manual_seed(config["seed"])
    model, tokenizer, bf16 = load_model(config, args.tiny)
    model = get_peft_model(
        model,
        LoraConfig(
            r=config["rank"],
            lora_alpha=config["alpha"],
            lora_dropout=config["dropout"],
            target_modules=TARGETS,
            task_type="CAUSAL_LM",
        ),
    )
    model.print_trainable_parameters()

    limit = args.smoke or args.limit
    length = config["max_length"]
    train_data, train_dropped = load_examples(
        args.data / "llm_train.jsonl", tokenizer, length, limit
    )
    val_data, val_dropped = load_examples(
        args.data / "llm_val.jsonl",
        tokenizer,
        length,
        8 if args.smoke else config["max_val_examples"],
    )
    print(f"train {len(train_data)}, dropped as too long {train_dropped}; val {len(val_data)}")

    out = args.out / args.name
    gpu = torch.cuda.is_available() and not args.tiny
    trainer = SFTTrainer(
        model=model,
        processing_class=tokenizer,
        train_dataset=train_data,
        eval_dataset=val_data,
        data_collator=lambda batch: pad(batch, tokenizer.pad_token_id),
        args=SFTConfig(
            output_dir=str(out),
            seed=config["seed"],
            num_train_epochs=1 if args.smoke else config["epochs"],
            per_device_train_batch_size=config["batch_size"],
            per_device_eval_batch_size=config["batch_size"],
            gradient_accumulation_steps=config["accumulation_steps"],
            learning_rate=config["learning_rate"],
            warmup_steps=0.05,  # below 1 it means a share of all steps
            lr_scheduler_type="linear",
            gradient_checkpointing=True,
            gradient_checkpointing_kwargs={"use_reentrant": False},
            fp16=gpu and not bf16,
            bf16=gpu and bf16,
            use_cpu=args.tiny,
            eval_strategy="steps",
            eval_steps=config["eval_steps"],
            save_strategy="steps",
            save_steps=config["eval_steps"],
            save_total_limit=2,
            logging_steps=20,
            report_to="none",
            remove_unused_columns=False,
            dataset_kwargs={"skip_prepare_dataset": True},
        ),
    )
    started = time.perf_counter()
    last = sorted(out.glob("checkpoint-*"), key=lambda p: int(p.name.split("-")[1]))
    trainer.train(resume_from_checkpoint=str(last[-1]) if args.resume and last else None)
    final = trainer.evaluate()
    trainer.save_model(str(out / "adapter"))
    summary = {
        "name": args.name,
        "config": config,
        "smoke": args.smoke,
        "tiny": args.tiny,
        "train_examples": len(train_data),
        "dropped_too_long": {"train": train_dropped, "val": val_dropped},
        "val_loss": final["eval_loss"],
        "seconds_this_session": round(time.perf_counter() - started, 1),
        "peak_gpu_gb": round(torch.cuda.max_memory_allocated() / 2**30, 2) if gpu else None,
        "log": trainer.state.log_history,
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "log"}, indent=2))


if __name__ == "__main__":
    main()

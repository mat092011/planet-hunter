"""Constrain each generated token to one of the visible record IDs or the abstention symbol."""

from itertools import batched
from pathlib import Path

import torch
import yaml
from transformers import AutoModelForCausalLM, AutoTokenizer, LogitsProcessor

from competition.planet.evidence import choices, question, reverse_log
from competition.planet.train import RECIPE
from halo.model_loading.checkpoint_coverage import from_pretrained_verified
from halo.model_loading.finalization import finalize_loaded_model


def load_tokenizer():
    config = yaml.safe_load(RECIPE.read_text())
    tokenizer = AutoTokenizer.from_pretrained(
        config["model_name_or_path"], revision=config["model_revision"], padding_side="left"
    )
    tokenizer.chat_template = Path(config["chat_template"]).read_text()
    return tokenizer


def load_model(device="cuda"):
    config = yaml.safe_load(RECIPE.read_text())
    model = from_pretrained_verified(
        AutoModelForCausalLM,
        config["model_name_or_path"],
        revision=config["model_revision"],
        dtype=torch.bfloat16,
        device_map={"": device},
        attn_implementation=config["attn_implementation"],
    )
    finalize_loaded_model(model)
    return model.eval()


class EvidenceMenu(LogitsProcessor):
    """Use a fixed four-token grammar for both models, without looking up any expected decisions."""

    def __init__(self, rows, tokenizer, length, device):
        self.length = length
        menus = [choices(row) for row in rows]
        width = max(len(slot) for menu in menus for slot in menu)
        ids = []
        for menu in menus:
            tokens = []
            for slot, letters in enumerate(menu):
                pieces = [((" " if slot else "") + letter) for letter in letters]
                encodings = [tokenizer.encode(piece, add_special_tokens=False) for piece in pieces]
                if not all(len(encoding) == 1 for encoding in encodings):
                    raise ValueError(f"Expected single-token options for {pieces}")
                options = [encoding[0] for encoding in encodings]
                tokens.append(options + [options[-1]] * (width - len(options)))
            ids.append(tokens)
        self.tokens = torch.tensor(ids, device=device)

    def __call__(self, input_ids, scores):
        allowed = self.tokens[:, input_ids.shape[1] - self.length, :]
        return torch.full_like(scores, -torch.inf).scatter_(1, allowed, scores.gather(1, allowed))


class OrderAverage(LogitsProcessor):
    """Use one mean logit per ID for two orderings with the same generated prefix."""

    def __call__(self, input_ids, scores):
        if len(scores) % 2:
            raise ValueError("Both orders require equal batch sizes")
        original, reverse = scores.chunk(2)
        mean = ((original.float() + reverse.float()) * 0.5).to(scores.dtype)
        return torch.cat((mean, mean))


@torch.inference_mode()
def predict(model, tokenizer, rows, batch_size: int, *, both_orders: bool = False) -> list[list[str]]:
    """Answer each record on its own. Batching uses left padding and an explicit attention mask."""
    answers = []
    for group in batched(rows, batch_size):
        if both_orders:
            group += tuple(reverse_log(row) for row in group)
        prompts = [
            tokenizer.apply_chat_template(
                [{"role": "user", "content": question(row)}], tokenize=False, add_generation_prompt=True
            )
            for row in group
        ]
        batch = tokenizer(prompts, padding=True, add_special_tokens=False, return_tensors="pt").to(model.device)
        length = batch["input_ids"].shape[1]
        menu = EvidenceMenu(group, tokenizer, length, model.device)
        output = model.generate(
            **batch,
            max_new_tokens=4,
            do_sample=False,
            num_beams=1,
            use_cache=True,
            pad_token_id=tokenizer.pad_token_id,
            logits_processor=[OrderAverage(), menu] if both_orders else [menu],
        )
        generated = output[:, length:]
        if both_orders:
            generated, comparison = generated.chunk(2)
            if not torch.equal(generated, comparison):
                raise ValueError("The two views produced different prefixes")
            group = group[: len(generated)]
        for text, row in zip(tokenizer.batch_decode(generated), group, strict=True):
            ids = text.split()
            if len(ids) != 4 or any(letter not in options for letter, options in zip(ids, choices(row), strict=True)):
                raise ValueError("Constrained decoding failed")
            answers.append(ids)
    return answers

"""Категориальная кросс-энтропия для one-hot меток.

softmax применяется внутри log_softmax: это та же функция, что
softmax на выходном слое + categorical cross-entropy, только устойчивая
к переполнению. Эквивалентна torch.nn.functional.cross_entropy.
"""

from __future__ import annotations

import torch
import torch.nn.functional as F


def to_one_hot(labels: torch.Tensor, num_classes: int = 10) -> torch.Tensor:
    return F.one_hot(labels.long(), num_classes=num_classes).float()


def categorical_crossentropy(logits: torch.Tensor, one_hot: torch.Tensor) -> torch.Tensor:
    log_probs = F.log_softmax(logits, dim=1)
    return -(one_hot * log_probs).sum(dim=1).mean()

"""Цикл обучения: one-hot метки, categorical cross-entropy, Adam."""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import torch
from torch import nn
from torch.utils.data import DataLoader

from lab.data import augment_batch
from lab.loss import categorical_crossentropy, to_one_hot


@dataclass
class EpochStats:
    epoch: int
    train_loss: float
    train_acc: float
    val_loss: float
    val_acc: float
    lr: float
    seconds: float


@dataclass
class TrainResult:
    history: list[EpochStats] = field(default_factory=list)
    best_state: dict | None = None
    best_val_acc: float = -1.0
    best_epoch: int = -1


def set_seed(seed: int) -> None:
    torch.manual_seed(seed)


@torch.no_grad()
def evaluate(model: nn.Module, loader: DataLoader) -> tuple[float, float]:
    model.eval()
    total_loss = 0.0
    correct = 0
    total = 0
    for images, labels in loader:
        logits = model(images)
        one_hot = to_one_hot(labels)
        loss = categorical_crossentropy(logits, one_hot)
        batch = labels.shape[0]
        total_loss += float(loss) * batch
        correct += int((logits.argmax(dim=1) == labels).sum())
        total += batch
    return total_loss / total, correct / total


def train_model(
    model: nn.Module,
    train_loader: DataLoader,
    val_loader: DataLoader,
    *,
    epochs: int,
    lr: float,
    augment: bool,
    cosine: bool,
    max_batches: int | None = None,
    log_prefix: str = "",
) -> TrainResult:
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    scheduler = None
    if cosine:
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
            optimizer, T_max=epochs, eta_min=1e-5
        )

    result = TrainResult()
    for epoch in range(1, epochs + 1):
        model.train()
        started = time.perf_counter()
        total_loss = 0.0
        correct = 0
        total = 0
        for batch_index, (images, labels) in enumerate(train_loader, start=1):
            if augment:
                images = augment_batch(images)
            one_hot = to_one_hot(labels)
            optimizer.zero_grad(set_to_none=True)
            logits = model(images)
            loss = categorical_crossentropy(logits, one_hot)
            loss.backward()
            optimizer.step()

            batch = labels.shape[0]
            total_loss += float(loss.detach()) * batch
            correct += int((logits.argmax(dim=1) == labels).sum())
            total += batch
            if max_batches is not None and batch_index >= max_batches:
                break

        if max_batches is None:
            val_loss, val_acc = evaluate(model, val_loader)
        else:
            val_loss, val_acc = float("nan"), float("nan")

        current_lr = optimizer.param_groups[0]["lr"]
        if scheduler is not None:
            scheduler.step()

        stats = EpochStats(
            epoch=epoch,
            train_loss=total_loss / max(total, 1),
            train_acc=correct / max(total, 1),
            val_loss=val_loss,
            val_acc=val_acc,
            lr=current_lr,
            seconds=time.perf_counter() - started,
        )
        result.history.append(stats)
        if max_batches is None and val_acc > result.best_val_acc:
            result.best_val_acc = val_acc
            result.best_epoch = epoch
            result.best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

        print(
            f"{log_prefix}эпоха {epoch:02d}/{epochs}  "
            f"loss {stats.train_loss:.4f}  acc {stats.train_acc:.4f}  "
            f"val_loss {stats.val_loss:.4f}  val_acc {stats.val_acc:.4f}  "
            f"lr {current_lr:.6f}  {stats.seconds:.1f} с",
            flush=True,
        )
    return result

"""CIFAR-10: загрузка, нормировка в [0, 1], one-hot и разбиение train/val."""

from __future__ import annotations

from dataclasses import dataclass

import torch
from torch.utils.data import DataLoader, TensorDataset
from torchvision.datasets import CIFAR10

from lab.loss import to_one_hot

CLASS_NAMES_EN = [
    "airplane",
    "automobile",
    "bird",
    "cat",
    "deer",
    "dog",
    "frog",
    "horse",
    "ship",
    "truck",
]

CLASS_NAMES_RU = [
    "самолёт",
    "автомобиль",
    "птица",
    "кошка",
    "олень",
    "собака",
    "лягушка",
    "лошадь",
    "корабль",
    "грузовик",
]


@dataclass
class CifarSplit:
    train_x: torch.Tensor
    train_y: torch.Tensor
    val_x: torch.Tensor
    val_y: torch.Tensor
    test_x: torch.Tensor
    test_y: torch.Tensor

    def assert_normalized(self) -> None:
        for name, tensor in (
            ("train", self.train_x),
            ("val", self.val_x),
            ("test", self.test_x),
        ):
            lo = float(tensor.min())
            hi = float(tensor.max())
            if lo < 0.0 or hi > 1.0:
                raise RuntimeError(f"{name} вне диапазона [0, 1]: min={lo}, max={hi}")


def _as_float_images(dataset: CIFAR10) -> tuple[torch.Tensor, torch.Tensor]:
    # dataset.data: uint8, NHWC. Делим на 255 → значения пикселей в [0, 1].
    images = torch.from_numpy(dataset.data.copy()).permute(0, 3, 1, 2).contiguous()
    images = images.float().div_(255.0)
    labels = torch.tensor(dataset.targets, dtype=torch.long)
    return images, labels


def load_cifar10(root: str = "data", val_size: int = 5000, seed: int = 42) -> CifarSplit:
    train_ds = CIFAR10(root=root, train=True, download=True)
    test_ds = CIFAR10(root=root, train=False, download=True)
    train_x, train_y = _as_float_images(train_ds)
    test_x, test_y = _as_float_images(test_ds)

    generator = torch.Generator().manual_seed(seed)
    perm = torch.randperm(train_x.shape[0], generator=generator)
    val_idx = perm[:val_size]
    train_idx = perm[val_size:]

    split = CifarSplit(
        train_x=train_x[train_idx],
        train_y=train_y[train_idx],
        val_x=train_x[val_idx],
        val_y=train_y[val_idx],
        test_x=test_x,
        test_y=test_y,
    )
    split.assert_normalized()
    return split


def one_hot_labels(labels: torch.Tensor, num_classes: int = 10) -> torch.Tensor:
    return to_one_hot(labels, num_classes)


def make_loader(
    images: torch.Tensor,
    labels: torch.Tensor,
    batch_size: int,
    shuffle: bool,
    seed: int = 42,
) -> DataLoader:
    dataset = TensorDataset(images, labels)
    generator = torch.Generator().manual_seed(seed)
    return DataLoader(
        dataset,
        batch_size=batch_size,
        shuffle=shuffle,
        generator=generator if shuffle else None,
        num_workers=0,
        drop_last=False,
    )


def augment_batch(images: torch.Tensor) -> torch.Tensor:
    """Горизонтальное отражение и случайной кроп 32×32 из кадра с полями в 4 пикселя."""
    images = images.clone()
    flip = torch.rand(images.shape[0]) < 0.5
    images[flip] = images[flip].flip(-1)

    pad = 4
    padded = torch.nn.functional.pad(images, (pad, pad, pad, pad))
    _, _, height, width = padded.shape
    crop = 32
    tops = torch.randint(0, height - crop + 1, (images.shape[0],))
    lefts = torch.randint(0, width - crop + 1, (images.shape[0],))
    out = torch.empty_like(images)
    for i in range(images.shape[0]):
        out[i] = padded[i, :, tops[i] : tops[i] + crop, lefts[i] : lefts[i] + crop]
    return out

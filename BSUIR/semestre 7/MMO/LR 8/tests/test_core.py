"""Проверки, которые не требуют полного обучения."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import torch
import torch.nn.functional as F

from lab.loss import categorical_crossentropy, to_one_hot
from lab.models import BaselineCNN, ImprovedCNN
from lab.optimizers import ManualAMSGrad, ManualAdam, ManualAdamW, NumpyAMSGrad, NumpyAdam, NumpyAdamW


def test_one_hot_and_loss_match_cross_entropy():
    labels = torch.tensor([0, 3, 9, 1])
    one_hot = to_one_hot(labels)
    assert one_hot.shape == (4, 10)
    assert torch.allclose(one_hot.sum(dim=1), torch.ones(4))
    logits = torch.randn(4, 10)
    ours = categorical_crossentropy(logits, one_hot)
    ref = F.cross_entropy(logits, labels)
    assert torch.allclose(ours, ref)


def test_model_output_shape():
    x = torch.rand(5, 3, 32, 32)
    for model in (BaselineCNN(), ImprovedCNN()):
        y = model(x)
        assert y.shape == (5, 10)


def _match_torch(manual_cls, torch_cls, **kwargs):
    torch.manual_seed(0)
    p_ref = torch.randn(6, requires_grad=True)
    p_ours = p_ref.detach().clone().requires_grad_(True)
    manual_kwargs = {k: v for k, v in kwargs.items() if k != "amsgrad"}
    ref = torch_cls([p_ref], foreach=False, **kwargs)
    ours = manual_cls([p_ours], **manual_kwargs)
    for _ in range(5):
        g = torch.randn(6)
        p_ref.grad = g.clone()
        p_ours.grad = g.clone()
        ref.step()
        ours.step()
    assert torch.allclose(p_ref, p_ours, atol=1e-6, rtol=1e-5)


def test_manual_optimizers_match_pytorch():
    _match_torch(ManualAdam, torch.optim.Adam, lr=1e-2, weight_decay=0.1)
    _match_torch(ManualAdamW, torch.optim.AdamW, lr=1e-2, weight_decay=0.1)
    _match_torch(ManualAMSGrad, torch.optim.Adam, lr=1e-2, weight_decay=0.0, amsgrad=True)


def _match_numpy(numpy_cls, torch_cls, **kwargs):
    rng = np.random.default_rng(1)
    init = rng.normal(size=(5,)).astype(np.float64)
    p_ref = torch.tensor(init, dtype=torch.float64, requires_grad=True)
    p_np = init.copy()
    manual_kwargs = {k: v for k, v in kwargs.items() if k != "amsgrad"}
    ref = torch_cls([p_ref], foreach=False, **kwargs)
    ours = numpy_cls([p_np], **manual_kwargs)
    for _ in range(6):
        g = rng.normal(size=(5,)).astype(np.float64)
        p_ref.grad = torch.tensor(g)
        ref.step()
        ours.step([g])
    assert np.allclose(p_np, p_ref.detach().numpy(), atol=1e-6, rtol=1e-5)


def test_numpy_optimizers_match_pytorch():
    _match_numpy(NumpyAdam, torch.optim.Adam, lr=0.02, betas=(0.9, 0.95), weight_decay=0.05)
    _match_numpy(NumpyAdamW, torch.optim.AdamW, lr=0.02, betas=(0.9, 0.95), weight_decay=0.05)
    _match_numpy(NumpyAMSGrad, torch.optim.Adam, lr=0.02, betas=(0.9, 0.95), amsgrad=True)


if __name__ == "__main__":
    import traceback

    failed = 0
    tests = [value for name, value in globals().items() if name.startswith("test_") and callable(value)]
    for test in tests:
        try:
            test()
            print("OK", test.__name__)
        except Exception:
            failed += 1
            print("FAIL", test.__name__)
            traceback.print_exc()
    if failed:
        raise SystemExit(f"{failed} тестов не прошли")

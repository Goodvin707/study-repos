"""Свои реализации Adam, AdamW и AMSGrad.

Формулы совпадают с torch.optim (PyTorch 2.15):

Adam (L2-регуляризация вшита в градиент, coupled weight decay):
    g ← g + λθ
    m ← β1 m + (1-β1) g
    v ← β2 v + (1-β2) g²
    θ ← θ - lr * m̂ / (√v̂ + ε)

AdamW (decoupled weight decay, Loshchilov & Hutter):
    θ ← θ - lr * λ * θ
    дальше обычный Adam без добавления λθ в градиент

AMSGrad (Reddi et al.; вариант PyTorch):
    v_max ← max(v_max, v)
    v̂ ← v_max / (1-β2^t)
    шаг считается по v_max, а не по текущему v
"""

from __future__ import annotations

import numpy as np
import torch
from torch.optim.optimizer import Optimizer


def _adam_numpy_step(
    params: list[np.ndarray],
    grads: list[np.ndarray],
    m: list[np.ndarray],
    v: list[np.ndarray],
    v_max: list[np.ndarray] | None,
    t: int,
    lr: float,
    beta1: float,
    beta2: float,
    eps: float,
    weight_decay: float,
    decoupled: bool,
) -> None:
    bc1 = 1.0 - beta1**t
    bc2 = 1.0 - beta2**t
    for i, (p, g) in enumerate(zip(params, grads)):
        grad = np.array(g, dtype=p.dtype, copy=True)
        if weight_decay != 0.0:
            if decoupled:
                p *= 1.0 - lr * weight_decay
            else:
                grad += weight_decay * p
        m[i] = beta1 * m[i] + (1.0 - beta1) * grad
        v[i] = beta2 * v[i] + (1.0 - beta2) * (grad * grad)
        mhat = m[i] / bc1
        if v_max is None:
            vhat = v[i] / bc2
        else:
            np.maximum(v_max[i], v[i], out=v_max[i])
            vhat = v_max[i] / bc2
        p -= lr * mhat / (np.sqrt(vhat) + eps)


class NumpyAdam:
    def __init__(
        self,
        params: list[np.ndarray],
        lr: float = 1e-3,
        betas: tuple[float, float] = (0.9, 0.999),
        eps: float = 1e-8,
        weight_decay: float = 0.0,
    ) -> None:
        self.params = params
        self.lr = lr
        self.beta1, self.beta2 = betas
        self.eps = eps
        self.weight_decay = weight_decay
        self.t = 0
        self.m = [np.zeros_like(p) for p in params]
        self.v = [np.zeros_like(p) for p in params]

    def step(self, grads: list[np.ndarray]) -> None:
        self.t += 1
        _adam_numpy_step(
            self.params,
            grads,
            self.m,
            self.v,
            None,
            self.t,
            self.lr,
            self.beta1,
            self.beta2,
            self.eps,
            self.weight_decay,
            decoupled=False,
        )


class NumpyAdamW(NumpyAdam):
    """AdamW: затухание весов не попадает в моменты m и v."""

    def step(self, grads: list[np.ndarray]) -> None:
        self.t += 1
        _adam_numpy_step(
            self.params,
            grads,
            self.m,
            self.v,
            None,
            self.t,
            self.lr,
            self.beta1,
            self.beta2,
            self.eps,
            self.weight_decay,
            decoupled=True,
        )


class NumpyAMSGrad(NumpyAdam):
    """AMSGrad: в знаменателе максимум второго момента за всю историю."""

    def __init__(self, params: list[np.ndarray], **kwargs) -> None:
        super().__init__(params, **kwargs)
        self.v_max = [np.zeros_like(p) for p in params]

    def step(self, grads: list[np.ndarray]) -> None:
        self.t += 1
        _adam_numpy_step(
            self.params,
            grads,
            self.m,
            self.v,
            self.v_max,
            self.t,
            self.lr,
            self.beta1,
            self.beta2,
            self.eps,
            self.weight_decay,
            decoupled=False,
        )


class _ManualAdamBase(Optimizer):
    decoupled = False
    amsgrad = False

    def __init__(
        self,
        params,
        lr: float = 1e-3,
        betas: tuple[float, float] = (0.9, 0.999),
        eps: float = 1e-8,
        weight_decay: float = 0.0,
    ) -> None:
        if lr < 0.0:
            raise ValueError(f"lr должен быть неотрицательным, получено {lr}")
        super().__init__(
            params,
            {
                "lr": lr,
                "betas": betas,
                "eps": eps,
                "weight_decay": weight_decay,
            },
        )

    @torch.no_grad()
    def step(self, closure=None):
        loss = None
        if closure is not None:
            with torch.enable_grad():
                loss = closure()
        for group in self.param_groups:
            lr = group["lr"]
            beta1, beta2 = group["betas"]
            eps = group["eps"]
            weight_decay = group["weight_decay"]
            for p in group["params"]:
                if p.grad is None:
                    continue
                grad = p.grad
                state = self.state[p]
                if len(state) == 0:
                    state["step"] = 0
                    state["exp_avg"] = torch.zeros_like(p)
                    state["exp_avg_sq"] = torch.zeros_like(p)
                    if self.amsgrad:
                        state["max_exp_avg_sq"] = torch.zeros_like(p)
                state["step"] += 1
                step = state["step"]
                if weight_decay != 0.0:
                    if self.decoupled:
                        p.mul_(1.0 - lr * weight_decay)
                    else:
                        grad = grad.add(p, alpha=weight_decay)
                exp_avg = state["exp_avg"]
                exp_avg_sq = state["exp_avg_sq"]
                exp_avg.mul_(beta1).add_(grad, alpha=1.0 - beta1)
                exp_avg_sq.mul_(beta2).addcmul_(grad, grad, value=1.0 - beta2)
                bc1 = 1.0 - beta1**step
                bc2 = 1.0 - beta2**step
                if self.amsgrad:
                    max_sq = state["max_exp_avg_sq"]
                    torch.maximum(max_sq, exp_avg_sq, out=max_sq)
                    denom = (max_sq.sqrt() / bc2**0.5).add_(eps)
                else:
                    denom = (exp_avg_sq.sqrt() / bc2**0.5).add_(eps)
                p.addcdiv_(exp_avg, denom, value=-(lr / bc1))
        return loss


class ManualAdam(_ManualAdamBase):
    decoupled = False
    amsgrad = False


class ManualAdamW(_ManualAdamBase):
    decoupled = True
    amsgrad = False


class ManualAMSGrad(_ManualAdamBase):
    decoupled = False
    amsgrad = True

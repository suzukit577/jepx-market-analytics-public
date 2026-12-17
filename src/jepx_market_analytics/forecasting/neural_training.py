"""分位点ニューラルモデルで共有する標準化と学習手順を実装する"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass

import numpy as np
import torch
from numpy.typing import NDArray
from torch import Tensor, nn
from torch.utils.data import DataLoader, TensorDataset


@dataclass(frozen=True)
class NeuralSettings:
    """MLPの学習と再現性の条件を保持する"""

    epochs: int
    patience: int
    batch_size: int
    learning_rate: float
    hidden_size: int
    random_seed: int
    weight_decay: float = 1e-4


def _pinball_loss(prediction: Tensor, target: Tensor, quantiles: Tensor) -> Tensor:
    """各分位点の過大・過小予測を非対称に罰するpinball lossを返す"""
    error = target.unsqueeze(-1) - prediction
    return torch.maximum(quantiles * error, (quantiles - 1.0) * error).mean()


def standardize_features(
    training: NDArray[np.float64],
    validation: NDArray[np.float64],
    evaluation: NDArray[np.float64],
) -> tuple[NDArray[np.float32], NDArray[np.float32], NDArray[np.float32]]:
    """学習期間だけの平均と標準偏差を3期間へ適用する"""
    axes = tuple(range(training.ndim - 1))
    mean = np.mean(training, axis=axes, keepdims=True)
    scale = np.std(training, axis=axes, keepdims=True)
    if np.any(scale <= 1e-8):
        raise ValueError("Neural input contains a training-constant feature.")
    return tuple(
        np.asarray((values - mean) / scale, dtype=np.float32)
        for values in (training, validation, evaluation)
    )  # type: ignore[return-value]


def standardize_targets(
    training: NDArray[np.float64],
    validation: NDArray[np.float64],
) -> tuple[NDArray[np.float32], NDArray[np.float32], float, float]:
    """学習期間の価格水準で目的変数を標準化し、逆変換の係数も返す"""
    mean = float(np.mean(training))
    scale = float(np.std(training))
    stable_scale = scale if scale > 1e-8 else 1.0
    return (
        np.asarray((training - mean) / stable_scale, dtype=np.float32),
        np.asarray((validation - mean) / stable_scale, dtype=np.float32),
        mean,
        stable_scale,
    )


def train_quantile_network(
    model: nn.Module,
    training_features: NDArray[np.float32],
    training_targets: NDArray[np.float32],
    validation_features: NDArray[np.float32],
    validation_targets: NDArray[np.float32],
    quantile_levels: tuple[float, ...],
    settings: NeuralSettings,
) -> tuple[nn.Module, int]:
    """検証損失が改善した重みだけを残し、評価期間を選択に使わず学習する"""
    torch.manual_seed(settings.random_seed)
    # LightGBM実行後にOpenMPのスレッドプールを共有するとmacOSで待機する場合がある
    # CPUを1スレッドに固定し、同じseedと標本順から再現可能な学習結果を得る
    torch.set_num_threads(1)
    quantiles = torch.tensor(quantile_levels, dtype=torch.float32)
    dataset = TensorDataset(
        torch.from_numpy(training_features),
        torch.from_numpy(training_targets),
    )
    generator = torch.Generator().manual_seed(settings.random_seed)
    loader = DataLoader(
        dataset,
        batch_size=settings.batch_size,
        shuffle=True,
        generator=generator,
    )
    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=settings.learning_rate,
        weight_decay=settings.weight_decay,
    )
    validation_x = torch.from_numpy(validation_features)
    validation_y = torch.from_numpy(validation_targets)
    best_state = deepcopy(model.state_dict())
    best_loss = float("inf")
    stale_epochs = 0
    best_epoch = 1
    for epoch in range(1, settings.epochs + 1):
        model.train()
        for batch_x, batch_y in loader:
            optimizer.zero_grad(set_to_none=True)
            loss = _pinball_loss(model(batch_x), batch_y, quantiles)
            loss.backward()  # type: ignore[no-untyped-call]
            optimizer.step()
        model.eval()
        with torch.no_grad():
            validation_loss = float(
                _pinball_loss(model(validation_x), validation_y, quantiles).item()
            )
        if validation_loss < best_loss - 1e-6:
            best_loss = validation_loss
            best_state = deepcopy(model.state_dict())
            best_epoch = epoch
            stale_epochs = 0
        else:
            stale_epochs += 1
            if stale_epochs >= settings.patience:
                break
    model.load_state_dict(best_state)
    model.eval()
    return model, best_epoch


def train_quantile_network_for_epochs(
    model: nn.Module,
    training_features: NDArray[np.float32],
    training_targets: NDArray[np.float32],
    quantile_levels: tuple[float, ...],
    settings: NeuralSettings,
    epochs: int,
) -> nn.Module:
    """検証期間で選んだ回数だけ、全開発期間を使って最終モデルを学習する"""
    if epochs <= 0:
        raise ValueError("Neural refit epochs must be positive.")
    torch.manual_seed(settings.random_seed)
    torch.set_num_threads(1)
    quantiles = torch.tensor(quantile_levels, dtype=torch.float32)
    dataset = TensorDataset(
        torch.from_numpy(training_features),
        torch.from_numpy(training_targets),
    )
    generator = torch.Generator().manual_seed(settings.random_seed)
    loader = DataLoader(
        dataset,
        batch_size=settings.batch_size,
        shuffle=True,
        generator=generator,
    )
    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=settings.learning_rate,
        weight_decay=settings.weight_decay,
    )
    for _ in range(epochs):
        model.train()
        for batch_x, batch_y in loader:
            optimizer.zero_grad(set_to_none=True)
            loss = _pinball_loss(model(batch_x), batch_y, quantiles)
            loss.backward()  # type: ignore[no-untyped-call]
            optimizer.step()
    model.eval()
    return model

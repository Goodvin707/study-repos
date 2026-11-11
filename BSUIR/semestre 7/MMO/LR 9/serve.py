"""Локальный классификатор на сохранённых весах лучшей модели."""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

os.environ.setdefault("KERAS_BACKEND", "tensorflow")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from lab.data import encode_text, load_saved_vocab, tokenize

ROOT = Path(__file__).resolve().parent
SUMMARY_PATH = ROOT / "outputs" / "summary.json"
VOCAB_PATH = ROOT / "models" / "vocab.json"
MODEL_PATH = ROOT / "models" / "best.keras"


class ReviewIn(BaseModel):
    text: str = Field(min_length=1, max_length=8000)


def create_app() -> FastAPI:
    app = FastAPI(title="IMDB RNN", version="1.0.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health")
    def health():
        ready = SUMMARY_PATH.exists() and VOCAB_PATH.exists() and MODEL_PATH.exists()
        return {"ok": ready}

    @app.get("/meta")
    def meta():
        summary = _summary()
        experiment = next(
            item for item in summary["experiments"] if item["name"] == summary["best_model"]
        )
        return {
            "model": summary["best_model"],
            "arch": experiment["arch"],
            "maxlen": experiment["params"]["maxlen"],
            "emb_dim": experiment["params"]["emb_dim"],
            "units": experiment["params"]["units"],
            "test": experiment["test"],
            "best_val_accuracy": experiment["best_val_accuracy"],
            "best_epoch": experiment["best_epoch"],
        }

    @app.post("/predict")
    def predict(body: ReviewIn):
        text = body.text.strip()
        if len(text) < 2:
            raise HTTPException(status_code=400, detail="Нужен текст отзыва.")
        summary = _summary()
        experiment = next(
            item for item in summary["experiments"] if item["name"] == summary["best_model"]
        )
        maxlen = int(experiment["params"]["maxlen"])
        vocab = _vocab()
        tokens = tokenize(text)
        sequence = encode_text(text, vocab, maxlen)[0]
        model = _model()
        probability = float(model.predict(sequence.reshape(1, -1), verbose=0).reshape(-1)[0])
        positive = probability >= 0.5
        known = sum(1 for token in tokens if token in vocab)
        return {
            "label": "positive" if positive else "negative",
            "label_ru": "положительный" if positive else "отрицательный",
            "probability_positive": probability,
            "threshold": 0.5,
            "tokens": len(tokens),
            "tokens_in_vocab": known,
            "tokens_oov": len(tokens) - known,
            "truncated": len(tokens) + 1 > maxlen,
            "model": summary["best_model"],
        }

    return app


@lru_cache(maxsize=1)
def _summary() -> dict:
    if not SUMMARY_PATH.exists():
        raise HTTPException(status_code=503, detail="Сначала запустите python train.py")
    return json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _vocab() -> dict[str, int]:
    if not VOCAB_PATH.exists():
        raise HTTPException(status_code=503, detail="Нет models/vocab.json")
    return load_saved_vocab(VOCAB_PATH)


@lru_cache(maxsize=1)
def _model():
    if not MODEL_PATH.exists():
        raise HTTPException(status_code=503, detail="Нет models/best.keras")
    import keras

    return keras.models.load_model(MODEL_PATH)


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=43124)

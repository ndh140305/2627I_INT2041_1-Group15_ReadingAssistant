from __future__ import annotations

import hashlib
import threading
from collections import OrderedDict
from pathlib import Path

from app.config import settings
from app.services import difficulty

_EMBED_CACHE_MAX = 50_000

_lock = threading.Lock()
_state: dict = {"backend": None, "encoder": None, "lr": None, "loaded": False}
_cache: OrderedDict[str, list[float]] = OrderedDict()


def _try_load_artifact():
    """Load a calibrated LinearRegression/LogisticRegression artifact if present."""
    from app.config import settings as s

    model_path = Path(s.difficulty_calibration_dir) / "model.joblib"
    if not model_path.exists():
        return None
    try:
        import joblib  # type: ignore

        return joblib.load(model_path)
    except Exception:  # noqa: BLE001 - any load failure falls back
        return None


def _try_load_encoder():
    try:
        import torch  # noqa: F401
        from transformers import AutoModel, AutoTokenizer
    except Exception:  # noqa: BLE001 - torch/transformers not installed
        return None
    try:
        tokenizer = AutoTokenizer.from_pretrained(settings.difficulty_encoder)
        model = AutoModel.from_pretrained(settings.difficulty_encoder)
        model.eval()
        return {"tokenizer": tokenizer, "model": model}
    except Exception:  # noqa: BLE001 - weights unavailable offline
        return None


def _artifact_features(artifact) -> int | None:
    """Number of input features the LR was trained on (None if unknown)."""
    n = getattr(artifact, "n_features_in_", None)
    return int(n) if n is not None else None


def _ensure_loaded() -> None:
    if _state["loaded"]:
        return
    with _lock:
        if _state["loaded"]:
            return
        artifact = _try_load_artifact()
        n_features = _artifact_features(artifact) if artifact is not None else None
        encoder = None
        if artifact is not None and n_features != 6:
            encoder = _try_load_encoder()
        if artifact is not None and n_features == 6:
            _state["backend"] = "surface+lr"
            _state["lr"] = artifact
        elif artifact is not None and encoder is not None:
            _state["backend"] = "deberta+lr"
            _state["lr"] = artifact
            _state["encoder"] = encoder
        else:
            # No usable trained artifact: Fog fallback (plan B6.11).
            _state["backend"] = "fog"
        _state["loaded"] = True


def active_backend() -> str:
    _ensure_loaded()
    return _state["backend"] or "fog"


def _embed(text: str) -> list[float] | None:
    encoder = _state["encoder"]
    if encoder is None:
        return None
    key = hashlib.sha256(text.encode("utf-8")).hexdigest()
    cached = _cache.get(key)
    if cached is not None:
        _cache.move_to_end(key)
        return cached
    try:
        import torch

        tok = encoder["tokenizer"]
        model = encoder["model"]
        inputs = tok(text, return_tensors="pt", truncation=True, max_length=512, padding=True)
        with torch.no_grad():
            output = model(**inputs)
        last = output.last_hidden_state
        mask = inputs["attention_mask"].unsqueeze(-1)
        summed = (last * mask).sum(dim=1)
        counts = mask.sum(dim=1).clamp(min=1)
        pooled = (summed / counts).squeeze(0).tolist()
        if len(pooled) > 4096:
            return None
        _cache[key] = pooled
        if len(_cache) > _EMBED_CACHE_MAX:
            _cache.popitem(last=False)
        return pooled
    except Exception:  # noqa: BLE001 - inference failure falls back
        return None


def _predict_with_lr(text: str) -> dict | None:
    lr = _state["lr"]
    if lr is None:
        return None
    features = difficulty.extract_features(text).as_vector()
    embedding = _embed(text) if _state["backend"] == "deberta+lr" else None
    vector = (embedding or []) + features
    try:
        import numpy as np

        x = np.asarray([vector], dtype=float)
        proba = lr.predict_proba(x)[0]
        classes = list(getattr(lr, "classes_", [0, 1, 2]))
        mapping = {int(c): float(p) for c, p in zip(classes, proba, strict=False)}
        p_e = mapping.get(0, 0.0)
        p_m = mapping.get(1, 0.0)
        p_h = mapping.get(2, 0.0)
        total = p_e + p_m + p_h
        if total <= 0:
            return None
        return difficulty.probabilities_to_output(
            p_e / total,
            p_m / total,
            p_h / total,
            difficulty.extract_features(text).n_words,
            _state["backend"],
        )
    except Exception:  # noqa: BLE001
        return None


def score_paragraph(text: str, document_fog: float | None = None) -> dict:
    """Score one paragraph; ``document_fog`` is only used by the Fog fallback."""
    _ensure_loaded()
    if not difficulty.is_prose(text):
        return {
            "is_prose": False,
            "intrinsic_score": None,
            "intrinsic_level": None,
            "intrinsic_confidence": "na",
            "model_used": _state["backend"] or "fog",
        }
    result = _predict_with_lr(text)
    if result is not None:
        result["is_prose"] = True
        return result
    # last tier: Fog (also when an LR prediction fails for this paragraph)
    return difficulty.score_paragraph(text, document_fog)


def score_paragraphs(texts: list[str]) -> list[dict]:
    _ensure_loaded()
    doc_fog = difficulty.document_fog(texts) if _state["lr"] is None else None
    return [score_paragraph(t, doc_fog) for t in texts]


def reset_for_tests() -> None:
    with _lock:
        _state.update({"backend": None, "encoder": None, "lr": None, "loaded": False})
        _cache.clear()

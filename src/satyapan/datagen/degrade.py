"""Scan/photo degradations applied after rendering. Deterministic given the RNG."""
from __future__ import annotations

import random

import cv2
import numpy as np

DEGRADATIONS = ["none", "gaussian_blur", "motion_blur", "skew", "photocopy", "low_res", "jpeg", "shadow"]


def apply(img: np.ndarray, kind: str, severity: float, rng: random.Random) -> np.ndarray:
    """img: BGR uint8. severity in [0,1]."""
    if kind == "none":
        return img
    if kind == "gaussian_blur":
        k = 2 * int(1 + severity * 3) + 1
        return cv2.GaussianBlur(img, (k, k), 0.6 + severity * 1.8)
    if kind == "motion_blur":
        k = int(5 + severity * 10)
        kern = np.zeros((k, k), np.float32)
        kern[k // 2, :] = 1.0 / k
        M = cv2.getRotationMatrix2D((k / 2, k / 2), rng.uniform(-30, 30), 1)
        kern = cv2.warpAffine(kern, M, (k, k))
        kern /= max(kern.sum(), 1e-6)
        return cv2.filter2D(img, -1, kern)
    if kind == "skew":
        ang = rng.choice([-1, 1]) * (3 + severity * 9)
        h, w = img.shape[:2]
        M = cv2.getRotationMatrix2D((w / 2, h / 2), ang, 1.0)
        return cv2.warpAffine(img, M, (w, h), borderValue=(255, 255, 255))
    if kind == "photocopy":
        g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        g = cv2.GaussianBlur(g, (3, 3), 0)
        thr = int(150 + severity * 50)
        _, b = cv2.threshold(g, thr, 255, cv2.THRESH_BINARY)
        nrng = np.random.default_rng(rng.randint(0, 2**31))
        speck = nrng.random(b.shape) < (0.002 + severity * 0.01)
        b[speck] = 0
        drop = nrng.random(b.shape) < severity * 0.04
        b[drop & (b == 0)] = 255
        return cv2.cvtColor(b, cv2.COLOR_GRAY2BGR)
    if kind == "low_res":
        h, w = img.shape[:2]
        f = 0.55 - severity * 0.3  # ~ 110 dpi down to ~ 50 dpi effective
        small = cv2.resize(img, (int(w * f), int(h * f)), interpolation=cv2.INTER_AREA)
        return cv2.resize(small, (w, h), interpolation=cv2.INTER_LINEAR)
    if kind == "jpeg":
        q = int(30 - severity * 22)
        ok, enc = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, q])
        return cv2.imdecode(enc, cv2.IMREAD_COLOR)
    if kind == "shadow":
        h, w = img.shape[:2]
        x = np.linspace(0, 1, w)[None, :]
        y = np.linspace(0, 1, h)[:, None]
        grad = 1 - (0.35 + 0.35 * severity) * np.clip((x * 0.7 + y * 0.6) - 0.3, 0, 1)
        out = img.astype(np.float32) * grad[..., None]
        return np.clip(out, 0, 255).astype(np.uint8)
    raise ValueError(kind)

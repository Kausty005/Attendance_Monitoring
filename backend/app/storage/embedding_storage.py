import numpy as np

from app.core.security import get_biometric_cipher


def encrypt_embedding(embedding: np.ndarray) -> bytes:
    """Encrypt a float32 L2-normalized embedding vector for database storage."""
    arr = np.asarray(embedding, dtype=np.float32).reshape(-1)
    cipher = get_biometric_cipher()
    return cipher.encrypt(arr.tobytes())


def decrypt_embedding(token: bytes) -> np.ndarray:
    """Decrypt a stored embedding vector strictly inside backend/worker memory."""
    cipher = get_biometric_cipher()
    raw = cipher.decrypt(token)
    arr = np.frombuffer(raw, dtype=np.float32).copy()
    norm = np.linalg.norm(arr)
    if norm > 0:
        arr /= norm
    return arr

"""Decoding of camera frames sent by the browser."""
import cv2
import numpy as np

from backend.errors import bad_request

MIN_SIDE = 120
MAX_SIDE = 2000


def decode_frame(data: bytes):
    """Decode a JPEG/PNG byte string into a BGR frame (the format OpenCV and the CRAT code expect)."""
    if not data:
        raise bad_request("Empty frame body. Send the JPEG bytes as the request body.", "empty_frame")
    buf = np.frombuffer(data, dtype=np.uint8)
    frame = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    if frame is None:
        raise bad_request("The frame could not be decoded as an image.", "invalid_frame")
    h, w = frame.shape[:2]
    if min(h, w) < MIN_SIDE or max(h, w) > MAX_SIDE:
        raise bad_request(
            f"Frame size {w}x{h} is outside the accepted range ({MIN_SIDE}-{MAX_SIDE} px).",
            "invalid_frame_size")
    return frame

import sys
from pathlib import Path

ROOT_DIR = (
    Path(__file__)
    .resolve()
    .parent
    .parent
)

sys.path.insert(
    0,
    str(ROOT_DIR)
)

from app.recognition.receipt_word_recognizer import (
    ReceiptWordRecognizer,
)


IMAGE_PATH = (
    ROOT_DIR
    / "dataset"
    / "test_receipt.jpg"
)


recognizer = ReceiptWordRecognizer(
    batch_size=16
)

words = recognizer.recognize(
    str(IMAGE_PATH)
)


print()
print(
    "=" * 80
)

print(
    "WORD OCR RESULTS"
)

print(
    "=" * 80
)

print(
    "Words:",
    len(words)
)

print()


for word in words:
    print(
        f'{word["text"]:30} '
        f'{word["bbox"]}'
    )
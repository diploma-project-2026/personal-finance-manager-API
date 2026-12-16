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

from app.recognition.receipt_text_recognizer import (
    ReceiptTextRecognizer
)


IMAGE_PATH = (
    ROOT_DIR
    / "dataset"
    / "processed"
    / "iki_receipt_004_processed.jpg"
)


def main():
    recognizer = (
        ReceiptTextRecognizer()
    )

    lines = recognizer.recognize(
        IMAGE_PATH
    )

    print()
    print(
        "Recognized lines:",
        len(lines)
    )

    print(
        "=" * 80
    )

    for line in lines:
        print(
            f"{line['index']:03d} | "
            f"{line['bbox']} | "
            f"{line['text']}"
        )


if __name__ == "__main__":
    main()
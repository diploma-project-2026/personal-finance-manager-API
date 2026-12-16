import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from app.preprocessing.receipt_preprocessor import ReceiptPreprocessor
from app.recognition.receipt_text_recognizer import ReceiptTextRecognizer

import cv2


IMAGE_PATH = (
    ROOT_DIR
    / "dataset"
    / "train"
    / "images"
    / "lidl_receipt_004.jpg"
)

TEMP_PATH = (
    ROOT_DIR
    / "dataset"
    / "layout"
    / "lidl_temp_processed.jpg"
)


def main():
    preprocessor = ReceiptPreprocessor()
    recognizer = ReceiptTextRecognizer()

    print("Trying processed Lidl...")

    processed = preprocessor.process(
        IMAGE_PATH
    )

    TEMP_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    cv2.imwrite(
        str(TEMP_PATH),
        processed
    )

    lines = recognizer.recognize(
        TEMP_PATH
    )

    print(
        "Processed lines:",
        len(lines)
    )

    if not lines:
        print()
        print(
            "Processed failed. "
            "Trying RAW image..."
        )

        lines = recognizer.recognize(
            IMAGE_PATH
        )

        print(
            "RAW lines:",
            len(lines)
        )

    print()
    print("=" * 80)

    for line in lines:
        print(
            f"{line['index']:03d} | "
            f"{line['bbox']} | "
            f"{line['text']}"
        )


if __name__ == "__main__":
    main()
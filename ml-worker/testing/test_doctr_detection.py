import sys
import shutil
from pathlib import Path

import cv2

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

from app.detection.doctr_text_detector import (
    DoctrTextDetector
)


IMAGE_PATH = (
    ROOT_DIR
    / "dataset"
    / "processed"
    / "iki_receipt_004_processed.jpg"
)

OUTPUT_DIR = (
    ROOT_DIR
    / "dataset"
    / "doctr_detected"
)


def main():

    if OUTPUT_DIR.exists():
        shutil.rmtree(
            OUTPUT_DIR
        )

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    detector = DoctrTextDetector()

    boxes = detector.detect(
        IMAGE_PATH
    )

    print()
    print(
        "Detected regions:",
        len(boxes)
    )

    for index, item in enumerate(
        boxes,
        start=1
    ):
        output_path = (
            OUTPUT_DIR
            / f"region_{index:03d}.jpg"
        )

        cv2.imwrite(
            str(output_path),
            item["image"]
        )

        print(
            f"{index:03d} | "
            f"{item['bbox']}"
        )

    print()
    print(
        "Saved to:",
        OUTPUT_DIR
    )


if __name__ == "__main__":
    main()
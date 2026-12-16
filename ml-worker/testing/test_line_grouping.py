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

from app.detection.text_line_grouper import (
    TextLineGrouper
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
    / "grouped_lines"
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

    image = cv2.imread(
        str(IMAGE_PATH)
    )

    detector = DoctrTextDetector()

    regions = detector.detect(
        IMAGE_PATH
    )

    print(
        "Detected regions:",
        len(regions)
    )

    grouper = TextLineGrouper(
        y_tolerance=12
    )

    lines = grouper.group(
        regions,
        image
    )

    print(
        "Grouped lines:",
        len(lines)
    )

    for index, line in enumerate(
        lines,
        start=1
    ):

        output_path = (
            OUTPUT_DIR
            / f"line_{index:03d}.jpg"
        )

        cv2.imwrite(
            str(output_path),
            line["image"]
        )

        print(
            f"{index:03d} | "
            f"{line['bbox']} | "
            f"regions="
            f"{len(line['regions'])}"
        )

    print()
    print(
        "Saved to:",
        OUTPUT_DIR
    )


if __name__ == "__main__":
    main()
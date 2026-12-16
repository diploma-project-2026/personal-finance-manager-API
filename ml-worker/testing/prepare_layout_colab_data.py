import sys
import json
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

from app.preprocessing.receipt_preprocessor import (
    ReceiptPreprocessor
)


SOURCE_IMAGES_DIR = (
    ROOT_DIR
    / "dataset"
    / "train"
    / "images"
)

LABELED_DIR = (
    ROOT_DIR
    / "dataset"
    / "layout"
    / "labeled"
)

OUTPUT_DIR = (
    ROOT_DIR
    / "dataset"
    / "layout"
    / "colab"
)

OUTPUT_IMAGES_DIR = (
    OUTPUT_DIR
    / "images"
)

OUTPUT_LABELS_DIR = (
    OUTPUT_DIR
    / "labels"
)


FILES = {
    "iki_receipt_004": "processed",
    "maxima_receipt_001": "processed",
    "lidl_receipt_004": "raw",
    "rimi_receipt_003": "processed",
}


def validate_json(json_path):
    with open(
        json_path,
        "r",
        encoding="utf-8"
    ) as file:
        data = json.load(file)

    allowed_labels = {
        "MERCHANT",
        "DATE",
        "ITEM",
        "TOTAL",
        "OTHER",
    }

    for line in data["lines"]:
        label = line.get("label")

        if label not in allowed_labels:
            raise ValueError(
                f"Invalid label in {json_path.name}: "
                f"{label}"
            )

        bbox = line["bbox"]

        if len(bbox) != 4:
            raise ValueError(
                f"Invalid bbox: {bbox}"
            )

        for value in bbox:
            if not 0 <= value <= 1000:
                raise ValueError(
                    f"BBox outside 0-1000: {bbox}"
                )

    return data


def main():
    OUTPUT_IMAGES_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    OUTPUT_LABELS_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    preprocessor = ReceiptPreprocessor()

    for stem, source_type in FILES.items():

        print()
        print("=" * 70)
        print(stem)
        print("=" * 70)

        source_image = (
            SOURCE_IMAGES_DIR
            / f"{stem}.jpg"
        )

        source_json = (
            LABELED_DIR
            / f"{stem}.json"
        )

        if not source_image.exists():
            raise FileNotFoundError(
                source_image
            )

        if not source_json.exists():
            raise FileNotFoundError(
                source_json
            )

        validate_json(
            source_json
        )

        output_image = (
            OUTPUT_IMAGES_DIR
            / f"{stem}.jpg"
        )

        output_json = (
            OUTPUT_LABELS_DIR
            / f"{stem}.json"
        )

        if source_type == "raw":

            shutil.copy2(
                source_image,
                output_image
            )

            print(
                "Image source: RAW"
            )

        else:

            processed = (
                preprocessor.process(
                    source_image
                )
            )

            cv2.imwrite(
                str(output_image),
                processed
            )

            print(
                "Image source: PROCESSED"
            )

        shutil.copy2(
            source_json,
            output_json
        )

        print(
            "Saved image:",
            output_image
        )

        print(
            "Saved JSON:",
            output_json
        )

    print()
    print("Dataset prepared successfully.")


if __name__ == "__main__":
    main()
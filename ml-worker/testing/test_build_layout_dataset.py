import sys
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
from app.recognition.receipt_text_recognizer import (
    ReceiptTextRecognizer
)
from app.training.layout_dataset_builder import (
    LayoutDatasetBuilder
)


INPUT_IMAGES = [
    ROOT_DIR
    / "dataset"
    / "train"
    / "images"
    / "lidl_receipt_004.jpg",

    ROOT_DIR
    / "dataset"
    / "train"
    / "images"
    / "rimi_receipt_003.jpg",
]


OUTPUT_DIR = (
    ROOT_DIR
    / "dataset"
    / "layout"
    / "unlabeled"
)

TEMP_DIR = (
    ROOT_DIR
    / "dataset"
    / "layout"
    / "temp"
)


def main():
    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    TEMP_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    preprocessor = ReceiptPreprocessor()
    recognizer = ReceiptTextRecognizer()
    builder = LayoutDatasetBuilder()

    for image_path in INPUT_IMAGES:

        print()
        print("=" * 80)
        print(
            "Processing:",
            image_path.name
        )
        print("=" * 80)

        if not image_path.exists():
            print(
                "File not found:",
                image_path
            )
            continue

        output_path = (
            OUTPUT_DIR
            / f"{image_path.stem}.json"
        )

        # Защита от случайного
        # перезаписывания JSON
        if output_path.exists():
            print(
                "JSON already exists, skipping:",
                output_path
            )
            continue

        # --------------------------------
        # TRY PROCESSED IMAGE
        # --------------------------------

        print()
        print(
            "Trying processed image..."
        )

        processed_image = (
            preprocessor.process(
                image_path
            )
        )

        processed_height, processed_width = (
            processed_image.shape[:2]
        )

        temp_path = (
            TEMP_DIR
            / f"{image_path.stem}_processed.jpg"
        )

        cv2.imwrite(
            str(temp_path),
            processed_image
        )

        lines = recognizer.recognize(
            temp_path
        )

        print(
            "Processed lines:",
            len(lines)
        )

        used_image = "processed"

        width = processed_width
        height = processed_height

        # --------------------------------
        # FALLBACK TO RAW
        # --------------------------------

        if not lines:

            print()
            print(
                "No text found after preprocessing."
            )

            print(
                "Falling back to RAW image..."
            )

            raw_image = cv2.imread(
                str(image_path)
            )

            if raw_image is None:
                print(
                    "Cannot read RAW image:",
                    image_path
                )
                continue

            height, width = (
                raw_image.shape[:2]
            )

            lines = recognizer.recognize(
                image_path
            )

            used_image = "raw"

            print(
                "RAW lines:",
                len(lines)
            )

        # --------------------------------
        # NOTHING FOUND
        # --------------------------------

        if not lines:
            print()
            print(
                "No lines detected in either "
                "processed or RAW image."
            )
            continue

        # --------------------------------
        # BUILD DATASET SAMPLE
        # --------------------------------

        sample = builder.build_sample(
            file_name=image_path.name,
            lines=lines,
            image_width=width,
            image_height=height
        )

        # Дополнительно сохраняем,
        # какой вариант использовали
        sample["source_image"] = (
            used_image
        )

        builder.save(
            sample,
            output_path
        )

        print()
        print(
            "Saved:",
            output_path
        )

        print(
            "Lines:",
            len(lines)
        )

        print(
            "Source:",
            used_image
        )

    print()
    print("=" * 80)
    print("Finished.")
    print("=" * 80)


if __name__ == "__main__":
    main()
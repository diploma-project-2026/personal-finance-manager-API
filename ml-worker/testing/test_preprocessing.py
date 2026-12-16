import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT_DIR))

from app.preprocessing.receipt_preprocessor import ReceiptPreprocessor


BASE_DIR = (
    Path(__file__)
    .resolve()
    .parent
    .parent
)

INPUT_PATH = (
    BASE_DIR
    / "dataset"
    / "train"
    / "images"
    / "iki_receipt_004.jpg"
)

OUTPUT_PATH = (
    BASE_DIR
    / "dataset"
    / "processed"
    / "iki_receipt_004_processed.jpg"
)


def main():
    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    preprocessor = ReceiptPreprocessor()

    result = preprocessor.process(
        INPUT_PATH,
        OUTPUT_PATH
    )

    print(
        "Processed image saved to:",
        OUTPUT_PATH
    )

    print(
        "Image shape:",
        result.shape
    )


if __name__ == "__main__":
    main()
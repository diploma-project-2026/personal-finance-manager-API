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

from app.recognition.trocr_recognizer import (
    TrOCRRecognizer
)


LINES_DIR = (
    ROOT_DIR
    / "dataset"
    / "grouped_lines"
)


def main():
    recognizer = (
        TrOCRRecognizer()
    )

    image_paths = sorted(
        LINES_DIR.glob(
            "line_*.jpg"
        )
    )

    print()
    print(
        "Lines found:",
        len(image_paths)
    )

    print(
        "=" * 70
    )

    for image_path in image_paths:

        try:
            text = (
                recognizer.recognize(
                    image_path
                )
            )

            print(
                f"{image_path.name}"
                f" -> {text}"
            )

        except Exception as error:

            print(
                f"{image_path.name}"
                f" -> ERROR: {error}"
            )


if __name__ == "__main__":
    main()
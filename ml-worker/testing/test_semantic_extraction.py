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

from app.semantic.receipt_semantic_extractor import (
    ReceiptSemanticExtractor
)

from app.assembly.receipt_assembler import (
    ReceiptAssembler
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

    semantic = (
        ReceiptSemanticExtractor()
    )

    assembler = (
        ReceiptAssembler()
    )

    lines = recognizer.recognize(
        IMAGE_PATH
    )

    labeled_lines = semantic.extract(
        lines
    )

    print()
    print("=" * 80)
    print("SEMANTIC RESULT")
    print("=" * 80)

    for line in labeled_lines:
        print(
            f"{line['label']:12} | "
            f"{line['text']}"
        )

    result = assembler.assemble(
        labeled_lines
    )

    print()
    print("=" * 80)
    print("FINAL RESULT")
    print("=" * 80)

    print(result)


if __name__ == "__main__":
    main()
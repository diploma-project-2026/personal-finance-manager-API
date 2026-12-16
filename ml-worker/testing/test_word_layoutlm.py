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

from app.semantic.layoutlm_semantic_extractor import (
    LayoutLMv3SemanticExtractor,
)


# =========================================================
# PATHS
# =========================================================

IMAGE_PATH = (
    ROOT_DIR
    / "dataset"
    / "test_receipt.jpg"
)

MODEL_PATH = (
    ROOT_DIR
    / "models"
    / "layoutlmv3_receipts_final"
)


# =========================================================
# LOAD MODELS
# =========================================================

print(
    "Loading word OCR..."
)

ocr = ReceiptWordRecognizer(
    batch_size=16
)


print(
    "Loading LayoutLMv3..."
)

semantic = (
    LayoutLMv3SemanticExtractor(
        model_path=str(
            MODEL_PATH
        )
    )
)


# =========================================================
# WORD OCR
# =========================================================

print()

print(
    "Running word OCR..."
)

words = ocr.recognize(
    str(
        IMAGE_PATH
    )
)

print(
    "Detected words:",
    len(words)
)


# =========================================================
# SEMANTIC INFERENCE
# =========================================================

print()

print(
    "Running semantic model..."
)

predictions = (
    semantic.predict_words(
        image_path=str(
            IMAGE_PATH
        ),
        words=words,
    )
)


# =========================================================
# RESULTS
# =========================================================

print()

print(
    "=" * 90
)

print(
    "SEMANTIC RESULTS"
)

print(
    "=" * 90
)


for item in predictions:
    if (
        item["label"]
        == "OTHER"
    ):
        continue

    print(
        f'{item["label"]:12} '
        f'{item["confidence"]:.4f} '
        f'-> '
        f'{item["text"]:25} '
        f'{item["bbox"]}'
    )


# =========================================================
# GROUPED DEBUG OUTPUT
# =========================================================

print()

print(
    "=" * 90
)

print(
    "GROUPED BY LABEL"
)

print(
    "=" * 90
)


interesting_labels = [
    "MERCHANT",
    "DATE",
    "TOTAL",
    "ITEM_NAME",
    "ITEM_PRICE",
]


for label in interesting_labels:

    print()

    print(
        f"[{label}]"
    )

    label_items = [
        item
        for item in predictions
        if item["label"]
        == label
    ]

    if not label_items:
        print(
            "  NONE"
        )

        continue

    for item in label_items:
        print(
            f'  '
            f'{item["confidence"]:.4f} '
            f'{item["text"]} '
            f'{item["bbox"]}'
        )
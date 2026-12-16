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

from app.postprocessing.item_row_recovery import (
    ItemRowRecovery,
)

from app.postprocessing.item_price_fallback import (
    ItemPriceFallback,
)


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


print(
    "Loading OCR..."
)

ocr = ReceiptWordRecognizer(
    batch_size=16
)


print(
    "Loading LayoutLMv3..."
)

semantic = LayoutLMv3SemanticExtractor(
    model_path=str(
        MODEL_PATH
    )
)


recovery = ItemRowRecovery()

price_fallback = (
    ItemPriceFallback()
)


# =========================================================
# OCR
# =========================================================

print()

print(
    "Running OCR..."
)

words = ocr.recognize(
    str(
        IMAGE_PATH
    )
)


# =========================================================
# SEMANTIC
# =========================================================

print()

print(
    "Running LayoutLMv3..."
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
# ITEM RECOVERY
# =========================================================

print()

print(
    "Running item row recovery..."
)

recovered = recovery.apply(
    predictions=predictions,
    ocr_words=words,
)


# =========================================================
# PRICE FALLBACK
# =========================================================

print(
    "Running item price fallback..."
)

final_predictions = (
    price_fallback.apply(
        predictions=recovered,
        ocr_words=words,
    )
)


# =========================================================
# RECOVERED ITEM NAMES
# =========================================================

print()

print(
    "=" * 90
)

print(
    "RECOVERED ITEM NAMES"
)

print(
    "=" * 90
)


recovered_items = [
    item
    for item in final_predictions
    if (
        item.get("label")
        == "ITEM_NAME"
        and item.get("source")
        == "item_row_recovery"
    )
]


if not recovered_items:
    print(
        "NONE"
    )

else:
    for item in recovered_items:
        print(
            f'{item["confidence"]:.4f} '
            f'-> {item["text"]:25} '
            f'{item["bbox"]} '
            f'price_hint='
            f'{item.get("recovery_price_hint")}'
        )


# =========================================================
# ALL ITEM PRICES
# =========================================================

print()

print(
    "=" * 90
)

print(
    "ALL ITEM PRICES"
)

print(
    "=" * 90
)


prices = [
    item
    for item in final_predictions
    if item.get(
        "label"
    ) == "ITEM_PRICE"
]


if not prices:
    print(
        "NONE"
    )

else:
    for item in prices:

        print(
            f'{item["confidence"]:.4f} '
            f'[{item.get("source", "layoutlmv3"):20}] '
            f'-> {item["text"]:12} '
            f'{item["bbox"]}'
        )
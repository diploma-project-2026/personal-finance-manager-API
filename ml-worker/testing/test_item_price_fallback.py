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
# LOAD
# =========================================================

print("Loading OCR...")

ocr = ReceiptWordRecognizer(
    batch_size=16
)


print("Loading LayoutLMv3...")

semantic = LayoutLMv3SemanticExtractor(
    model_path=str(
        MODEL_PATH
    )
)


row_recovery = ItemRowRecovery()

price_fallback = ItemPriceFallback()


# =========================================================
# OCR
# =========================================================

print()
print("Running OCR...")

words = ocr.recognize(
    str(
        IMAGE_PATH
    )
)

print(
    "OCR words:",
    len(words)
)


# =========================================================
# SEMANTIC
# =========================================================

print()
print("Running LayoutLMv3...")

predictions = semantic.predict_words(
    image_path=str(
        IMAGE_PATH
    ),
    words=words,
)


# =========================================================
# BEFORE POSTPROCESSING
# =========================================================

print()
print("=" * 90)
print("ITEM PRICE BEFORE POSTPROCESSING")
print("=" * 90)


before_prices = [
    item
    for item in predictions
    if item.get("label")
    == "ITEM_PRICE"
]


if not before_prices:
    print("NONE")

else:
    for item in before_prices:
        print(
            f'{item["confidence"]:.4f} '
            f'-> {item["text"]} '
            f'{item["bbox"]}'
        )


# =========================================================
# ITEM ROW RECOVERY
# =========================================================

print()
print("Running ITEM ROW recovery...")

recovered_predictions = (
    row_recovery.apply(
        predictions=predictions,
        ocr_words=words,
    )
)


# =========================================================
# ITEM PRICE FALLBACK
# =========================================================

print("Running ITEM PRICE fallback...")

fixed_predictions = (
    price_fallback.apply(
        predictions=recovered_predictions,
        ocr_words=words,
    )
)


# =========================================================
# RECOVERED ITEM NAMES
# =========================================================

print()
print("=" * 90)
print("RECOVERED ITEM NAMES")
print("=" * 90)


recovered_items = [
    item
    for item in fixed_predictions
    if (
        item.get("label")
        == "ITEM_NAME"
        and item.get("source")
        == "item_row_recovery"
    )
]


if not recovered_items:
    print("NONE")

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
# ITEM PRICES AFTER POSTPROCESSING
# =========================================================

print()
print("=" * 90)
print("ITEM PRICE AFTER POSTPROCESSING")
print("=" * 90)


after_prices = [
    item
    for item in fixed_predictions
    if item.get("label")
    == "ITEM_PRICE"
]


if not after_prices:
    print("NONE")

else:
    for item in after_prices:

        source = item.get(
            "source",
            "layoutlmv3",
        )

        print(
            f'{item["confidence"]:.4f} '
            f'[{source:20}] '
            f'-> {item["text"]:15} '
            f'{item["bbox"]}'
        )


# =========================================================
# ALL ITEM NAMES
# =========================================================

print()
print("=" * 90)
print("ALL ITEM NAMES")
print("=" * 90)


for item in fixed_predictions:

    if item.get("label") != "ITEM_NAME":
        continue

    source = item.get(
        "source",
        "layoutlmv3",
    )

    print(
        f'{item["confidence"]:.4f} '
        f'[{source:20}] '
        f'-> {item["text"]:25} '
        f'{item["bbox"]}'
    )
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

from app.postprocessing.date_fallback import (
    DateFallback,
)


IMAGE_PATH = (
    ROOT_DIR
    / "dataset"
    / "img1.png"
)

MODEL_PATH = (
    ROOT_DIR
    / "models"
    / "layoutlmv3_receipts_final"
)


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


date_fallback = DateFallback()


print()
print("Running OCR...")

words = ocr.recognize(
    str(
        IMAGE_PATH
    )
)


print()
print("Running LayoutLMv3...")

predictions = semantic.predict_words(
    image_path=str(
        IMAGE_PATH
    ),
    words=words,
)


print()
print("=" * 90)
print("DATE BEFORE FALLBACK")
print("=" * 90)


before_dates = [
    item
    for item in predictions
    if item.get(
        "label"
    ) == "DATE"
]


if not before_dates:
    print("NONE")

else:
    for item in before_dates:
        print(
            f'{item["confidence"]:.4f} '
            f'-> {item["text"]} '
            f'{item["bbox"]}'
        )


print()
print("Running DATE fallback...")


fixed_predictions = (
    date_fallback.apply(
        predictions=predictions,
        ocr_words=words,
    )
)


print()
print("=" * 90)
print("DATE AFTER FALLBACK")
print("=" * 90)


after_dates = [
    item
    for item in fixed_predictions
    if item.get(
        "label"
    ) == "DATE"
]


if not after_dates:
    print("NONE")

else:
    for item in after_dates:

        print(
            f'{item["confidence"]:.4f} '
            f'[{item.get("source", "layoutlmv3"):20}] '
            f'-> {item["text"]} '
            f'normalized='
            f'{item.get("normalized_date")} '
            f'{item["bbox"]}'
        )
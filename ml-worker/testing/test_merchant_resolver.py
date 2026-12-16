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

from app.postprocessing.merchant_resolver import (
    MerchantResolver,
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


resolver = MerchantResolver()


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
print("MERCHANT TOKENS")
print("=" * 90)


merchant_tokens = [
    item
    for item in predictions
    if item.get(
        "label"
    ) == "MERCHANT"
]


if not merchant_tokens:
    print("NONE")

else:
    for item in merchant_tokens:

        print(
            f'{item["confidence"]:.4f} '
            f'-> {item["text"]:25} '
            f'{item["bbox"]}'
        )


print()
print("=" * 90)
print("RESOLVED MERCHANT")
print("=" * 90)


merchant = resolver.resolve(
    predictions
)


if merchant is None:
    print("NONE")

else:
    print(
        f'merchant={merchant["merchant"]}'
    )

    print(
        f'confidence='
        f'{merchant["confidence"]:.4f}'
    )

    print(
        f'score='
        f'{merchant["score"]:.4f}'
    )

    print(
        f'bbox='
        f'{merchant["bbox"]}'
    )
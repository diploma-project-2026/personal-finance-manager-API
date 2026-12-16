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

from app.postprocessing.total_resolver import (
    TotalResolver,
)


IMAGE_PATH = (
    ROOT_DIR
    / "dataset"
    / "img.png"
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


resolver = TotalResolver()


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
print("TOTAL TOKENS")
print("=" * 90)


total_tokens = [
    item
    for item in predictions
    if item.get(
        "label"
    ) == "TOTAL"
]


if not total_tokens:
    print("NONE")

else:
    for item in total_tokens:

        print(
            f'{item["confidence"]:.4f} '
            f'-> {item["text"]:20} '
            f'{item["bbox"]}'
        )


print()
print("=" * 90)
print("RESOLVED TOTAL")
print("=" * 90)


resolved = resolver.resolve(
    predictions
)


if resolved is None:
    print("NONE")

else:

    print(
        f'total='
        f'{resolved["total"]}'
    )

    print(
        f'text='
        f'{resolved["text"]}'
    )

    print(
        f'currency='
        f'{resolved["currency_code"]}'
    )

    print(
        f'confidence='
        f'{resolved["confidence"]:.4f}'
    )

    print(
        f'bbox='
        f'{resolved["bbox"]}'
    )
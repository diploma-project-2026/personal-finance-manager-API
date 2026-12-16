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

from app.assembly.receipt_assembler import (
    ReceiptAssembler,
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


print("Loading ReceiptAssembler...")

assembler = ReceiptAssembler()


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
# ASSEMBLER
# =========================================================

print()
print("Running ReceiptAssembler...")

result = assembler.assemble(
    predictions=predictions,
    ocr_words=words,
)


# =========================================================
# RESULT
# =========================================================

print()
print("=" * 90)
print("FINAL RECEIPT")
print("=" * 90)

print(
    f'MERCHANT: '
    f'{result["merchant"]}'
)

print(
    f'DATE: '
    f'{result["date"]}'
)

print(
    f'TOTAL: '
    f'{result["total"]}'
)

print(
    f'CURRENCY: '
    f'{result["currency_code"]}'
)


print()
print("=" * 90)
print("LINE ITEMS")
print("=" * 90)


line_items = result[
    "line_items"
]


if not line_items:

    print("NONE")

else:

    for index, item in enumerate(
        line_items,
        start=1,
    ):

        print(
            f'{index:02d}. '
            f'{item["name"]}'
        )

        print(
            f'    quantity='
            f'{item["quantity"]}'
        )

        print(
            f'    unit_price='
            f'{item["unit_price"]}'
        )

        print(
            f'    total_amount='
            f'{item["total_amount"]}'
        )
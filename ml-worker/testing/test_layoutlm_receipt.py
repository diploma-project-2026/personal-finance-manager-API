import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from app.recognition.receipt_text_recognizer import (
    ReceiptTextRecognizer,
)

from app.semantic.layoutlm_semantic_extractor import (
    LayoutLMv3SemanticExtractor,
)


# ---------------------------------------------------------
# PATHS
# ---------------------------------------------------------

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


# ---------------------------------------------------------
# LOAD MODELS
# ---------------------------------------------------------

print("Loading OCR...")

ocr = ReceiptTextRecognizer()

print("Loading semantic model...")

semantic = LayoutLMv3SemanticExtractor(
    model_path=str(MODEL_PATH)
)


# ---------------------------------------------------------
# OCR
# ---------------------------------------------------------

print("\nRunning OCR...")

lines = ocr.recognize(
    str(IMAGE_PATH)
)

print("\n================ OCR ================")

for line in lines:
    print(
        f'{line["text"]} | '
        f'{line["bbox"]}'
    )


# ---------------------------------------------------------
# SEMANTIC
# ---------------------------------------------------------

print("\nRunning LayoutLMv3...")

predictions = semantic.predict(
    image_path=str(IMAGE_PATH),
    lines=lines,
)


print(
    "\n"
    "================ SEMANTIC ================"
)

for item in predictions:
    if item["label"] != "OTHER":
        print(
            f'{item["label"]:12} '
            f'{item["confidence"]:.4f} '
            f'-> {item["text"]}'
        )
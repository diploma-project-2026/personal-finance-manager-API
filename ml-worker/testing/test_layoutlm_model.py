import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from app.semantic.layoutlm_semantic_extractor import (
    LayoutLMv3SemanticExtractor,
)


MODEL_PATH = (
    ROOT_DIR
    / "models"
    / "layoutlmv3_receipts_final"
)

extractor = LayoutLMv3SemanticExtractor(
    model_path=str(MODEL_PATH)
)

print("MODEL LOADED SUCCESSFULLY")
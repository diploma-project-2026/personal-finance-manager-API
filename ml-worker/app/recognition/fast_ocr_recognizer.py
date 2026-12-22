
import time

import cv2
import torch

from doctr.models import ocr_predictor


class FastOCRRecognizer:

    def __init__(self):
        print("Loading fast OCR pipeline...")

        self.device = torch.device(
            "cuda" if torch.cuda.is_available() else "cpu"
        )

        self.model = ocr_predictor(
            det_arch="fast_tiny",
            reco_arch="crnn_mobilenet_v3_small",
            pretrained=True,
            assume_straight_pages=True,
            det_bs=1,
            reco_bs=64,
        )

        self.model.to(self.device)
        self.model.eval()

        print("Fast OCR loaded.")
        print("Detector: FAST-Tiny")
        print("Recognizer: CRNN MobileNetV3 Small")
        print(f"Device: {self.device}")

    def recognize(self, image_path: str) -> list[dict]:
        started_at = time.perf_counter()

        image = cv2.imread(str(image_path))

        if image is None:
            raise ValueError(f"Cannot read image: {image_path}")

        height, width = image.shape[:2]

        image_rgb = cv2.cvtColor(
            image,
            cv2.COLOR_BGR2RGB
        )

        with torch.inference_mode():
            result = self.model([image_rgb])

        words = []

        for page in result.pages:
            for block in page.blocks:
                for line in block.lines:
                    for word in line.words:

                        text = word.value.strip()

                        if not text:
                            continue

                        (xmin, ymin), (xmax, ymax) = word.geometry

                        x1 = max(0, int(xmin * width))
                        y1 = max(0, int(ymin * height))

                        x2 = min(width, int(xmax * width))
                        y2 = min(height, int(ymax * height))

                        if x2 <= x1 or y2 <= y1:
                            continue

                        words.append({
                            "text": text,
                            "bbox": [x1, y1, x2, y2],
                        })

        words.sort(
            key=lambda item: (
                item["bbox"][1],
                item["bbox"][0],
            )
        )

        elapsed = time.perf_counter() - started_at

        print(f"Fast OCR recognized {len(words)} words")
        print(f"Fast OCR processing time: {elapsed:.2f} seconds")

        return words

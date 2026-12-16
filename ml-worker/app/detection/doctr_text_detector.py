from pathlib import Path

import cv2
from doctr.io import DocumentFile
from doctr.models import detection_predictor


class DoctrTextDetector:

    def __init__(self):
        print("Loading docTR text detector...")

        self.model = detection_predictor(
            arch="db_resnet50",
            pretrained=True,
            assume_straight_pages=True,
            preserve_aspect_ratio=True
        )

        print("docTR detector loaded.")

    def detect(self, image_path):
        image_path = Path(image_path)

        if not image_path.exists():
            raise FileNotFoundError(
                f"Image not found: {image_path}"
            )

        image = cv2.imread(
            str(image_path)
        )

        if image is None:
            raise ValueError(
                f"Cannot read image: {image_path}"
            )

        height, width = image.shape[:2]

        doc = DocumentFile.from_images(
            str(image_path)
        )

        result = self.model(doc)

        detected_words = result[0]["words"]

        regions = []

        for prediction in detected_words:

            x1_rel = float(prediction[0])
            y1_rel = float(prediction[1])
            x2_rel = float(prediction[2])
            y2_rel = float(prediction[3])

            score = float(prediction[4])

            x1 = int(x1_rel * width)
            y1 = int(y1_rel * height)
            x2 = int(x2_rel * width)
            y2 = int(y2_rel * height)

            padding_x = 5
            padding_y = 3

            x1 = max(
                0,
                x1 - padding_x
            )

            y1 = max(
                0,
                y1 - padding_y
            )

            x2 = min(
                width,
                x2 + padding_x
            )

            y2 = min(
                height,
                y2 + padding_y
            )

            if x2 <= x1 or y2 <= y1:
                continue

            crop = image[
                y1:y2,
                x1:x2
            ]

            regions.append({
                "bbox": [
                    x1,
                    y1,
                    x2,
                    y2
                ],
                "score": score,
                "image": crop
            })

        regions.sort(
            key=lambda item: (
                item["bbox"][1],
                item["bbox"][0]
            )
        )

        return regions

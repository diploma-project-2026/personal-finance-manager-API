from pathlib import Path

import cv2

from app.detection.doctr_text_detector import (
    DoctrTextDetector
)
from app.detection.text_line_grouper import (
    TextLineGrouper
)
from app.recognition.trocr_recognizer import (
    TrOCRRecognizer
)


class ReceiptTextRecognizer:

    def __init__(self):
        self.detector = DoctrTextDetector()

        self.grouper = TextLineGrouper(
            y_tolerance=12
        )

        self.recognizer = TrOCRRecognizer()

    def recognize(self, image_path):
        image_path = Path(image_path)

        image = cv2.imread(
            str(image_path)
        )

        if image is None:
            raise ValueError(
                f"Cannot read image: {image_path}"
            )

        regions = self.detector.detect(
            image_path
        )

        lines = self.grouper.group(
            regions,
            image
        )

        line_images = [
            line["image"]
            for line in lines
        ]

        texts = []

        batch_size = 8

        for start in range(
                0,
                len(line_images),
                batch_size
        ):
            end = min(
                start + batch_size,
                len(line_images)
            )

            batch = line_images[
                start:end
            ]

            print(
                f"Recognizing lines "
                f"{start + 1}-{end}"
                f"/{len(line_images)}"
            )

            batch_texts = (
                self.recognizer
                .recognize_batch(
                    batch
                )
            )

            texts.extend(
                batch_texts
            )

        result = []

        for index, (line, text) in enumerate(
                zip(lines, texts),
                start=1
        ):
            if not text:
                continue

            result.append({
                "index": index,
                "text": text,
                "bbox": line["bbox"]
            })

        return result

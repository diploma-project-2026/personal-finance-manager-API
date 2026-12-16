from pathlib import Path

import cv2

from app.detection.doctr_text_detector import DoctrTextDetector
from app.recognition.trocr_recognizer import TrOCRRecognizer


class ReceiptWordRecognizer:

    def __init__(
        self,
        batch_size: int = 16,
        crop_padding: int = 3,
    ):
        self.batch_size = batch_size
        self.crop_padding = crop_padding

        print("Loading word-level OCR...")

        self.detector = DoctrTextDetector()
        self.recognizer = TrOCRRecognizer()

        print("Word-level OCR loaded.")

    def recognize(
        self,
        image_path: str,
    ) -> list[dict]:

        image_path = str(
            Path(image_path)
        )

        image = cv2.imread(
            image_path
        )

        if image is None:
            raise ValueError(
                f"Could not read image: "
                f"{image_path}"
            )

        height, width = image.shape[:2]

        regions = self.detector.detect(
            image_path
        )

        if not regions:
            return []

        crops = []
        valid_regions = []

        for region in regions:
            bbox = self._extract_bbox(
                region,
                width,
                height,
            )

            if bbox is None:
                continue

            x1, y1, x2, y2 = bbox

            padded_bbox = (
                self._add_padding(
                    bbox,
                    width,
                    height,
                )
            )

            px1, py1, px2, py2 = (
                padded_bbox
            )

            crop = image[
                py1:py2,
                px1:px2
            ]

            if crop.size == 0:
                continue

            crop_rgb = cv2.cvtColor(
                crop,
                cv2.COLOR_BGR2RGB
            )

            crops.append(
                crop_rgb
            )

            # IMPORTANT:
            # LayoutLMv3 should receive the
            # original detector bbox,
            # not the padded crop bbox.
            valid_regions.append({
                "bbox": [
                    x1,
                    y1,
                    x2,
                    y2,
                ]
            })

        results = []

        for start in range(
            0,
            len(crops),
            self.batch_size
        ):
            end = min(
                start + self.batch_size,
                len(crops)
            )

            print(
                f"Recognizing words "
                f"{start + 1}-{end}/"
                f"{len(crops)}"
            )

            batch = crops[
                start:end
            ]

            texts = (
                self.recognizer
                .recognize_batch(
                    batch
                )
            )

            batch_regions = (
                valid_regions[
                    start:end
                ]
            )

            for text, region in zip(
                texts,
                batch_regions
            ):
                text = str(
                    text
                ).strip()

                if not text:
                    continue

                results.append({
                    "text": text,
                    "bbox": region[
                        "bbox"
                    ],
                })

        results.sort(
            key=lambda item: (
                item["bbox"][1],
                item["bbox"][0],
            )
        )

        return results

    def _extract_bbox(
        self,
        region,
        image_width,
        image_height,
    ):
        """
        Supports either:
        [x1, y1, x2, y2, score]
        or:
        {
            "bbox": [...]
        }
        """

        if isinstance(
            region,
            dict
        ):
            bbox = region.get(
                "bbox"
            )

            if bbox is None:
                return None

        else:
            bbox = region

        if len(bbox) < 4:
            return None

        x1, y1, x2, y2 = (
            bbox[:4]
        )

        # docTR may return normalized
        # coordinates [0..1].
        if (
            0 <= x1 <= 1
            and 0 <= y1 <= 1
            and 0 <= x2 <= 1
            and 0 <= y2 <= 1
        ):
            x1 *= image_width
            x2 *= image_width

            y1 *= image_height
            y2 *= image_height

        x1 = int(
            max(
                0,
                min(
                    image_width,
                    x1
                )
            )
        )

        y1 = int(
            max(
                0,
                min(
                    image_height,
                    y1
                )
            )
        )

        x2 = int(
            max(
                0,
                min(
                    image_width,
                    x2
                )
            )
        )

        y2 = int(
            max(
                0,
                min(
                    image_height,
                    y2
                )
            )
        )

        if (
            x2 <= x1
            or y2 <= y1
        ):
            return None

        return [
            x1,
            y1,
            x2,
            y2,
        ]

    def _add_padding(
        self,
        bbox,
        image_width,
        image_height,
    ):
        x1, y1, x2, y2 = bbox

        padding = (
            self.crop_padding
        )

        return [
            max(
                0,
                x1 - padding
            ),
            max(
                0,
                y1 - padding
            ),
            min(
                image_width,
                x2 + padding
            ),
            min(
                image_height,
                y2 + padding
            ),
        ]
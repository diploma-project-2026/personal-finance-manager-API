from pathlib import Path

import torch
from PIL import Image
from transformers import (
    AutoProcessor,
    AutoModelForTokenClassification,
)


class LayoutLMv3SemanticExtractor:
    def __init__(
        self,
        model_path: str,
        chunk_size: int = 120,
        chunk_stride: int = 80,
    ):
        self.model_path = Path(model_path)

        self.chunk_size = chunk_size
        self.chunk_stride = chunk_stride

        self.device = torch.device(
            "cuda"
            if torch.cuda.is_available()
            else "cpu"
        )

        print(
            f"Loading LayoutLMv3 from: "
            f"{self.model_path}"
        )

        self.processor = AutoProcessor.from_pretrained(
            self.model_path,
            apply_ocr=False,
        )

        self.model = (
            AutoModelForTokenClassification
            .from_pretrained(
                self.model_path
            )
        )

        self.model.to(
            self.device
        )

        self.model.eval()

        self.id2label = {
            int(key): value
            for key, value
            in self.model.config.id2label.items()
        }

        print(
            "LayoutLMv3 loaded. "
            f"Device: {self.device}"
        )

    # =========================================================
    # PUBLIC - OLD LINE-LEVEL INPUT
    # =========================================================

    def predict(
        self,
        image_path: str,
        lines: list[dict],
    ) -> list[dict]:
        """
        Backward-compatible method.

        Input:
        [
            {
                "text": "MAXIMA LT UAB",
                "bbox": [100, 50, 400, 90]
            },
            ...
        ]

        This method approximately splits line bbox
        into word-level bboxes.

        Prefer predict_words() for the final pipeline.
        """

        image = Image.open(
            image_path
        ).convert("RGB")

        image_width, image_height = (
            image.size
        )

        words = self._lines_to_words(
            lines
        )

        if not words:
            image.close()
            return []

        normalized_words = []

        for word in words:
            normalized_words.append({
                "text": word["text"],

                "bbox": self._normalize_bbox(
                    word["bbox"],
                    image_width,
                    image_height,
                ),

                "original_bbox": word[
                    "bbox"
                ],

                "line_index": word[
                    "line_index"
                ],
            })

        predictions = self._predict_chunks(
            image=image,
            words=normalized_words,
        )

        image.close()

        return predictions

    # =========================================================
    # PUBLIC - FINAL WORD-LEVEL INPUT
    # =========================================================

    def predict_words(
        self,
        image_path: str,
        words: list[dict],
    ) -> list[dict]:
        """
        Final production method.

        Input example:

        [
            {
                "text": "MAXIMA",
                "bbox": [235, 129, 305, 160]
            },
            {
                "text": "UAB",
                "bbox": [335, 129, 379, 161]
            },
            {
                "text": "14.95",
                "bbox": [504, 1125, 563, 1155]
            }
        ]

        Bounding boxes must be real word-level bboxes
        from the text detector.

        Returns:

        [
            {
                "text": "...",
                "bbox": [...],
                "line_index": ...,
                "label": "MERCHANT",
                "confidence": 0.98
            },
            ...
        ]
        """

        image = Image.open(
            image_path
        ).convert("RGB")

        image_width, image_height = (
            image.size
        )

        normalized_words = []

        for index, word in enumerate(
            words
        ):
            text = str(
                word.get(
                    "text",
                    ""
                )
            ).strip()

            bbox = word.get(
                "bbox"
            )

            if (
                not text
                or not bbox
                or len(bbox) != 4
            ):
                continue

            normalized_words.append({
                "text": text,

                "bbox": self._normalize_bbox(
                    bbox,
                    image_width,
                    image_height,
                ),

                "original_bbox": [
                    int(bbox[0]),
                    int(bbox[1]),
                    int(bbox[2]),
                    int(bbox[3]),
                ],

                "line_index": word.get(
                    "line_index",
                    index,
                ),
            })

        if not normalized_words:
            image.close()
            return []

        predictions = self._predict_chunks(
            image=image,
            words=normalized_words,
        )

        image.close()

        return predictions

    # =========================================================
    # CHUNKING
    # =========================================================

    def _predict_chunks(
        self,
        image,
        words,
    ):
        final_predictions = {}

        start = 0

        while start < len(words):
            end = min(
                start + self.chunk_size,
                len(words),
            )

            chunk = words[
                start:end
            ]

            chunk_predictions = (
                self._predict_single_chunk(
                    image=image,
                    words=chunk,
                )
            )

            for local_index, prediction in enumerate(
                chunk_predictions
            ):
                global_index = (
                    start + local_index
                )

                existing = (
                    final_predictions.get(
                        global_index
                    )
                )

                if (
                    existing is None
                    or prediction[
                        "confidence"
                    ]
                    > existing[
                        "confidence"
                    ]
                ):
                    final_predictions[
                        global_index
                    ] = prediction

            if end == len(words):
                break

            start += self.chunk_stride

        result = []

        for index in range(
            len(words)
        ):
            prediction = (
                final_predictions.get(
                    index
                )
            )

            if prediction is None:
                prediction = {
                    "label": "OTHER",
                    "confidence": 0.0,
                }

            result.append({
                "text": words[index][
                    "text"
                ],

                "bbox": words[index][
                    "original_bbox"
                ],

                "line_index": words[index][
                    "line_index"
                ],

                "label": prediction[
                    "label"
                ],

                "confidence": prediction[
                    "confidence"
                ],
            })

        return result

    # =========================================================
    # SINGLE CHUNK INFERENCE
    # =========================================================

    @torch.no_grad()
    def _predict_single_chunk(
        self,
        image,
        words,
    ):
        texts = [
            word["text"]
            for word in words
        ]

        boxes = [
            word["bbox"]
            for word in words
        ]

        encoding = self.processor(
            image,
            texts,
            boxes=boxes,
            padding="max_length",
            truncation=True,
            max_length=512,
            return_tensors="pt",
        )

        word_ids = encoding.word_ids(
            batch_index=0
        )

        model_inputs = {
            key: value.to(
                self.device
            )
            for key, value
            in encoding.items()
        }

        outputs = self.model(
            **model_inputs
        )

        probabilities = torch.softmax(
            outputs.logits,
            dim=-1,
        )[0]

        token_predictions = (
            probabilities.argmax(
                dim=-1
            )
        )

        word_results = {
            index: {
                "labels": [],
                "confidences": [],
            }
            for index in range(
                len(words)
            )
        }

        for token_index, word_id in enumerate(
            word_ids
        ):
            if word_id is None:
                continue

            if word_id >= len(words):
                continue

            label_id = int(
                token_predictions[
                    token_index
                ].item()
            )

            confidence = float(
                probabilities[
                    token_index,
                    label_id
                ].item()
            )

            label = self.id2label[
                label_id
            ]

            word_results[
                word_id
            ]["labels"].append(
                label
            )

            word_results[
                word_id
            ]["confidences"].append(
                confidence
            )

        results = []

        for word_index in range(
            len(words)
        ):
            data = word_results[
                word_index
            ]

            if not data[
                "labels"
            ]:
                results.append({
                    "label": "OTHER",
                    "confidence": 0.0,
                })
                continue

            # Majority vote between subtokens
            label_counts = {}

            for label in data[
                "labels"
            ]:
                label_counts[
                    label
                ] = (
                    label_counts.get(
                        label,
                        0
                    )
                    + 1
                )

            best_label = max(
                label_counts,
                key=label_counts.get,
            )

            matching_confidences = [
                confidence
                for label, confidence
                in zip(
                    data["labels"],
                    data[
                        "confidences"
                    ],
                )
                if label
                == best_label
            ]

            confidence = (
                sum(
                    matching_confidences
                )
                / len(
                    matching_confidences
                )
            )

            results.append({
                "label": best_label,
                "confidence": confidence,
            })

        return results

    # =========================================================
    # LINE -> WORD CONVERSION
    # OLD/FALLBACK PATH
    # =========================================================

    def _lines_to_words(
        self,
        lines,
    ):
        words = []

        for line_index, line in enumerate(
            lines
        ):
            text = str(
                line.get(
                    "text",
                    ""
                )
            ).strip()

            bbox = line.get(
                "bbox"
            )

            if (
                not text
                or not bbox
                or len(bbox) != 4
            ):
                continue

            line_words = (
                self._split_line_bbox(
                    text,
                    bbox,
                )
            )

            for word in line_words:
                word[
                    "line_index"
                ] = line_index

                words.append(
                    word
                )

        return words

    # =========================================================
    # APPROXIMATE WORD BBOX
    # ONLY FOR OLD predict()
    # =========================================================

    @staticmethod
    def _split_line_bbox(
        text,
        bbox,
    ):
        tokens = text.split()

        if not tokens:
            return []

        x1, y1, x2, y2 = bbox

        total_length = sum(
            len(token)
            for token in tokens
        )

        total_length += max(
            0,
            len(tokens) - 1
        )

        if total_length <= 0:
            return []

        full_width = max(
            1,
            x2 - x1
        )

        result = []

        current_x = float(
            x1
        )

        for token in tokens:
            ratio = (
                len(token)
                / total_length
            )

            token_width = (
                full_width
                * ratio
            )

            token_x2 = min(
                x2,
                current_x
                + token_width
            )

            result.append({
                "text": token,
                "bbox": [
                    int(
                        current_x
                    ),
                    int(y1),
                    int(
                        token_x2
                    ),
                    int(y2),
                ],
            })

            space_width = (
                full_width
                / total_length
            )

            current_x = (
                token_x2
                + space_width
            )

        return result

    # =========================================================
    # BBOX NORMALIZATION
    # =========================================================

    @staticmethod
    def _normalize_bbox(
        bbox,
        width,
        height,
    ):
        x1, y1, x2, y2 = bbox

        if width <= 0 or height <= 0:
            raise ValueError(
                "Image width and height "
                "must be greater than zero."
            )

        x1 = max(
            0,
            min(
                width,
                float(x1)
            )
        )

        y1 = max(
            0,
            min(
                height,
                float(y1)
            )
        )

        x2 = max(
            0,
            min(
                width,
                float(x2)
            )
        )

        y2 = max(
            0,
            min(
                height,
                float(y2)
            )
        )

        normalized = [
            int(
                1000
                * x1
                / width
            ),
            int(
                1000
                * y1
                / height
            ),
            int(
                1000
                * x2
                / width
            ),
            int(
                1000
                * y2
                / height
            ),
        ]

        # LayoutLMv3 expects 0..1000
        return [
            max(
                0,
                min(
                    1000,
                    value
                )
            )
            for value in normalized
        ]
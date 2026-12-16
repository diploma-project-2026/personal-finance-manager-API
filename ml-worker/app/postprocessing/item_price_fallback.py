import re


class ItemPriceFallback:
    """
    Universal geometry-based fallback for ITEM_PRICE.

    Does NOT contain store-specific rules.

    Logic:
        ITEM_NAME words
        -> group them into visual rows
        -> find a money-like OCR token to the right
        -> attach the nearest suitable token as ITEM_PRICE
    """

    MONEY_PATTERN = re.compile(
        r"""
        ^\s*
        [€$£]?
        -?
        \d{1,6}
        [.,]
        \d{2}
        [€$£]?
        \s*$
        """,
        re.VERBOSE,
    )

    def __init__(
            self,
            row_tolerance: float = 0.40,
            price_vertical_tolerance: float = 0.85,
            max_horizontal_gap: int = 700,
            min_item_confidence: float = 0.70,
    ):
        self.row_tolerance = row_tolerance

        self.price_vertical_tolerance = (
            price_vertical_tolerance
        )

        self.max_horizontal_gap = (
            max_horizontal_gap
        )

        self.min_item_confidence = (
            min_item_confidence
        )

    # =========================================================
    # PUBLIC
    # =========================================================

    def apply(
            self,
            predictions: list[dict],
            ocr_words: list[dict],
    ) -> list[dict]:
        """
        Returns semantic predictions with additional
        fallback ITEM_PRICE predictions.

        Existing semantic ITEM_PRICE predictions are preserved.
        """

        if not predictions:
            return predictions

        if not ocr_words:
            return predictions

        result = [
            dict(item)
            for item in predictions
        ]

        item_words = [
            item
            for item in predictions
            if (
                    item.get("label") == "ITEM_NAME"

                    and self._valid_bbox(
                item.get("bbox")
            )

                    and (
                            item.get(
                                "confidence",
                                0.0
                            ) >= self.min_item_confidence

                            or item.get(
                        "source"
                    ) == "item_row_recovery"
                    )
            )
        ]

        if not item_words:
            return result

        item_rows = self._group_item_rows(
            item_words
        )

        existing_prices = [
            item
            for item in predictions
            if item.get("label")
               == "ITEM_PRICE"
        ]

        used_price_boxes = {
            tuple(
                item["bbox"]
            )
            for item in existing_prices
            if self._valid_bbox(
                item.get("bbox")
            )
        }

        for row in item_rows:
            # If semantic model already found a price
            # for this visual row, fallback is unnecessary.
            semantic_price = (
                self._find_existing_price_for_row(
                    row=row,
                    prices=existing_prices,
                )
            )

            if semantic_price is not None:
                continue

            candidate = (
                self._find_price_candidate(
                    row=row,
                    ocr_words=ocr_words,
                    used_price_boxes=used_price_boxes,
                )
            )

            if candidate is None:
                continue

            bbox_key = tuple(
                candidate["bbox"]
            )

            used_price_boxes.add(
                bbox_key
            )

            result.append({
                "text": candidate[
                    "text"
                ],

                "bbox": candidate[
                    "bbox"
                ],

                "line_index": self._row_line_index(
                    row
                ),

                "label": "ITEM_PRICE",

                "confidence": candidate[
                    "fallback_confidence"
                ],

                "source": "geometry_fallback",
            })

        return result

    # =========================================================
    # GROUP ITEM_NAME WORDS INTO VISUAL ROWS
    # =========================================================

    def _group_item_rows(
            self,
            items: list[dict],
    ) -> list[list[dict]]:

        sorted_items = sorted(
            items,
            key=lambda item: (
                self._center_y(
                    item["bbox"]
                ),
                item["bbox"][0],
            )
        )

        rows = []

        for item in sorted_items:
            matched_row = None

            for row in rows:
                if self._belongs_to_row(
                        item,
                        row,
                ):
                    matched_row = row
                    break

            if matched_row is None:
                rows.append(
                    [item]
                )
            else:
                matched_row.append(
                    item
                )

        for row in rows:
            row.sort(
                key=lambda item:
                item["bbox"][0]
            )

        return rows

    def _belongs_to_row(
            self,
            item: dict,
            row: list[dict],
    ) -> bool:

        item_bbox = item["bbox"]

        item_center = self._center_y(
            item_bbox
        )

        row_center = sum(
            self._center_y(
                row_item["bbox"]
            )
            for row_item in row
        ) / len(row)

        avg_height = sum(
            self._height(
                row_item["bbox"]
            )
            for row_item in row
        ) / len(row)

        item_height = self._height(
            item_bbox
        )

        reference_height = max(
            1.0,
            avg_height,
            item_height,
        )

        # IMPORTANT:
        # strict tolerance only for joining ITEM_NAME words
        # into the same visual row.
        allowed_distance = (
                reference_height
                * self.row_tolerance
        )

        return (
                abs(
                    item_center
                    - row_center
                )
                <= allowed_distance
        )

    # =========================================================
    # FIND PRICE
    # =========================================================

    def _find_price_candidate(
            self,
            row: list[dict],
            ocr_words: list[dict],
            used_price_boxes: set,
    ):

        row_bbox = self._merge_bboxes(
            [
                item["bbox"]
                for item in row
            ]
        )

        row_right = row_bbox[2]

        row_center_y = self._center_y(
            row_bbox
        )

        row_height = self._height(
            row_bbox
        )

        candidates = []

        item_boxes = {
            tuple(
                item["bbox"]
            )
            for item in row
        }

        for word in ocr_words:
            text = str(
                word.get(
                    "text",
                    ""
                )
            ).strip()

            bbox = word.get(
                "bbox"
            )

            if not self._valid_bbox(
                    bbox
            ):
                continue

            bbox_tuple = tuple(
                bbox
            )

            # Do not use an ITEM_NAME word itself.
            if bbox_tuple in item_boxes:
                continue

            if bbox_tuple in used_price_boxes:
                continue

            if not self._is_money(
                    text
            ):
                continue

            candidate_center_x = (
                                         bbox[0]
                                         + bbox[2]
                                 ) / 2.0

            # Price must be to the right of the item name row.
            if candidate_center_x <= row_right:
                continue

            horizontal_gap = (
                    bbox[0]
                    - row_right
            )

            if (
                    horizontal_gap
                    > self.max_horizontal_gap
            ):
                continue

            candidate_center_y = (
                self._center_y(
                    bbox
                )
            )

            vertical_distance = abs(
                candidate_center_y
                - row_center_y
            )

            candidate_height = (
                self._height(
                    bbox
                )
            )

            # IMPORTANT:
            # looser tolerance for matching price to item row.
            allowed_vertical_distance = (
                    max(
                        row_height,
                        candidate_height,
                        1
                    )
                    * self.price_vertical_tolerance
            )

            if (
                    vertical_distance
                    > allowed_vertical_distance
            ):
                continue

            vertical_score = max(
                0.0,
                1.0
                - (
                        vertical_distance
                        / max(
                    allowed_vertical_distance,
                    1.0,
                )
                )
            )

            horizontal_score = max(
                0.0,
                1.0
                - (
                        max(
                            horizontal_gap,
                            0
                        )
                        / max(
                    self.max_horizontal_gap,
                    1,
                )
                )
            )

            # Vertical alignment matters more
            # than horizontal distance.
            score = (
                    vertical_score * 0.75
                    + horizontal_score * 0.25
            )

            candidates.append({
                "text": text,
                "bbox": bbox,
                "score": score,
                "vertical_distance":
                    vertical_distance,
                "horizontal_gap":
                    horizontal_gap,
            })

        if not candidates:
            return None

        candidates.sort(
            key=lambda candidate: (
                -candidate[
                    "score"
                ],
                candidate[
                    "vertical_distance"
                ],
                candidate[
                    "horizontal_gap"
                ],
            )
        )

        best = candidates[0]

        return {
            "text": best[
                "text"
            ],

            "bbox": best[
                "bbox"
            ],

            "fallback_confidence": round(
                best["score"],
                4,
            ),
        }

    # =========================================================
    # EXISTING SEMANTIC PRICE
    # =========================================================

    def _find_existing_price_for_row(
            self,
            row: list[dict],
            prices: list[dict],
    ):

        if not prices:
            return None

        row_bbox = self._merge_bboxes(
            [
                item["bbox"]
                for item in row
            ]
        )

        row_center_y = self._center_y(
            row_bbox
        )

        row_height = self._height(
            row_bbox
        )

        for price in prices:
            bbox = price.get(
                "bbox"
            )

            if not self._valid_bbox(
                    bbox
            ):
                continue

            if (
                    self._center_x(
                        bbox
                    )
                    <= row_bbox[2]
            ):
                continue

            distance_y = abs(
                self._center_y(
                    bbox
                )
                - row_center_y
            )

            allowed = (
                    max(
                        row_height,
                        self._height(
                            bbox
                        ),
                        1,
                    )
                    * self.price_vertical_tolerance
            )

            if distance_y <= allowed:
                return price

        return None

    # =========================================================
    # MONEY
    # =========================================================

    def _is_money(
            self,
            text: str,
    ) -> bool:

        if not text:
            return False

        cleaned = (
            text
            .strip()
            .replace(
                " ",
                ""
            )
        )

        return bool(
            self.MONEY_PATTERN.fullmatch(
                cleaned
            )
        )

    # =========================================================
    # GEOMETRY
    # =========================================================

    @staticmethod
    def _valid_bbox(
            bbox,
    ) -> bool:

        if (
                not bbox
                or len(bbox) != 4
        ):
            return False

        x1, y1, x2, y2 = bbox

        return (
                x2 > x1
                and y2 > y1
        )

    @staticmethod
    def _center_x(
            bbox,
    ):
        return (
                bbox[0]
                + bbox[2]
        ) / 2.0

    @staticmethod
    def _center_y(
            bbox,
    ):
        return (
                bbox[1]
                + bbox[3]
        ) / 2.0

    @staticmethod
    def _height(
            bbox,
    ):
        return max(
            1,
            bbox[3]
            - bbox[1]
        )

    @staticmethod
    def _merge_bboxes(
            boxes,
    ):
        return [
            min(
                bbox[0]
                for bbox in boxes
            ),
            min(
                bbox[1]
                for bbox in boxes
            ),
            max(
                bbox[2]
                for bbox in boxes
            ),
            max(
                bbox[3]
                for bbox in boxes
            ),
        ]

    @staticmethod
    def _row_line_index(
            row,
    ):
        values = [
            item.get(
                "line_index"
            )
            for item in row
            if item.get(
                "line_index"
            )
               is not None
        ]

        if not values:
            return None

        return values[0]

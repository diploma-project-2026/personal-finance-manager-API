class MerchantResolver:
    """
    Resolve multiple MERCHANT token predictions
    into one merchant candidate.

    Universal strategy:
        1. Take all MERCHANT predictions.
        2. Group them into visual rows.
        3. Score each row.
        4. Prefer rows with:
           - multiple merchant tokens
           - high semantic confidence
           - mostly alphabetic text
           - reasonable merchant-name length
        5. Return one best merchant string.

    No store-specific rules.
    """

    def __init__(
        self,
        row_tolerance: float = 0.55,
        min_confidence: float = 0.50,
    ):
        self.row_tolerance = row_tolerance
        self.min_confidence = min_confidence

    # =========================================================
    # PUBLIC
    # =========================================================

    def resolve(
        self,
        predictions: list[dict],
    ) -> dict | None:

        merchant_tokens = [
            item
            for item in predictions
            if (
                item.get("label") == "MERCHANT"
                and item.get(
                    "confidence",
                    0.0
                ) >= self.min_confidence
                and self._valid_bbox(
                    item.get("bbox")
                )
                and str(
                    item.get(
                        "text",
                        ""
                    )
                ).strip()
            )
        ]

        if not merchant_tokens:
            return None

        rows = self._group_rows(
            merchant_tokens
        )

        if not rows:
            return None

        candidates = []

        for row in rows:

            row = sorted(
                row,
                key=lambda item:
                item["bbox"][0]
            )

            text = " ".join(
                str(
                    item.get(
                        "text",
                        ""
                    )
                ).strip()
                for item in row
                if str(
                    item.get(
                        "text",
                        ""
                    )
                ).strip()
            )

            if not text:
                continue

            avg_confidence = (
                sum(
                    item.get(
                        "confidence",
                        0.0
                    )
                    for item in row
                )
                / len(row)
            )

            bbox = self._merge_bboxes(
                [
                    item["bbox"]
                    for item in row
                ]
            )

            token_count = len(row)

            alpha_chars = sum(
                character.isalpha()
                for character in text
            )

            total_chars = max(
                1,
                len(text)
            )

            alpha_ratio = (
                alpha_chars
                / total_chars
            )

            # -------------------------------------------------
            # SCORE
            # -------------------------------------------------

            score = 0.0

            # Semantic confidence is important,
            # but must not dominate everything else.
            score += (
                avg_confidence
                * 0.35
            )

            # Strong preference for multi-token merchant names.
            if token_count >= 3:
                token_score = 1.0

            elif token_count == 2:
                token_score = 0.70

            else:
                token_score = 0.15

            score += (
                token_score
                * 0.35
            )

            # Prefer rows that are mostly textual.
            score += (
                alpha_ratio
                * 0.15
            )

            # Prefer a reasonable merchant-name length.
            length_score = min(
                len(text) / 25.0,
                1.0,
            )

            score += (
                length_score
                * 0.15
            )

            # Penalize isolated merchant tokens.
            if token_count == 1:
                score -= 0.10

            candidates.append({
                "text": text,

                "bbox": bbox,

                "confidence":
                    avg_confidence,

                "score":
                    score,

                "token_count":
                    token_count,
            })

        if not candidates:
            return None

        # Highest score wins.
        # If scores are equal, prefer the upper row.
        candidates.sort(
            key=lambda item: (
                -item["score"],
                item["bbox"][1],
            )
        )

        best = candidates[0]

        return {
            "merchant":
                best["text"],

            "bbox":
                best["bbox"],

            "confidence":
                best["confidence"],

            "score":
                round(
                    best["score"],
                    4,
                ),

            "source":
                "merchant_resolver",
        }

    # =========================================================
    # ROW GROUPING
    # =========================================================

    def _group_rows(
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

        # Sort every row left-to-right.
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

        item_center = self._center_y(
            item["bbox"]
        )

        row_center = (
            sum(
                self._center_y(
                    row_item["bbox"]
                )
                for row_item in row
            )
            / len(row)
        )

        avg_height = (
            sum(
                self._height(
                    row_item["bbox"]
                )
                for row_item in row
            )
            / len(row)
        )

        item_height = self._height(
            item["bbox"]
        )

        reference_height = max(
            1.0,
            avg_height,
            item_height,
        )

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

        if not boxes:
            return None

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
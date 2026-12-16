import re


class ItemRowRecovery:
    """
    Recover missed ITEM_NAME rows using OCR geometry.

    Universal logic:
        1. Find the vertical ITEM zone from existing ITEM_NAME predictions.
        2. Group OCR words into visual rows.
        3. Inside the ITEM zone, look for rows with:
           - text on the left
           - a positive money-like token on the right
        4. Reject rows that look like quantity/unit metadata.
        5. If LayoutLMv3 did not already mark the row as ITEM_NAME,
           add the text words as recovered ITEM_NAME predictions.

    No store-specific rules.
    """

    MONEY_PATTERN = re.compile(
        r"""
        ^\s*
        [€$£]?
        \d{1,6}
        [.,]
        \d{2}
        [€$£]?
        \s*$
        """,
        re.VERBOSE,
    )

    NUMBER_PATTERN = re.compile(
        r"""
        ^\s*
        \d+
        ([.,]\d+)?
        \s*$
        """,
        re.VERBOSE,
    )

    UNIT_PATTERN = re.compile(
        r"""
        ^(
            KG
            |G
            |L
            |ML
            |CL
            |PCS
            |PC
            |PCS[.,]?
            |UPCS[.,]?
            |EA
        )$
        """,
        re.VERBOSE | re.IGNORECASE,
    )

    def __init__(
        self,
        row_tolerance: float = 0.45,
        item_zone_margin: int = 20,
        min_text_words: int = 1,
        min_price_x_ratio: float = 0.55,
        recovery_confidence: float = 0.65,
    ):
        self.row_tolerance = row_tolerance
        self.item_zone_margin = item_zone_margin
        self.min_text_words = min_text_words
        self.min_price_x_ratio = min_price_x_ratio
        self.recovery_confidence = recovery_confidence

    # =========================================================
    # PUBLIC
    # =========================================================

    def apply(
        self,
        predictions: list[dict],
        ocr_words: list[dict],
    ) -> list[dict]:

        if not predictions:
            return predictions

        if not ocr_words:
            return predictions

        result = [
            dict(item)
            for item in predictions
        ]

        existing_item_names = [
            item
            for item in predictions
            if (
                item.get("label") == "ITEM_NAME"
                and self._valid_bbox(
                    item.get("bbox")
                )
            )
        ]

        if not existing_item_names:
            return result

        item_zone = self._get_item_zone(
            existing_item_names
        )

        if item_zone is None:
            return result

        image_width = self._estimate_image_width(
            ocr_words
        )

        if image_width <= 0:
            return result

        ocr_rows = self._group_ocr_rows(
            ocr_words
        )

        existing_item_boxes = {
            tuple(
                item["bbox"]
            )
            for item in existing_item_names
            if self._valid_bbox(
                item.get("bbox")
            )
        }

        for row in ocr_rows:

            # -------------------------------------------------
            # Must be inside the known item section
            # -------------------------------------------------

            if not self._row_inside_item_zone(
                row=row,
                item_zone=item_zone,
            ):
                continue

            # -------------------------------------------------
            # Detect text + right-side price
            # -------------------------------------------------

            row_analysis = self._analyze_row(
                row=row,
                image_width=image_width,
            )

            if row_analysis is None:
                continue

            text_words = row_analysis[
                "text_words"
            ]

            price_word = row_analysis[
                "price_word"
            ]

            if (
                len(text_words)
                < self.min_text_words
            ):
                continue

            # -------------------------------------------------
            # NEW:
            # Reject quantity/unit/service-like rows
            #
            # Example:
            #     10.5 UPCS   2.49
            #
            # should not become an ITEM_NAME.
            # -------------------------------------------------

            if not self._looks_like_item_text(
                text_words
            ):
                continue

            # -------------------------------------------------
            # Do not duplicate an existing semantic ITEM_NAME
            # -------------------------------------------------

            already_covered = (
                self._row_has_existing_item_name(
                    text_words=text_words,
                    existing_item_boxes=(
                        existing_item_boxes
                    ),
                )
            )

            if already_covered:
                continue

            # -------------------------------------------------
            # Recover ITEM_NAME words
            # -------------------------------------------------

            for word in text_words:

                bbox = word.get(
                    "bbox"
                )

                if not self._valid_bbox(
                    bbox
                ):
                    continue

                text = str(
                    word.get(
                        "text",
                        ""
                    )
                ).strip()

                if not text:
                    continue

                bbox_key = tuple(
                    bbox
                )

                if (
                    bbox_key
                    in existing_item_boxes
                ):
                    continue

                result.append({
                    "text": text,

                    "bbox": bbox,

                    "line_index": word.get(
                        "line_index"
                    ),

                    "label": "ITEM_NAME",

                    "confidence":
                        self.recovery_confidence,

                    "source":
                        "item_row_recovery",

                    "recovery_price_hint":
                        price_word.get(
                            "text"
                        ),
                })

                existing_item_boxes.add(
                    bbox_key
                )

        return result

    # =========================================================
    # ITEM TEXT VALIDATION
    # =========================================================

    def _looks_like_item_text(
        self,
        words: list[dict],
    ) -> bool:
        """
        Decide whether the text to the left of a price looks
        like an item description rather than quantity metadata.

        Examples we want to keep:
            WELL DONE CANNED COM
            WASHED CARROTS
            ONIONS
            LINKEJIMAI ... POTATOES
            BIG SHOPPING BAG

        Examples we want to reject:
            10.5 UPCS
            0.756 KG
            3 X PCS
        """

        texts = []

        for word in words:

            text = str(
                word.get(
                    "text",
                    ""
                )
            ).strip()

            if text:
                texts.append(
                    text
                )

        if not texts:
            return False

        alphabetic_words = []
        numeric_words = []
        unit_words = []

        for text in texts:

            cleaned = (
                text
                .strip()
                .strip(
                    ":;,()[]{}"
                )
            )

            if not cleaned:
                continue

            # Pure number / decimal.
            if self.NUMBER_PATTERN.fullmatch(
                cleaned
            ):
                numeric_words.append(
                    cleaned
                )
                continue

            # Common measurement/count token.
            if self.UNIT_PATTERN.fullmatch(
                cleaned
            ):
                unit_words.append(
                    cleaned
                )
                continue

            letters = sum(
                character.isalpha()
                for character in cleaned
            )

            if letters >= 2:
                alphabetic_words.append(
                    cleaned
                )

        # -----------------------------------------------------
        # No meaningful text at all.
        # -----------------------------------------------------

        if not alphabetic_words:
            return False

        # -----------------------------------------------------
        # Typical quantity row:
        #
        # 10.5 UPCS
        # 0.756 KG
        #
        # One number + one short unit-like token.
        # -----------------------------------------------------

        if (
            len(texts) <= 2
            and numeric_words
            and unit_words
        ):
            return False

        # -----------------------------------------------------
        # Generic numeric + short-code fallback.
        #
        # Handles OCR-corrupted units such as:
        # 10.5 UPOS
        # 2.0 K9
        #
        # We only apply this to VERY short rows so that
        # legitimate item names containing numbers are kept.
        # -----------------------------------------------------

        if (
            len(texts) <= 2
            and numeric_words
        ):
            meaningful_long_words = [
                text
                for text
                in alphabetic_words
                if len(
                    re.sub(
                        r"[^A-Za-zÀ-ž]",
                        "",
                        text,
                    )
                ) >= 6
            ]

            if not meaningful_long_words:
                return False

        return True

    # =========================================================
    # ITEM ZONE
    # =========================================================

    def _get_item_zone(
        self,
        item_names: list[dict],
    ):

        boxes = [
            item["bbox"]
            for item in item_names
            if self._valid_bbox(
                item.get("bbox")
            )
        ]

        if not boxes:
            return None

        top = min(
            bbox[1]
            for bbox in boxes
        )

        bottom = max(
            bbox[3]
            for bbox in boxes
        )

        return {
            "top": max(
                0,
                top
                - self.item_zone_margin
            ),

            "bottom": (
                bottom
                + self.item_zone_margin
            ),
        }

    def _row_inside_item_zone(
        self,
        row: list[dict],
        item_zone: dict,
    ) -> bool:

        boxes = [
            word["bbox"]
            for word in row
            if self._valid_bbox(
                word.get("bbox")
            )
        ]

        if not boxes:
            return False

        row_bbox = self._merge_bboxes(
            boxes
        )

        if row_bbox is None:
            return False

        center_y = self._center_y(
            row_bbox
        )

        return (
            item_zone["top"]
            <= center_y
            <= item_zone["bottom"]
        )

    # =========================================================
    # OCR ROW GROUPING
    # =========================================================

    def _group_ocr_rows(
        self,
        words: list[dict],
    ) -> list[list[dict]]:

        valid_words = [
            word
            for word in words
            if (
                str(
                    word.get(
                        "text",
                        ""
                    )
                ).strip()

                and self._valid_bbox(
                    word.get(
                        "bbox"
                    )
                )
            )
        ]

        sorted_words = sorted(
            valid_words,
            key=lambda word: (
                self._center_y(
                    word["bbox"]
                ),
                word["bbox"][0],
            )
        )

        rows = []

        for word in sorted_words:

            matched_row = None

            for row in rows:

                if self._belongs_to_row(
                    word,
                    row,
                ):
                    matched_row = row
                    break

            if matched_row is None:
                rows.append(
                    [word]
                )
            else:
                matched_row.append(
                    word
                )

        for row in rows:

            row.sort(
                key=lambda word:
                word["bbox"][0]
            )

        return rows

    def _belongs_to_row(
        self,
        word: dict,
        row: list[dict],
    ) -> bool:

        word_bbox = word[
            "bbox"
        ]

        word_center = (
            self._center_y(
                word_bbox
            )
        )

        row_center = sum(
            self._center_y(
                row_word[
                    "bbox"
                ]
            )
            for row_word in row
        ) / len(row)

        avg_height = sum(
            self._height(
                row_word[
                    "bbox"
                ]
            )
            for row_word in row
        ) / len(row)

        word_height = (
            self._height(
                word_bbox
            )
        )

        reference_height = max(
            1.0,
            avg_height,
            word_height,
        )

        allowed_distance = (
            reference_height
            * self.row_tolerance
        )

        return (
            abs(
                word_center
                - row_center
            )
            <= allowed_distance
        )

    # =========================================================
    # ROW ANALYSIS
    # =========================================================

    def _analyze_row(
        self,
        row: list[dict],
        image_width: int,
    ):

        if not row:
            return None

        positive_money_words = []

        for word in row:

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

            if not self._is_positive_money(
                text
            ):
                continue

            center_x = self._center_x(
                bbox
            )

            # Price should normally be on the
            # right side of the receipt row.
            if (
                center_x
                < (
                    image_width
                    * self.min_price_x_ratio
                )
            ):
                continue

            positive_money_words.append(
                word
            )

        if not positive_money_words:
            return None

        # Right-most positive money value
        # is the most likely item total/price.
        price_word = max(
            positive_money_words,
            key=lambda word:
            self._center_x(
                word["bbox"]
            )
        )

        price_x = price_word[
            "bbox"
        ][0]

        text_words = []

        for word in row:

            bbox = word.get(
                "bbox"
            )

            if not self._valid_bbox(
                bbox
            ):
                continue

            text = str(
                word.get(
                    "text",
                    ""
                )
            ).strip()

            if not text:
                continue

            # Only words left of selected price.
            if bbox[2] >= price_x:
                continue

            # Money itself must never become ITEM_NAME.
            if self._is_money(
                text
            ):
                continue

            text_words.append(
                word
            )

        if not text_words:
            return None

        return {
            "text_words":
                text_words,

            "price_word":
                price_word,
        }

    # =========================================================
    # EXISTING ITEM CHECK
    # =========================================================

    def _row_has_existing_item_name(
        self,
        text_words: list[dict],
        existing_item_boxes: set,
    ) -> bool:
        """
        If at least one OCR word from this row already has
        ITEM_NAME semantic classification, consider it covered.
        """

        for word in text_words:

            bbox = word.get(
                "bbox"
            )

            if not self._valid_bbox(
                bbox
            ):
                continue

            if (
                tuple(
                    bbox
                )
                in existing_item_boxes
            ):
                return True

        return False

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

        optional_sign = cleaned

        if optional_sign.startswith(
            "-"
        ):
            optional_sign = (
                optional_sign[1:]
            )

        return bool(
            self.MONEY_PATTERN.fullmatch(
                optional_sign
            )
        )

    def _is_positive_money(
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

        # Discounts must not create new item rows.
        if cleaned.startswith(
            "-"
        ):
            return False

        return bool(
            self.MONEY_PATTERN.fullmatch(
                cleaned
            )
        )

    # =========================================================
    # IMAGE / GEOMETRY
    # =========================================================

    @staticmethod
    def _estimate_image_width(
        words: list[dict],
    ) -> int:

        right_edges = [
            word["bbox"][2]
            for word in words
            if (
                word.get("bbox")
                and len(
                    word["bbox"]
                ) == 4
            )
        ]

        if not right_edges:
            return 0

        return max(
            right_edges
        )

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
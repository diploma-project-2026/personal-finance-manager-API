import re
from datetime import datetime


class DateFallback:
    """
    Universal DATE fallback.

    Strategy:
        1. Keep existing semantic DATE predictions.
        2. If no usable DATE exists:
           - group OCR words into visual rows
           - search for common date formats
           - normalize found date to YYYY-MM-DD
        3. Return predictions with an added DATE token.

    No store-specific rules.
    """

    NUMERIC_DATE_PATTERNS = [
        # 2025-04-07
        re.compile(
            r"\b"
            r"(?P<year>\d{4})"
            r"[-./]"
            r"(?P<month>\d{1,2})"
            r"[-./]"
            r"(?P<day>\d{1,2})"
            r"\b"
        ),

        # 07-04-2025 / 07.04.2025 / 07/04/2025
        re.compile(
            r"\b"
            r"(?P<day>\d{1,2})"
            r"[-./]"
            r"(?P<month>\d{1,2})"
            r"[-./]"
            r"(?P<year>\d{4})"
            r"\b"
        ),
    ]

    MONTH_NAMES = {
        "JANUARY": 1,
        "JAN": 1,

        "FEBRUARY": 2,
        "FEB": 2,

        "MARCH": 3,
        "MAR": 3,

        "APRIL": 4,
        "APR": 4,

        "MAY": 5,

        "JUNE": 6,
        "JUN": 6,

        "JULY": 7,
        "JUL": 7,

        "AUGUST": 8,
        "AUG": 8,

        "SEPTEMBER": 9,
        "SEP": 9,
        "SEPT": 9,

        "OCTOBER": 10,
        "OCT": 10,

        "NOVEMBER": 11,
        "NOV": 11,

        "DECEMBER": 12,
        "DEC": 12,
    }

    TEXT_MONTH_PATTERN = re.compile(
        r"\b"
        r"(?P<month>[A-Za-z]+)"
        r"\s+"
        r"(?P<day>\d{1,2})"
        r"(?:,)?"
        r"\s+"
        r"(?P<year>\d{4})"
        r"\b",
        re.IGNORECASE,
    )

    REVERSE_TEXT_MONTH_PATTERN = re.compile(
        r"\b"
        r"(?P<day>\d{1,2})"
        r"\s+"
        r"(?P<month>[A-Za-z]+)"
        r"\s+"
        r"(?P<year>\d{4})"
        r"\b",
        re.IGNORECASE,
    )

    def __init__(
        self,
        row_tolerance: float = 0.45,
        fallback_confidence: float = 0.70,
    ):
        self.row_tolerance = row_tolerance
        self.fallback_confidence = fallback_confidence

    # =========================================================
    # PUBLIC
    # =========================================================

    def apply(
        self,
        predictions: list[dict],
        ocr_words: list[dict],
    ) -> list[dict]:

        result = [
            dict(item)
            for item in predictions
        ]

        # -----------------------------------------------------
        # If LayoutLMv3 already found a usable DATE,
        # do not add another one.
        # -----------------------------------------------------

        existing_date = self._find_existing_date(
            predictions
        )

        if existing_date is not None:
            return result

        if not ocr_words:
            return result

        rows = self._group_ocr_rows(
            ocr_words
        )

        candidates = []

        for row in rows:

            candidate = self._extract_date_from_row(
                row
            )

            if candidate is None:
                continue

            candidates.append(
                candidate
            )

        if not candidates:
            return result

        # Prefer higher-scoring candidate.
        candidates.sort(
            key=lambda item: (
                -item["score"],
                item["bbox"][1],
            )
        )

        best = candidates[0]

        result.append({
            "text": best[
                "text"
            ],

            "normalized_date": best[
                "normalized_date"
            ],

            "bbox": best[
                "bbox"
            ],

            "line_index": best.get(
                "line_index"
            ),

            "label": "DATE",

            "confidence":
                self.fallback_confidence,

            "source":
                "date_fallback",
        })

        return result

    # =========================================================
    # EXISTING DATE
    # =========================================================

    def _find_existing_date(
        self,
        predictions: list[dict],
    ):

        for item in predictions:

            if item.get(
                "label"
            ) != "DATE":
                continue

            text = str(
                item.get(
                    "text",
                    ""
                )
            ).strip()

            if not text:
                continue

            normalized = (
                self._parse_date_text(
                    text
                )
            )

            if normalized is not None:
                return item

        return None

    # =========================================================
    # ROW DATE EXTRACTION
    # =========================================================

    def _extract_date_from_row(
        self,
        row: list[dict],
    ):

        if not row:
            return None

        sorted_row = sorted(
            row,
            key=lambda word:
            word["bbox"][0]
        )

        texts = [
            str(
                word.get(
                    "text",
                    ""
                )
            ).strip()
            for word in sorted_row
        ]

        texts = [
            text
            for text in texts
            if text
        ]

        if not texts:
            return None

        row_text = " ".join(
            texts
        )

        normalized_date = (
            self._parse_date_text(
                row_text
            )
        )

        if normalized_date is None:
            return None

        bbox = self._merge_bboxes(
            [
                word["bbox"]
                for word in sorted_row
                if self._valid_bbox(
                    word.get("bbox")
                )
            ]
        )

        if bbox is None:
            return None

        # Prefer rows near the top half of the receipt.
        # Date is usually metadata, not a footer value.
        score = 1.0

        return {
            "text": row_text,

            "normalized_date":
                normalized_date,

            "bbox": bbox,

            "line_index": sorted_row[
                0
            ].get(
                "line_index"
            ),

            "score": score,
        }

    # =========================================================
    # DATE PARSING
    # =========================================================

    def _parse_date_text(
        self,
        text: str,
    ):

        if not text:
            return None

        cleaned = (
            text
            .strip()
            .replace(",", " ")
        )

        cleaned = re.sub(
            r"\s+",
            " ",
            cleaned,
        )

        # -----------------------------------------------------
        # YYYY-MM-DD
        # -----------------------------------------------------

        for index, pattern in enumerate(
            self.NUMERIC_DATE_PATTERNS
        ):

            match = pattern.search(
                cleaned
            )

            if match is None:
                continue

            try:

                year = int(
                    match.group(
                        "year"
                    )
                )

                month = int(
                    match.group(
                        "month"
                    )
                )

                day = int(
                    match.group(
                        "day"
                    )
                )

                date_value = datetime(
                    year,
                    month,
                    day,
                )

                return date_value.strftime(
                    "%Y-%m-%d"
                )

            except ValueError:
                continue

        # -----------------------------------------------------
        # APRIL 7 2025
        # -----------------------------------------------------

        match = self.TEXT_MONTH_PATTERN.search(
            cleaned
        )

        if match is not None:

            month_name = (
                match.group(
                    "month"
                )
                .upper()
            )

            month = self.MONTH_NAMES.get(
                month_name
            )

            if month is not None:

                try:

                    day = int(
                        match.group(
                            "day"
                        )
                    )

                    year = int(
                        match.group(
                            "year"
                        )
                    )

                    date_value = datetime(
                        year,
                        month,
                        day,
                    )

                    return date_value.strftime(
                        "%Y-%m-%d"
                    )

                except ValueError:
                    pass

        # -----------------------------------------------------
        # 7 APRIL 2025
        # -----------------------------------------------------

        match = (
            self.REVERSE_TEXT_MONTH_PATTERN.search(
                cleaned
            )
        )

        if match is not None:

            month_name = (
                match.group(
                    "month"
                )
                .upper()
            )

            month = self.MONTH_NAMES.get(
                month_name
            )

            if month is not None:

                try:

                    day = int(
                        match.group(
                            "day"
                        )
                    )

                    year = int(
                        match.group(
                            "year"
                        )
                    )

                    date_value = datetime(
                        year,
                        month,
                        day,
                    )

                    return date_value.strftime(
                        "%Y-%m-%d"
                    )

                except ValueError:
                    pass

        return None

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

        word_center = self._center_y(
            word_bbox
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

        word_height = self._height(
            word_bbox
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
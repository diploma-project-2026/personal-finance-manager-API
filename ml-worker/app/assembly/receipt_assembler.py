import re
from decimal import Decimal, InvalidOperation

from app.postprocessing.date_fallback import DateFallback
from app.postprocessing.item_row_recovery import ItemRowRecovery
from app.postprocessing.item_price_fallback import ItemPriceFallback
from app.postprocessing.merchant_resolver import MerchantResolver
from app.postprocessing.total_resolver import TotalResolver
from app.postprocessing.line_item_resolver import LineItemResolver


class ReceiptAssembler:
    """
    Build final structured receipt data from OCR + semantic predictions.

    Final result:

        {
            "merchant": str | None,
            "date": str | None,
            "total": Decimal | None,
            "currency_code": str | None,
            "line_items": [
                {
                    "name": str,
                    "quantity": Decimal | None,
                    "unit_price": Decimal | None,
                    "total_amount": Decimal | None,
                }
            ]
        }

    Universal postprocessing pipeline:

        DATE fallback
        ITEM_NAME recovery
        ITEM_PRICE fallback
        MERCHANT resolution
        TOTAL resolution
        LINE ITEM resolution

    No store-specific rules.
    """

    MONEY_PATTERN = re.compile(
        r"""
        ^\s*
        [€$£]?
        -?
        (?P<amount>\d{1,9}[.,]\d{2,3})
        [€$£]?
        \s*$
        """,
        re.VERBOSE,
    )

    CURRENCY_SYMBOLS = {
        "€": "EUR",
        "$": "USD",
        "£": "GBP",
    }

    CURRENCY_CODES = {
        "EUR",
        "USD",
        "GBP",
    }

    def __init__(
        self,
        item_row_tolerance: float = 0.50,
        item_price_vertical_tolerance: float = 0.90,
    ):
        self.item_row_tolerance = (
            item_row_tolerance
        )

        self.item_price_vertical_tolerance = (
            item_price_vertical_tolerance
        )

        self.date_fallback = (
            DateFallback()
        )

        self.item_row_recovery = (
            ItemRowRecovery()
        )

        self.item_price_fallback = (
            ItemPriceFallback()
        )

        self.merchant_resolver = (
            MerchantResolver()
        )

        self.total_resolver = (
            TotalResolver()
        )

        self.line_item_resolver = (
            LineItemResolver()
        )

    # =========================================================
    # PUBLIC
    # =========================================================

    def assemble(
        self,
        predictions: list[dict],
        ocr_words: list[dict],
    ) -> dict:

        working_predictions = [
            dict(item)
            for item in predictions
        ]

        # -----------------------------------------------------
        # 1. DATE fallback
        # -----------------------------------------------------

        working_predictions = (
            self.date_fallback.apply(
                predictions=working_predictions,
                ocr_words=ocr_words,
            )
        )

        # -----------------------------------------------------
        # 2. Recover missed ITEM_NAME rows
        # -----------------------------------------------------

        working_predictions = (
            self.item_row_recovery.apply(
                predictions=working_predictions,
                ocr_words=ocr_words,
            )
        )

        # -----------------------------------------------------
        # 3. Recover missed ITEM_PRICE values
        # -----------------------------------------------------

        working_predictions = (
            self.item_price_fallback.apply(
                predictions=working_predictions,
                ocr_words=ocr_words,
            )
        )

        # -----------------------------------------------------
        # 4. Resolve merchant
        # -----------------------------------------------------

        merchant_result = (
            self.merchant_resolver.resolve(
                working_predictions
            )
        )

        merchant = None

        if merchant_result is not None:
            merchant = merchant_result.get(
                "merchant"
            )

        # -----------------------------------------------------
        # 5. Resolve date
        # -----------------------------------------------------

        receipt_date = (
            self._resolve_date(
                working_predictions
            )
        )

        # -----------------------------------------------------
        # 6. Resolve total
        # -----------------------------------------------------

        total_result = (
            self.total_resolver.resolve(
                working_predictions
            )
        )

        total = None
        currency_code = None

        if total_result is not None:

            total = total_result.get(
                "total"
            )

            currency_code = (
                total_result.get(
                    "currency_code"
                )
            )

        # -----------------------------------------------------
        # 7. Currency fallback
        # -----------------------------------------------------

        if currency_code is None:

            currency_code = (
                self._infer_currency(
                    ocr_words
                )
            )

        # -----------------------------------------------------
        # 8. Assemble line items
        # -----------------------------------------------------

        line_items = (
            self._build_line_items(
                working_predictions
            )
        )

        # -----------------------------------------------------
        # FINAL RESULT
        # -----------------------------------------------------

        return {
            "merchant":
                merchant,

            "date":
                receipt_date,

            "total":
                total,

            "currency_code":
                currency_code,

            "line_items":
                line_items,
        }

    # =========================================================
    # DATE
    # =========================================================

    def _resolve_date(
        self,
        predictions: list[dict],
    ) -> str | None:

        date_candidates = [
            item
            for item in predictions
            if item.get(
                "label"
            ) == "DATE"
        ]

        if not date_candidates:
            return None

        date_candidates.sort(
            key=lambda item:
            -float(
                item.get(
                    "confidence",
                    0.0
                )
            )
        )

        for candidate in date_candidates:

            normalized = (
                candidate.get(
                    "normalized_date"
                )
            )

            if normalized:
                return str(
                    normalized
                )

            text = str(
                candidate.get(
                    "text",
                    ""
                )
            ).strip()

            if not text:
                continue

            normalized = (
                self.date_fallback
                ._parse_date_text(
                    text
                )
            )

            if normalized is not None:
                return normalized

        return None

    # =========================================================
    # LINE ITEMS
    # =========================================================

    def _build_line_items(
        self,
        predictions: list[dict],
    ) -> list[dict]:

        # -----------------------------------------------------
        # ITEM_NAME tokens
        # -----------------------------------------------------

        item_name_tokens = [
            item
            for item in predictions
            if (
                item.get(
                    "label"
                ) == "ITEM_NAME"

                and self._valid_bbox(
                    item.get(
                        "bbox"
                    )
                )

                and str(
                    item.get(
                        "text",
                        ""
                    )
                ).strip()
            )
        ]

        # -----------------------------------------------------
        # ITEM_PRICE tokens
        # -----------------------------------------------------

        item_price_tokens = [
            item
            for item in predictions
            if (
                item.get(
                    "label"
                ) == "ITEM_PRICE"

                and self._valid_bbox(
                    item.get(
                        "bbox"
                    )
                )

                and self._parse_money(
                    str(
                        item.get(
                            "text",
                            ""
                        )
                    )
                ) is not None
            )
        ]

        if not item_name_tokens:
            return []

        if not item_price_tokens:
            return []

        # -----------------------------------------------------
        # Group ITEM_NAME tokens into visual rows
        # -----------------------------------------------------

        item_rows = (
            self._group_item_rows(
                item_name_tokens
            )
        )

        used_price_boxes = set()

        line_items = []

        for row in item_rows:

            row = sorted(
                row,
                key=lambda item:
                item["bbox"][0]
            )

            row_bbox = (
                self._merge_bboxes(
                    [
                        item["bbox"]
                        for item in row
                    ]
                )
            )

            if row_bbox is None:
                continue

            # -------------------------------------------------
            # Find ALL price candidates belonging to this row.
            #
            # Important:
            # LineItemResolver needs more than one price when
            # a receipt contains:
            #
            #     quantity
            #     unit_price
            #     line_total
            # -------------------------------------------------

            row_prices = (
                self._find_row_prices(
                    item_row_bbox=row_bbox,
                    prices=item_price_tokens,
                    used_price_boxes=(
                        used_price_boxes
                    ),
                )
            )

            if not row_prices:
                continue

            # -------------------------------------------------
            # Resolve:
            #
            # name
            # quantity
            # unit_price
            # total_amount
            # -------------------------------------------------

            resolved_item = (
                self.line_item_resolver.resolve(
                    row_words=row,
                    price_tokens=row_prices,
                )
            )

            if resolved_item is None:
                continue

            # -------------------------------------------------
            # Mark used prices only AFTER successful resolution.
            # -------------------------------------------------

            for price in row_prices:

                bbox = price.get(
                    "bbox"
                )

                if not self._valid_bbox(
                    bbox
                ):
                    continue

                used_price_boxes.add(
                    tuple(
                        bbox
                    )
                )

            line_items.append(
                resolved_item
            )

        return line_items

    # =========================================================
    # ITEM ROW GROUPING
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

                if self._belongs_to_item_row(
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

    def _belongs_to_item_row(
        self,
        item: dict,
        row: list[dict],
    ) -> bool:

        item_bbox = (
            item["bbox"]
        )

        item_center = (
            self._center_y(
                item_bbox
            )
        )

        row_center = (
            sum(
                self._center_y(
                    row_item[
                        "bbox"
                    ]
                )
                for row_item in row
            )
            / len(row)
        )

        avg_height = (
            sum(
                self._height(
                    row_item[
                        "bbox"
                    ]
                )
                for row_item in row
            )
            / len(row)
        )

        item_height = (
            self._height(
                item_bbox
            )
        )

        reference_height = max(
            1.0,
            avg_height,
            item_height,
        )

        allowed_distance = (
            reference_height
            * self.item_row_tolerance
        )

        return (
            abs(
                item_center
                - row_center
            )
            <= allowed_distance
        )

    # =========================================================
    # ITEM ↔ PRICE LINKING
    # =========================================================

    def _find_row_prices(
        self,
        item_row_bbox,
        prices: list[dict],
        used_price_boxes: set,
    ) -> list[dict]:
        """
        Find all ITEM_PRICE tokens that visually belong
        to the current item row.

        They are returned left-to-right.

        This allows LineItemResolver to distinguish:

            unit_price
            total_amount
        """

        item_center_y = (
            self._center_y(
                item_row_bbox
            )
        )

        item_height = (
            self._height(
                item_row_bbox
            )
        )

        item_left = (
            item_row_bbox[0]
        )

        candidates = []

        for price in prices:

            price_bbox = (
                price.get(
                    "bbox"
                )
            )

            if not self._valid_bbox(
                price_bbox
            ):
                continue

            price_key = tuple(
                price_bbox
            )

            if (
                price_key
                in used_price_boxes
            ):
                continue

            price_center_y = (
                self._center_y(
                    price_bbox
                )
            )

            price_height = (
                self._height(
                    price_bbox
                )
            )

            reference_height = max(
                1.0,
                item_height,
                price_height,
            )

            vertical_distance = abs(
                item_center_y
                - price_center_y
            )

            max_vertical_distance = (
                reference_height
                * self.item_price_vertical_tolerance
            )

            if (
                vertical_distance
                > max_vertical_distance
            ):
                continue

            # Ignore prices that are clearly far to the
            # left of the current item description.
            if (
                price_bbox[2]
                < item_left - 20
            ):
                continue

            candidates.append(
                price
            )

        candidates.sort(
            key=lambda item:
            item["bbox"][0]
        )

        return candidates

    # =========================================================
    # CURRENCY
    # =========================================================

    def _infer_currency(
        self,
        ocr_words: list[dict],
    ) -> str | None:
        """
        Infer currency only when OCR gives
        an unambiguous clue.

        Examples:

            €   -> EUR
            EUR -> EUR

            $   -> USD
            USD -> USD

            £   -> GBP
            GBP -> GBP

        If nothing reliable is present,
        return None.
        """

        found = set()

        for word in ocr_words:

            text = str(
                word.get(
                    "text",
                    ""
                )
            ).strip()

            if not text:
                continue

            upper = (
                text.upper()
            )

            # ---------------------------------------------
            # Currency symbols
            # ---------------------------------------------

            for symbol, code in (
                self.CURRENCY_SYMBOLS.items()
            ):

                if symbol in text:

                    found.add(
                        code
                    )

            # ---------------------------------------------
            # Currency codes
            # ---------------------------------------------

            cleaned = (
                upper
                .strip()
                .strip(
                    ".,:;()[]{}"
                )
            )

            if (
                cleaned
                in self.CURRENCY_CODES
            ):

                found.add(
                    cleaned
                )

        # Only return currency when exactly
        # one candidate is present.
        if len(found) == 1:

            return next(
                iter(
                    found
                )
            )

        return None

    # =========================================================
    # MONEY
    # =========================================================

    def _parse_money(
        self,
        text: str,
    ) -> Decimal | None:

        if not text:
            return None

        cleaned = (
            text
            .strip()
            .replace(
                " ",
                ""
            )
        )

        match = (
            self.MONEY_PATTERN.fullmatch(
                cleaned
            )
        )

        if match is None:
            return None

        amount_text = (
            match.group(
                "amount"
            )
            .replace(
                ",",
                "."
            )
        )

        try:

            amount = Decimal(
                amount_text
            )

        except InvalidOperation:
            return None

        if cleaned.startswith(
            "-"
        ):
            amount = -amount

        return amount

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
    ) -> float:

        return (
            bbox[1]
            + bbox[3]
        ) / 2.0

    @staticmethod
    def _height(
        bbox,
    ) -> float:

        return max(
            1.0,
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
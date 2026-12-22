import re

from decimal import Decimal, InvalidOperation

from app.postprocessing.date_fallback import DateFallback
from app.postprocessing.item_row_recovery import ItemRowRecovery
from app.postprocessing.item_price_fallback import ItemPriceFallback
from app.postprocessing.merchant_resolver import MerchantResolver
from app.postprocessing.total_resolver import TotalResolver
from app.postprocessing.line_item_resolver import LineItemResolver
from app.postprocessing.receipt_header_resolver import ReceiptHeaderResolver
from app.postprocessing.receipt_items_resolver import ReceiptItemsResolver

from app.postprocessing.receipt_partial_items_resolver import (
    ReceiptPartialItemsResolver,
)


class ReceiptAssembler:
    """
    Build structured receipt data from OCR
    and semantic predictions.

    Postprocessing pipeline:

        1. DATE fallback
        2. ITEM_NAME recovery
        3. ITEM_PRICE fallback
        4. MERCHANT resolution
        5. DATE resolution
        6. TOTAL resolution
        7. Currency fallback
        8. Semantic LINE ITEM resolution
        9. Receipt header recovery
        10. Strict receipt line item recovery
        11. Partial receipt line item recovery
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

        self.item_row_tolerance = item_row_tolerance

        self.item_price_vertical_tolerance = (
            item_price_vertical_tolerance
        )

        self.date_fallback = DateFallback()

        self.item_row_recovery = ItemRowRecovery()

        self.item_price_fallback = ItemPriceFallback()

        self.merchant_resolver = MerchantResolver()

        self.total_resolver = TotalResolver()

        self.line_item_resolver = LineItemResolver()

        self.receipt_items_resolver = ReceiptItemsResolver()

        self.partial_items_resolver = (
            ReceiptPartialItemsResolver()
        )

    # =====================================================
    # PUBLIC
    # =====================================================

    def assemble(
        self,
        predictions: list[dict],
        ocr_words: list[dict],
    ) -> dict:

        working_predictions = [
            dict(item)
            for item in predictions
        ]

        # -------------------------------------------------
        # 1. DATE fallback
        # -------------------------------------------------

        working_predictions = self.date_fallback.apply(
            predictions=working_predictions,
            ocr_words=ocr_words,
        )

        # -------------------------------------------------
        # 2. Recover missed ITEM_NAME rows
        # -------------------------------------------------

        working_predictions = self.item_row_recovery.apply(
            predictions=working_predictions,
            ocr_words=ocr_words,
        )

        # -------------------------------------------------
        # 3. Recover missed ITEM_PRICE values
        # -------------------------------------------------

        working_predictions = self.item_price_fallback.apply(
            predictions=working_predictions,
            ocr_words=ocr_words,
        )

        # -------------------------------------------------
        # 4. Resolve merchant
        # -------------------------------------------------

        merchant_result = self.merchant_resolver.resolve(
            working_predictions
        )

        merchant = None

        if merchant_result is not None:

            merchant = merchant_result.get(
                "merchant"
            )

        # -------------------------------------------------
        # 5. Resolve date
        # -------------------------------------------------

        receipt_date = self._resolve_date(
            working_predictions
        )

        # -------------------------------------------------
        # 6. Resolve total
        # -------------------------------------------------

        total_result = self.total_resolver.resolve(
            working_predictions
        )

        total = None

        currency_code = None

        if total_result is not None:

            total = total_result.get(
                "total"
            )

            currency_code = total_result.get(
                "currency_code"
            )

        # -------------------------------------------------
        # 7. Currency fallback
        # -------------------------------------------------

        if currency_code is None:

            currency_code = self._infer_currency(
                ocr_words
            )

        # -------------------------------------------------
        # 8. Assemble semantic line items
        # -------------------------------------------------

        line_items = self._build_line_items(
            working_predictions
        )

        # -------------------------------------------------
        # 9. Receipt header recovery
        # -------------------------------------------------

        header = ReceiptHeaderResolver().resolve(
            words=ocr_words,
            receipt_date=receipt_date,
        )

        if header["merchant"] is not None:

            merchant = header["merchant"]

        if header["total"] is not None:

            total = header["total"]

        if (
            currency_code is None

            and header["currency_code"] is not None
        ):

            currency_code = header["currency_code"]

        # -------------------------------------------------
        # 10. Strict receipt line item recovery
        # -------------------------------------------------

        recovered_items = (
            self.receipt_items_resolver.resolve(
                words=ocr_words,

                total=total,

                currency=currency_code,
            )
        )

        if recovered_items is not None:

            # A fully validated item list has
            # the highest priority.

            line_items = recovered_items

        else:

            # ---------------------------------------------
            # 11. Partial receipt line item recovery
            # ---------------------------------------------

            partial_items = (
                self.partial_items_resolver.resolve(
                    words=ocr_words,

                    total=total,

                    currency=currency_code,
                )
            )

            if partial_items is not None:

                # Supported receipt layout.
                # Preserve independently recovered items.
                #
                # An empty list means no reliable items
                # were found for this supported layout.

                line_items = partial_items

            else:

                # Unsupported receipt layout.
                # Keep the semantic fallback, but
                # filter service and metadata rows.

                line_items = [
                    item

                    for item in line_items

                    if self.partial_items_resolver
                    .is_product_name(item["name"])
                ]

        # -------------------------------------------------
        # FINAL RESULT
        # -------------------------------------------------

        return {
            "merchant": merchant,

            "date": receipt_date,

            "total": total,

            "currency_code": currency_code,

            "line_items": line_items,
        }

    # =====================================================
    # DATE
    # =====================================================

    def _resolve_date(
        self,
        predictions: list[dict],
    ) -> str | None:

        date_candidates = [
            item

            for item in predictions

            if item.get("label") == "DATE"
        ]

        if not date_candidates:

            return None

        date_candidates.sort(
            key=lambda item: -float(
                item.get("confidence", 0.0)
            )
        )

        for candidate in date_candidates:

            normalized = candidate.get(
                "normalized_date"
            )

            if normalized:

                return str(normalized)

            text = str(
                candidate.get("text", "")
            ).strip()

            if not text:

                continue

            normalized = (
                self.date_fallback._parse_date_text(
                    text
                )
            )

            if normalized is not None:

                return normalized

        return None

    # =====================================================
    # SEMANTIC LINE ITEMS
    # =====================================================

    def _build_line_items(
        self,
        predictions: list[dict],
    ) -> list[dict]:

        item_name_tokens = [
            item

            for item in predictions

            if (
                item.get("label") == "ITEM_NAME"

                and self._valid_bbox(
                    item.get("bbox")
                )

                and str(
                    item.get("text", "")
                ).strip()
            )
        ]

        item_price_tokens = [
            item

            for item in predictions

            if (
                item.get("label") == "ITEM_PRICE"

                and self._valid_bbox(
                    item.get("bbox")
                )

                and self._parse_money(
                    str(item.get("text", ""))
                ) is not None
            )
        ]

        if not item_name_tokens:

            return []

        if not item_price_tokens:

            return []

        item_rows = self._group_item_rows(
            item_name_tokens
        )

        used_price_boxes = set()

        line_items = []

        for row in item_rows:

            row = sorted(
                row,
                key=lambda item: item["bbox"][0],
            )

            row_bbox = self._merge_bboxes(
                [
                    item["bbox"]
                    for item in row
                ]
            )

            if row_bbox is None:

                continue

            row_prices = self._find_row_prices(
                item_row_bbox=row_bbox,

                prices=item_price_tokens,

                used_price_boxes=used_price_boxes,
            )

            if not row_prices:

                continue

            resolved_item = (
                self.line_item_resolver.resolve(
                    row_words=row,

                    price_tokens=row_prices,
                )
            )

            if resolved_item is None:

                continue

            for price in row_prices:

                bbox = price.get("bbox")

                if not self._valid_bbox(bbox):

                    continue

                used_price_boxes.add(
                    tuple(bbox)
                )

            line_items.append(
                resolved_item
            )

        return line_items

    # =====================================================
    # ITEM ROW GROUPING
    # =====================================================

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
            ),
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

                rows.append([item])

            else:

                matched_row.append(item)

        for row in rows:

            row.sort(
                key=lambda item: item["bbox"][0]
            )

        return rows

    def _belongs_to_item_row(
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

        allowed_distance = (
            reference_height

            * self.item_row_tolerance
        )

        return (
            abs(item_center - row_center)

            <= allowed_distance
        )

    # =====================================================
    # ITEM PRICE MATCHING
    # =====================================================

    def _find_row_prices(
        self,
        item_row_bbox,
        prices: list[dict],
        used_price_boxes: set,
    ) -> list[dict]:

        """
        Find ITEM_PRICE predictions that visually
        belong to the current item row.
        """

        item_center_y = self._center_y(
            item_row_bbox
        )

        item_height = self._height(
            item_row_bbox
        )

        item_left = item_row_bbox[0]

        candidates = []

        for price in prices:

            price_bbox = price.get("bbox")

            if not self._valid_bbox(
                price_bbox
            ):

                continue

            price_key = tuple(
                price_bbox
            )

            if price_key in used_price_boxes:

                continue

            price_center_y = self._center_y(
                price_bbox
            )

            price_height = self._height(
                price_bbox
            )

            reference_height = max(
                1.0,
                item_height,
                price_height,
            )

            vertical_distance = abs(
                item_center_y - price_center_y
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

            if price_bbox[2] < item_left - 20:

                continue

            candidates.append(price)

        candidates.sort(
            key=lambda item: item["bbox"][0]
        )

        return candidates

    # =====================================================
    # CURRENCY
    # =====================================================

    def _infer_currency(
        self,
        ocr_words: list[dict],
    ) -> str | None:

        """
        Infer currency from explicit OCR currency
        symbols and currency codes.
        """

        found = set()

        for word in ocr_words:

            text = str(
                word.get("text", "")
            ).strip()

            if not text:

                continue

            upper = text.upper()

            for symbol, code in (
                self.CURRENCY_SYMBOLS.items()
            ):

                if symbol in text:

                    found.add(code)

            cleaned = upper.strip().strip(
                ".,:;()[]{}\""
            )

            if cleaned in self.CURRENCY_CODES:

                found.add(cleaned)

        if len(found) == 1:

            return next(iter(found))

        return None

    # =====================================================
    # MONEY PARSING
    # =====================================================

    def _parse_money(
        self,
        text: str,
    ) -> Decimal | None:

        if not text:

            return None

        cleaned = (
            text.strip()
            .replace(" ", "")
        )

        match = self.MONEY_PATTERN.fullmatch(
            cleaned
        )

        if match is None:

            return None

        amount_text = (
            match.group("amount")
            .replace(",", ".")
        )

        try:

            amount = Decimal(
                amount_text
            )

        except InvalidOperation:

            return None

        if cleaned.startswith("-"):

            amount = -amount

        return amount

    # =====================================================
    # GEOMETRY
    # =====================================================

    @staticmethod
    def _valid_bbox(bbox) -> bool:

        if not bbox or len(bbox) != 4:

            return False

        x1, y1, x2, y2 = bbox

        return (
            x2 > x1

            and y2 > y1
        )

    @staticmethod
    def _center_y(bbox) -> float:

        return (
            bbox[1] + bbox[3]
        ) / 2.0

    @staticmethod
    def _height(bbox) -> float:

        return max(
            1.0,

            bbox[3] - bbox[1],
        )

    @staticmethod
    def _merge_bboxes(boxes):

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
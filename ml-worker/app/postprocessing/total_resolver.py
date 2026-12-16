import re
from decimal import Decimal, InvalidOperation


class TotalResolver:
    """
    Resolve semantic TOTAL predictions into one final receipt total.

    Universal strategy:
        1. Take all TOTAL predictions.
        2. Keep only money-like values.
        3. Parse them into Decimal.
        4. Prefer the candidate with the highest semantic confidence.
        5. If confidence is equal, prefer the lower candidate on the page.

    No store-specific rules.
    """

    MONEY_PATTERN = re.compile(
        r"""
        ^\s*
        (?P<currency_before>[€$£])?
        \s*
        (?P<sign>-?)
        (?P<amount>
            \d{1,9}
            (?:[.,]\d{2})
        )
        \s*
        (?P<currency_after>[€$£])?
        \s*$
        """,
        re.VERBOSE,
    )

    CURRENCY_SYMBOLS = {
        "€": "EUR",
        "$": "USD",
        "£": "GBP",
    }

    def __init__(
        self,
        min_confidence: float = 0.50,
    ):
        self.min_confidence = min_confidence

    # =========================================================
    # PUBLIC
    # =========================================================

    def resolve(
        self,
        predictions: list[dict],
    ) -> dict | None:

        candidates = []

        for item in predictions:

            if item.get(
                "label"
            ) != "TOTAL":
                continue

            confidence = float(
                item.get(
                    "confidence",
                    0.0
                )
            )

            if (
                confidence
                < self.min_confidence
            ):
                continue

            text = str(
                item.get(
                    "text",
                    ""
                )
            ).strip()

            if not text:
                continue

            parsed = self._parse_money(
                text
            )

            if parsed is None:
                continue

            amount = parsed[
                "amount"
            ]

            # Receipt total should normally be positive.
            if amount <= 0:
                continue

            bbox = item.get(
                "bbox"
            )

            candidates.append({
                "text":
                    text,

                "amount":
                    amount,

                "currency_code":
                    parsed[
                        "currency_code"
                    ],

                "bbox":
                    bbox,

                "confidence":
                    confidence,

                "source":
                    item.get(
                        "source",
                        "layoutlmv3"
                    ),
            })

        if not candidates:
            return None

        candidates.sort(
            key=lambda candidate: (
                -candidate[
                    "confidence"
                ],

                -self._bbox_bottom(
                    candidate.get(
                        "bbox"
                    )
                ),
            )
        )

        best = candidates[0]

        return {
            "total":
                best[
                    "amount"
                ],

            "text":
                best[
                    "text"
                ],

            "currency_code":
                best[
                    "currency_code"
                ],

            "bbox":
                best[
                    "bbox"
                ],

            "confidence":
                best[
                    "confidence"
                ],

            "source":
                "total_resolver",
        }

    # =========================================================
    # MONEY PARSING
    # =========================================================

    def _parse_money(
        self,
        text: str,
    ) -> dict | None:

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

        match = self.MONEY_PATTERN.fullmatch(
            cleaned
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

        sign = match.group(
            "sign"
        )

        if sign == "-":
            amount = -amount

        currency_symbol = (
            match.group(
                "currency_before"
            )
            or match.group(
                "currency_after"
            )
        )

        currency_code = (
            self.CURRENCY_SYMBOLS.get(
                currency_symbol
            )
            if currency_symbol
            else None
        )

        return {
            "amount":
                amount,

            "currency_code":
                currency_code,
        }

    # =========================================================
    # GEOMETRY
    # =========================================================

    @staticmethod
    def _bbox_bottom(
        bbox,
    ) -> float:

        if (
            not bbox
            or len(bbox) != 4
        ):
            return -1.0

        return float(
            bbox[3]
        )
import re
from decimal import Decimal, InvalidOperation


class LineItemResolver:
    """
    Resolve one visual item row into:

        name
        quantity
        unit_price
        total_amount

    Universal logic:
        - text on the left is usually the item name
        - standalone numeric values may represent quantity
        - money-like values on the right may represent
          unit price and/or line total

    No store-specific rules.
    """

    MONEY_PATTERN = re.compile(
        r"""
        ^\s*
        [€$£]?
        (?P<amount>
            \d{1,9}
            [.,]
            \d{2,3}
        )
        [€$£]?
        \s*$
        """,
        re.VERBOSE,
    )

    QUANTITY_PATTERN = re.compile(
        r"""
        ^\s*
        (?P<quantity>
            \d{1,5}
            (?:[.,]\d{1,3})?
        )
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
            |EA
            |X
        )[.,]?$
        """,
        re.VERBOSE | re.IGNORECASE,
    )

    def resolve(
        self,
        row_words: list[dict],
        price_tokens: list[dict],
    ) -> dict | None:

        if not row_words:
            return None

        words = sorted(
            row_words,
            key=lambda word:
            word["bbox"][0]
        )

        prices = sorted(
            price_tokens,
            key=lambda item:
            item["bbox"][0]
        )

        # -----------------------------------------------------
        # Parse known prices
        # -----------------------------------------------------

        parsed_prices = []

        for item in prices:

            amount = self._parse_money(
                str(
                    item.get(
                        "text",
                        ""
                    )
                )
            )

            if amount is None:
                continue

            parsed_prices.append({
                "amount":
                    amount,

                "bbox":
                    item.get(
                        "bbox"
                    ),

                "text":
                    str(
                        item.get(
                            "text",
                            ""
                        )
                    ).strip(),
            })

        # -----------------------------------------------------
        # Detect possible quantity tokens from item-name row
        # -----------------------------------------------------

        quantity = None
        quantity_indexes = set()

        for index, word in enumerate(
            words
        ):

            text = str(
                word.get(
                    "text",
                    ""
                )
            ).strip()

            parsed_quantity = (
                self._parse_quantity(
                    text
                )
            )

            if parsed_quantity is None:
                continue

            # Quantity is more likely near the right side
            # of the textual item description.
            if index == len(words) - 1:

                quantity = parsed_quantity

                quantity_indexes.add(
                    index
                )

                break

            # Numeric token followed by a measurement unit.
            if (
                index + 1
                < len(words)
            ):

                next_text = str(
                    words[
                        index + 1
                    ].get(
                        "text",
                        ""
                    )
                ).strip()

                if self._is_unit(
                    next_text
                ):

                    quantity = (
                        parsed_quantity
                    )

                    quantity_indexes.add(
                        index
                    )

                    quantity_indexes.add(
                        index + 1
                    )

                    break

        # -----------------------------------------------------
        # Build cleaned item name
        # -----------------------------------------------------

        name_words = []

        for index, word in enumerate(
            words
        ):

            if index in quantity_indexes:
                continue

            text = str(
                word.get(
                    "text",
                    ""
                )
            ).strip()

            if not text:
                continue

            # A standalone money value should not become
            # part of the item name.
            if self._parse_money(
                text
            ) is not None:
                continue

            name_words.append(
                text
            )

        name = " ".join(
            name_words
        ).strip()

        if not name:
            return None

        # -----------------------------------------------------
        # Resolve price semantics
        # -----------------------------------------------------

        unit_price = None
        total_amount = None

        if len(parsed_prices) >= 2:

            # Universal assumption:
            # right-most monetary value is line total,
            # previous monetary value is unit price.
            total_amount = (
                parsed_prices[-1][
                    "amount"
                ]
            )

            unit_price = (
                parsed_prices[-2][
                    "amount"
                ]
            )

        elif len(parsed_prices) == 1:

            price = (
                parsed_prices[0][
                    "amount"
                ]
            )

            # If quantity is known and > 1, one price alone
            # is more safely treated as line total.
            total_amount = price

            # Do not invent unit_price unless it can be
            # derived exactly enough.
            if (
                quantity is not None
                and quantity > 0
            ):

                try:

                    derived = (
                        total_amount
                        / quantity
                    )

                    # Only keep a derived price if it rounds
                    # cleanly to a normal currency precision.
                    rounded = derived.quantize(
                        Decimal(
                            "0.01"
                        )
                    )

                    difference = abs(
                        derived
                        - rounded
                    )

                    if (
                        difference
                        <= Decimal(
                            "0.005"
                        )
                    ):
                        unit_price = rounded

                except (
                    InvalidOperation,
                    ZeroDivisionError,
                ):
                    pass

        return {
            "name":
                name,

            "quantity":
                quantity,

            "unit_price":
                unit_price,

            "total_amount":
                total_amount,
        }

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

            return Decimal(
                amount_text
            )

        except InvalidOperation:
            return None

    # =========================================================
    # QUANTITY
    # =========================================================

    def _parse_quantity(
        self,
        text: str,
    ) -> Decimal | None:

        if not text:
            return None

        cleaned = (
            text
            .strip()
            .strip(
                ":;,()[]{}"
            )
        )

        # Do not interpret money-like values as quantity.
        if self._parse_money(
            cleaned
        ) is not None:
            return None

        match = (
            self.QUANTITY_PATTERN.fullmatch(
                cleaned
            )
        )

        if match is None:
            return None

        value = (
            match.group(
                "quantity"
            )
            .replace(
                ",",
                "."
            )
        )

        try:

            quantity = Decimal(
                value
            )

        except InvalidOperation:
            return None

        if quantity <= 0:
            return None

        return quantity

    # =========================================================
    # UNIT
    # =========================================================

    def _is_unit(
        self,
        text: str,
    ) -> bool:

        if not text:
            return False

        cleaned = (
            text
            .strip()
            .strip(
                ":;()[]{}"
            )
        )

        return bool(
            self.UNIT_PATTERN.fullmatch(
                cleaned
            )
        )
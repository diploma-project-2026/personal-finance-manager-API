import re

from collections import Counter
from decimal import Decimal, ROUND_HALF_UP

from app.postprocessing.receipt_header_resolver import (
    ReceiptHeaderResolver,
)


class ReceiptPartialItemsResolver:
    """
    Recover independently supported product rows
    without claiming a complete receipt.
    """

    CENT = Decimal("0.01")

    MONEY = r"\d{1,9}[.,]\d{2}"

    TAXED = re.compile(
        r"^(.*?)\s*(-?"
        + MONEY
        + r")\s*/?\s*([AB])$",
        re.I,
    )

    CODE = re.compile(
        r"^(\d{5,})\s+"
    )

    VAT = re.compile(
        r"\bLT(?:\d{9}|\d{12})\b",
        re.I,
    )

    FOOTER = re.compile(
        r"^(?:"
        r"tarpine suma|"
        r"moketi|"
        r"mokejimas|"
        r"moketa|"
        r"p[vu]m\b|"
        r"a\s*=|"
        r"suteiktos naudos|"
        r"uzdirbti\b|"
        r"su kortele\b|"
        r"is viso\b|"
        r"apvalinimo suma|"
        r"prekiautojo id|"
        r"pardavimas|"
        r"banko kvito|"
        r"data\s+\d|"
        r"subtotal\b|"
        r"grand total\b|"
        r"total\b|"
        r"amount due\b"
        r")"
    )

    DISCOUNT = re.compile(
        r"^(?:nuolaid\w*|nukainojimas|discount)\b"
    )

    CORRECTION = re.compile(
        r"\b(?:taisymas|storno|void|refund|grazinimas)\b"
    )

    META = re.compile(
        r"^(?:\d|[-+])[^a-z]*$|"
        r"^(?:\d+[.,]\d+\s*(?:/\s*)?x\b)",
        re.I,
    )

    PIECES = re.compile(
        r"^("
        + MONEY
        + r")\s*/?\s*[x×]\s*(\d{1,3})"
        r"(?:[.,]0{1,3})?\s*(?:vnt|unt|pcs)\.?$",
        re.I,
    )

    WEIGHT = re.compile(
        r"^(\d+[.,]\d{1,3})"
        r"\s*(kg|g)\s*[x×]\s*("
        + MONEY
        + r")\s*eur/(kg|g)$",
        re.I,
    )

    UNIT_TABLE = re.compile(
        r"\b(?:qty|quantity)\s+unit\s+price\b"
    )

    TABLE_ROW = re.compile(
        r"^(.+?)\s+(\d{1,3})"
        r"\s+(?:[$€£]\s*)?("
        + MONEY
        + r")$"
    )

    SUBTOTAL = re.compile(
        r"^subtotal\s*[:=]?\s*(?:[$€£]\s*)?("
        + MONEY
        + r")$",
        re.I,
    )

    # =====================================================
    # NUMBER PARSING
    # =====================================================

    @staticmethod
    def number(text):

        return Decimal(
            text.replace(",", ".")
        )

    # =====================================================
    # PRODUCT NAME VALIDATION
    # =====================================================

    @classmethod
    def is_product_name(cls, name):

        clean = (
            ReceiptHeaderResolver
            .normalize(name)
            .strip(" :;.,*-+")
        )

        return bool(
            re.search(r"[a-z]{2,}", clean)

            and not cls.FOOTER.match(clean)

            and not cls.DISCOUNT.match(clean)

            and not cls.CORRECTION.search(clean)

            and not cls.META.match(clean)

            and not re.match(
                r"^(?:rinkinys|kvitas|kvito nr|"
                r"uzstatas\s*\()\b",
                clean,
            )
        )

    # =====================================================
    # PUBLIC RESOLVER
    # =====================================================

    def resolve(self, words, total, currency):

        """
        None:
            Unsupported layout.
            Semantic fallback may still be used.

        []:
            Supported layout, but no safe items found.

        list:
            Independently recovered line items.
        """

        rows = ReceiptHeaderResolver.rows(words)

        normalize = ReceiptHeaderResolver.normalize

        # Detect explicit quantity and unit-price table.

        table = next(
            (
                i
                for i, row in enumerate(rows)
                if self.UNIT_TABLE.search(
                    normalize(row)
                )
            ),
            None,
        )

        if table is not None:

            return self._unit_table(
                rows[table + 1:],
                total,
            )

        # Detect Lithuanian receipt product section.

        start = next(
            (
                i
                for i, row in enumerate(rows[:12])
                if self.VAT.search(row)
            ),
            None,
        )

        if (
            start is None
            or currency != "EUR"
            or total is None
        ):
            return None

        section = []

        for row in rows[start + 1:]:

            if self.FOOTER.match(
                normalize(row).strip()
            ):
                break

            section.append(row)

        return self._taxed_rows(
            section,
            total,
        )

    # =====================================================
    # EXPLICIT QUANTITY / UNIT PRICE TABLE
    # =====================================================

    def _unit_table(self, rows, total):

        items = []
        subtotal = None

        for row in rows:

            match = self.SUBTOTAL.fullmatch(
                row.strip()
            )

            if match:

                subtotal = self.number(match[1])

                break

            if self.FOOTER.match(
                ReceiptHeaderResolver
                .normalize(row)
                .strip()
            ):
                break

            # Append a parenthesized product description.

            if (
                re.fullmatch(
                    r"\([^()]+\)",
                    row.strip(),
                )
                and items
            ):

                items[-1]["name"] += (
                    " " + row.strip()
                )

                continue

            match = self.TABLE_ROW.fullmatch(
                row.strip()
            )

            if (
                not match
                or not self.is_product_name(match[1])
            ):
                continue

            qty = Decimal(match[2])

            unit = self.number(match[3])

            if qty > 0 and unit > 0:

                items.append({
                    "name": match[1],

                    "quantity": qty,

                    "unit_price": unit,

                    "total_amount": qty * unit,
                })

        # If the subtotal does not match the calculated
        # line totals, price semantics are ambiguous.
        #
        # Quantity-one rows remain unambiguous because
        # unit price and line total are identical.

        if (
            subtotal is None
            or sum(
                (
                    i["total_amount"]
                    for i in items
                ),
                Decimal(0),
            ) != subtotal
        ):

            items = [
                i
                for i in items
                if i["quantity"] == 1
            ]

        if (
            total is not None
            and sum(
                (
                    i["total_amount"]
                    for i in items
                ),
                Decimal(0),
            ) > total
        ):

            return []

        return items

    # =====================================================
    # LITHUANIAN TAXED PRODUCT ROWS
    # =====================================================

    def _taxed_rows(self, rows, total):

        normalize = ReceiptHeaderResolver.normalize

        # Detect repeated product codes.

        codes = Counter(
            m[1]
            for r in rows
            if (m := self.CODE.match(r))
        )

        # Detect amounts associated with corrections
        # or cancelled products.

        correction_values = set()

        for row in rows:

            if self.CORRECTION.search(
                normalize(row)
            ):

                match = self.TAXED.fullmatch(
                    row.strip()
                )

                if (
                    match
                    and self.number(match[2]) < 0
                ):

                    correction_values.add(
                        abs(self.number(match[2]))
                    )

        items = []

        pending = None

        last_accepted = False

        for row in rows:

            row = row.strip()

            normalized = normalize(row)

            match = self.TAXED.fullmatch(row)

            # ---------------------------------------------
            # Row without a final taxed amount.
            # ---------------------------------------------

            if not match:

                weight = re.fullmatch(
                    r"("
                    + self.MONEY
                    + r")\s*[x×]\s*"
                    r"(\d+[.,]\d{1,3})\s*(kg|g)",
                    row,
                    re.I,
                )

                # A following weight specification
                # can enrich the prior priced row.

                if (
                    weight
                    and items
                    and last_accepted
                    and not pending
                ):

                    item = items[-1]

                    expected = (
                        self.number(weight[1])
                        * self.number(weight[2])
                    ).quantize(
                        self.CENT,
                        rounding=ROUND_HALF_UP,
                    )

                    if expected == item["total_amount"]:

                        item["name"] += (
                            f" ({weight[2]} "
                            f"{weight[3].lower()})"
                        )

                    continue

                if (
                    self.DISCOUNT.match(normalized)

                    or self.CORRECTION.search(normalized)
                ):

                    pending = None

                    last_accepted = False

                    continue

                last_accepted = False

                name = self.CODE.sub(
                    "",
                    row,
                ).strip()

                pending = (
                    row
                    if self.is_product_name(name)
                    and not re.search(self.MONEY, row)
                    else None
                )

                continue

            left = match[1].strip()

            amount = self.number(match[2])

            label = normalize(left)

            # ---------------------------------------------
            # Ignore correction rows.
            # ---------------------------------------------

            if self.CORRECTION.search(label):

                pending = None

                last_accepted = False

                continue

            # ---------------------------------------------
            # Handle discounts.
            # ---------------------------------------------

            if amount < 0:

                if items and last_accepted:

                    # Bundle discount: avoid guessing
                    # the distribution between products.

                    if label.startswith("rinkinys"):

                        last = items.pop()

                        while (
                            items
                            and items[-1]["name"]
                            == last["name"]
                        ):

                            items.pop()

                    # Adjacent product discount.

                    elif (
                        self.DISCOUNT.match(label)

                        and pending is None

                        and items[-1]["total_amount"]
                        + amount > 0
                    ):

                        item = items[-1]

                        item["total_amount"] += amount

                        self._set_price(item)

                    else:

                        # Ambiguous adjustment.
                        # Exclude affected product.

                        items.pop()

                pending = None

                last_accepted = False

                continue

            if (
                amount <= 0

                or self.DISCOUNT.match(label)
            ):

                pending = None

                last_accepted = False

                continue

            last_accepted = False

            # Treat a single sale line as one accounting
            # position unless an explicit quantity exists.

            qty = Decimal(1)

            weight = self.WEIGHT.fullmatch(left)

            pieces = self.PIECES.fullmatch(left)

            # ---------------------------------------------
            # Weighted or quantity-based product.
            # ---------------------------------------------

            if weight or pieces:

                if not pending:

                    continue

                name = pending

                if weight:

                    value = (
                        self.number(weight[1])

                        * self.number(weight[3])
                    )

                    if (
                        weight[2].lower()
                        != weight[4].lower()

                        or value.quantize(
                            self.CENT,
                            rounding=ROUND_HALF_UP,
                        ) != amount
                    ):

                        pending = None

                        continue

                    name += (
                        f" ({weight[1]} "
                        f"{weight[2].lower()})"
                    )

                else:

                    qty = Decimal(pieces[2])

                    if (
                        qty <= 0

                        or self.number(pieces[1])
                        * qty != amount
                    ):

                        pending = None

                        continue

            else:

                # Do not merge unrelated pending text
                # into an already complete product row.

                name = left

            pending = None

            # ---------------------------------------------
            # Reject potentially cancelled items.
            # ---------------------------------------------

            code = self.CODE.match(name)

            if (
                amount in correction_values

                or (
                    correction_values

                    and code

                    and codes[code[1]] > 1
                )
            ):

                continue

            name = self.CODE.sub(
                "",
                name,
            ).strip()

            if not self.is_product_name(name):

                continue

            item = {
                "name": name,

                "quantity": qty,

                "total_amount": amount,
            }

            self._set_price(item)

            items.append(item)

            last_accepted = True

        # A partial product list must not exceed the
        # final receipt amount.

        if sum(
            (
                i["total_amount"]
                for i in items
            ),
            Decimal(0),
        ) > total:

            return []

        return items

    # =====================================================
    # UNIT PRICE CALCULATION
    # =====================================================

    def _set_price(self, item):

        quantity = item["quantity"]

        unit = (
            item["total_amount"] / quantity
        ).quantize(
            self.CENT,
            rounding=ROUND_HALF_UP,
        )

        if (
            unit * quantity
            != item["total_amount"]
        ):

            # Preserve the original count in the product
            # name when the net amount cannot be divided
            # exactly into individual prices in cents.

            item["name"] += (
                f" ({quantity} vnt.)"
            )

            item["quantity"] = Decimal(1)

            unit = item["total_amount"]

        item["unit_price"] = unit
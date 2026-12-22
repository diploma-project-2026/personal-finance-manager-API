import re

from decimal import Decimal, ROUND_HALF_UP

from app.postprocessing.receipt_header_resolver import (
    ReceiptHeaderResolver,
)


class ReceiptItemsResolver:
    """
    Recover receipt line items from raw OCR rows.
    """

    CENT = Decimal("0.01")

    AMOUNT = re.compile(
        r"(?<![\w.,])"
        r"(?P<value>-?\d+[.,]\s*\d{2})"
        r"\s*(?P<tax>[AB])?\s*$",
        re.I,
    )

    WEIGHT = re.compile(
        r"^(\d+[.,]\d{1,3})"
        r"\s*(kg|g)"
        r"\s*[x×]\s*"
        r"(\d+[.,]\d{2})"
        r"\s*eur/(kg|g)$",
        re.I,
    )

    PIECES = re.compile(
        r"^(\d+[.,]\d{2})"
        r"\s*[x×]\s*"
        r"(\d{1,3})"
        r"\s*(?:vnt|unt|pcs)\.?$",
        re.I,
    )

    STOP = re.compile(
        r"^(?:"
        r"tarpine suma|"
        r"moketi|"
        r"mokejimas\b|"
        r"p[vu]m\b|"
        r"a\s*=|"
        r"suteiktos naudos|"
        r"uzdirbti\b|"
        r"su kortele\b|"
        r"is viso\b|"
        r"apvalinimo suma"
        r")"
    )

    @staticmethod
    def number(text):

        return Decimal(
            text.replace(" ", "")
            .replace(",", ".")
        )

    def resolve(self, words, total, currency):

        if currency != "EUR" or total is None:
            return None

        rows = ReceiptHeaderResolver.rows(words)
        normalize = ReceiptHeaderResolver.normalize

        # Find Lithuanian receipt header
        start = next(
            (
                i + 1
                for i, row in enumerate(rows[:10])
                if re.search(
                    r"\bLT(?:\d{9}|\d{12})\b",
                    row,
                    re.I,
                )
            ),
            None,
        )

        if start is None:
            return None

        items = []
        pending = []
        pending_tax = False

        # Parse product rows
        for row in rows[start:]:

            row = row.strip()
            normalized = normalize(row)

            if not row or re.fullmatch(r"[-=#\s]+", row):
                continue

            if (
                re.match(
                    r"^(kvitas|kvito nr)\b",
                    normalized,
                )
                and not items
                and not pending
            ):
                continue

            # Stop before payment and receipt summary.
            if self.STOP.match(normalized):

                if (
                    pending
                    and not pending_tax
                    and sum(
                        (
                            i["total_amount"]
                            for i in items
                        ),
                        Decimal("0"),
                    ) == total
                ):
                    pending = []

                break

            amount_match = self.AMOUNT.search(row)

            # Multiline product description
            if not amount_match:

                if len(pending) >= 3:
                    return None

                if re.search(r"\s[AB]$", row):
                    pending_tax = True
                    row = row[:-2].strip()

                pending.append(row)
                continue

            amount = self.number(
                amount_match.group("value")
            )

            name = row[:amount_match.start()].strip()

            normalized_name = normalize(name)

            # Apply product discounts
            if re.match(
                r"^(nuolaida|nukainojimas)\b",
                normalized_name,
            ):

                if amount >= 0:
                    break

                if (
                    not items
                    or pending
                    or not amount_match.group("tax")
                ):
                    return None

                item = items[-1]
                item["total_amount"] += amount

                if item["total_amount"] <= 0:
                    return None

                continue

            # Validate product amount
            if (
                amount <= 0
                or not (
                    amount_match.group("tax")
                    or pending_tax
                )
            ):
                return None

            qty = Decimal("1")

            weight = self.WEIGHT.fullmatch(name)
            pieces = self.PIECES.fullmatch(name)

            # Weighted products
            if weight:

                if (
                    not pending
                    or weight[2].lower()
                    != weight[4].lower()
                ):
                    return None

                expected = (
                    self.number(weight[1])
                    * self.number(weight[3])
                )

                if expected.quantize(
                    self.CENT,
                    rounding=ROUND_HALF_UP,
                ) != amount:
                    return None

                name = (
                    " ".join(pending)
                    + " ("
                    + weight[1]
                    + " "
                    + weight[2]
                    + ")"
                )

            # Quantity-based products
            elif pieces:

                if not pending:
                    return None

                qty = Decimal(pieces[2])

                if (
                    qty <= 0
                    or self.number(pieces[1]) * qty != amount
                ):
                    return None

                name = " ".join(pending)

            else:

                name = " ".join(
                    pending + [name]
                )

            # Remove leading product codes
            name = re.sub(
                r"^\d{5,}\s+",
                "",
                name,
            ).strip()

            if not name or not any(
                c.isalpha() for c in name
            ):
                return None

            items.append({
                "name": name,
                "quantity": qty,
                "total_amount": amount,
            })

            pending = []
            pending_tax = False

        if pending or not items:
            return None

        # Validate item totals against receipt total
        items_sum = sum(
            (
                item["total_amount"]
                for item in items
            ),
            Decimal("0"),
        )

        rounding = None

        for row in rows:

            match = re.fullmatch(
                r"apvalinimo suma\s+"
                r"(-?\d+[.,]\s*\d{2})",
                normalize(row),
            )

            if match:
                rounding = self.number(match[1])
                break

        if (
            items_sum != total
            and not (
                rounding is not None
                and abs(rounding) <= Decimal("0.02")
                and items_sum + rounding == total
            )
        ):
            return None

        # Calculate final unit prices
        for item in items:

            unit = (
                item["total_amount"]
                / item["quantity"]
            ).quantize(
                self.CENT,
                rounding=ROUND_HALF_UP,
            )

            # Preserve exact total for discounted products.
            if (
                unit * item["quantity"]
                != item["total_amount"]
            ):

                item["name"] += (
                    f" ({item['quantity']} vnt.)"
                )

                item["quantity"] = Decimal("1")

                unit = item["total_amount"]

            item["unit_price"] = unit

        return items
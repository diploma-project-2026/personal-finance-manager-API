import re
import unicodedata
from datetime import date
from decimal import Decimal
from statistics import median


class ReceiptHeaderResolver:
    """Recover receipt fields from visual OCR rows, independently of labels."""

    TOTAL_ROW = re.compile(
        r"^(?P<label>moketi suapvalinus|moketi|amount payable|"
        r"total amount due|total amount|receipt total|grand total|"
        r"amount due|total|is viso)\b\s*(?:\(banko korteles\))?\s*[:=]?\s*"
        r"(?:eur|usd|gbp|[€$£])?\s*\*?\s*"
        r"(?P<amount>\d{1,9}[.,]\s*\d{2})"
        r"\s*(?:eur|usd|gbp|[€$£])?\s*$",
        re.IGNORECASE,
    )

    PRIORITY = {
        "moketi suapvalinus": 3,
        "amount payable": 2,
        "amount due": 2,
        "total amount due": 2,
        "moketi": 2,
    }

    CURRENCY = re.compile(
        r"\b(EUR|USD|GBP|PLN|LTL|CHF|SEK|NOK|DKK|CAD|AUD|JPY)\b"
        r"\s*\d+[.,]\s*\d{2}|"
        r"\d+[.,]\s*\d{2}\s*"
        r"\b(EUR|USD|GBP|PLN|LTL|CHF|SEK|NOK|DKK|CAD|AUD|JPY)\b",
        re.IGNORECASE,
    )

    @staticmethod
    def normalize(text):
        return "".join(
            c for c in unicodedata.normalize("NFKD", text.lower())
            if not unicodedata.combining(c)
        )

    @staticmethod
    def rows(words):
        valid = [
            w for w in words
            if w.get("text") and len(w.get("bbox") or []) == 4
            and w["bbox"][3] > w["bbox"][1]
        ]

        if not valid:
            return []

        def cx(w):
            return (w["bbox"][0] + w["bbox"][2]) / 2

        def cy(w):
            return (w["bbox"][1] + w["bbox"][3]) / 2

        def wh(w):
            return w["bbox"][3] - w["bbox"][1]

        height = median(wh(w) for w in valid)
        slopes = []

        for left in valid:
            for right in valid:
                dx = cx(right) - cx(left)
                dy = cy(right) - cy(left)

                gap = right["bbox"][0] - left["bbox"][2]

                if (
                    1.5 * height < dx < 6 * height
                    and abs(dy) < 0.5 * height
                    and 0 <= gap < 1.5 * height
                    and 0.65 < wh(left) / wh(right) < 1.6
                ):
                    slopes.append(dy / dx)

        slope = median(slopes) if len(slopes) >= 5 else 0.0

        def aligned_y(w):
            return cy(w) - slope * cx(w)

        groups = []

        for word in sorted(valid, key=aligned_y):
            if (
                groups
                and abs(
                    aligned_y(word)
                    - median(map(aligned_y, groups[-1]))
                ) <= height * 0.45
            ):
                groups[-1].append(word)
            else:
                groups.append([word])

        return [
            " ".join(
                w["text"]
                for w in sorted(g, key=lambda w: w["bbox"][0])
            )
            for g in groups
        ]

    def resolve(self, words, receipt_date=None):
        rows = self.rows(words)

        merchant = None
        total = None
        candidates = []

        # Merchant extraction
        for row in rows[:8]:

            quoted = re.match(
                r'^UAB\s+["“„](.+?)["”]',
                row,
                re.I,
            )

            prefix = re.match(
                r"^UAB\s+([\w .&'’\-]+?)(?=,|\s+[A-Z]?\d|$)",
                row,
                re.I,
            )

            suffix = re.match(
                r"^([\w .&'’\-]+?)[,;]?\s+UAB\b",
                row,
                re.I,
            )

            match = quoted or prefix or suffix

            if match:
                name = match.group(1).strip(" .,\"")

                if len(name) >= 2:
                    merchant = name
                    break

        # Receipt total extraction
        for row in rows:
            match = self.TOTAL_ROW.fullmatch(
                self.normalize(row).strip()
            )

            if match:
                value = Decimal(
                    match.group("amount")
                    .replace(" ", "")
                    .replace(",", ".")
                )

                if value > 0:
                    candidates.append(
                        (
                            self.PRIORITY.get(
                                match.group("label"), 1
                            ),
                            value,
                        )
                    )

        if candidates:
            highest = max(
                priority for priority, _ in candidates
            )

            values = {
                value
                for priority, value in candidates
                if priority == highest
            }

            if len(values) == 1:
                total = values.pop()

        # Explicit currency extraction
        raw = " ".join(rows).upper()

        currencies = {
            code.upper()
            for row in rows
            for match in self.CURRENCY.finditer(row)
            for code in match.groups()
            if code
        }

        if "€" in raw:
            currencies.add("EUR")

        if "£" in raw:
            currencies.add("GBP")

        if "$" in raw and not currencies.intersection(
            {"USD", "CAD", "AUD"}
        ):
            currencies.add("USD")

        currency = (
            next(iter(currencies))
            if len(currencies) == 1
            else None
        )

        # Lithuanian receipt currency fallback
        if not currencies and receipt_date:

            try:
                modern_lt = (
                    date.fromisoformat(str(receipt_date)).year
                    >= 2015
                )
            except ValueError:
                modern_lt = False

            if (
                modern_lt
                and re.search(
                    r"\bLT(?:\d{9}|\d{12})\b",
                    raw,
                )
                and re.search(
                    r"\b(?:LIETUVA|VILNIUS|PVM|UAB)\b",
                    raw,
                )
            ):
                currency = "EUR"

        return {
            "merchant": merchant,
            "total": total,
            "currency_code": currency,
        }
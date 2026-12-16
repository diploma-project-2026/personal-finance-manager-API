import re
from difflib import SequenceMatcher


class ReceiptSemanticExtractor:
    TOTAL_WORDS = (
        "SUMA",
        "SUMAS",
        "TOTAL",
        "RECEIPT TOTAL",
        "AMOUNT PAYABLE",
        "AMOUNT DUE",
        "MOKETI",
        "MOKĖTI",
        "VISO",
        "IS VISO",
        "APMOKETI",
        "APMOKĖTI",
    )

    IGNORE_WORDS = (
        "NUOLAIDA",
        "KUPON",
        "MASTERCARD",
        "VISA",
        "EC/MC",
        "PREKIAUTOJO",
        "PVM",
        "KODAS",
        "REF.",
        "TERMINAL",
        "PATVIRTINTAS",
        "GRYNUJU ISMOKEJIMAS",
        "GRYNŲJŲ IŠMOKĖJIMAS",
    )

    MERCHANT_WORDS = (
        "IKI",
        "MAXIMA",
        "RIMI",
        "LIDL",
        "BIEDRONKA",
    )

    COMPANY_WORDS = (
        "UAB",
        "SIA",
        "LTD",
        "LLC",
        "INC",
    )

    def extract(self, lines):
        result = []

        payment_section_started = False
        waiting_for_total = False

        for position, line in enumerate(lines):

            text = line["text"].strip()
            upper = text.upper()

            label = "OTHER"

            # -------------------------
            # MERCHANT
            # -------------------------

            if (
                    position < 5
                    and (
                    any(
                        word in upper
                        for word in self.MERCHANT_WORDS
                    )
                    or any(
                word in upper
                for word in self.COMPANY_WORDS
            )
            )
            ):
                label = "MERCHANT"

            # -------------------------
            # DATE
            # -------------------------

            elif (
                    "DATE" in upper
                    or "DATA" in upper
                    or self._contains_date(text)
            ):
                label = "DATE"

            # -------------------------
            # PAYMENT SECTION
            # -------------------------

            elif (
                    "PARDAVIMAS" in upper
                    or "PAYMENT" in upper
            ):
                payment_section_started = True
                label = "OTHER"

            # -------------------------
            # TOTAL LABEL
            # -------------------------

            elif self._is_total_label(upper):
                label = "TOTAL_LABEL"
                waiting_for_total = True

            # -------------------------
            # TOTAL VALUE
            # -------------------------

            elif (
                    waiting_for_total
                    and self._extract_price(text)
            ):
                label = "TOTAL_VALUE"
                waiting_for_total = False

            # -------------------------
            # ITEM
            # -------------------------

            elif not payment_section_started:

                price = self._extract_price(
                    text
                )

                if (
                        price
                        and not self._should_ignore(
                    upper
                )
                ):
                    label = "ITEM"

                elif (
                        self._looks_like_item_name(
                            text
                        )
                        and not self._should_ignore(
                    upper
                )
                ):
                    label = "ITEM_NAME"

            result.append({
                **line,
                "label": label
            })

        return result

    def _is_total_label(self, text):
        stripped = (
            text
            .replace("|", " ")
            .strip()
        )

        return any(
            word == stripped
            or stripped.startswith(
                word + " "
            )
            for word in self.TOTAL_WORDS
        )

    def _should_ignore(self, text):
        upper = text.upper()

        # Обычная точная проверка
        if any(
                word in upper
                for word in self.IGNORE_WORDS
        ):
            return True

        words = re.findall(
            r"[A-ZĄČĘĖĮŠŲŪŽ]+",
            upper
        )

        # OCR часто портит NUOLAIDA:
        # NUDAIDA
        # INVOLAIDA
        # NOSLAIDA
        # ZUROLAIDA
        for word in words:
            similarity = SequenceMatcher(
                None,
                word,
                "NUOLAIDA"
            ).ratio()

            if similarity >= 0.65:
                return True

        # Купоны
        for word in words:
            similarity = SequenceMatcher(
                None,
                word,
                "KUPONAS"
            ).ratio()

            if similarity >= 0.70:
                return True

        return False

    @staticmethod
    def _contains_date(text):
        patterns = [
            r"\b20\d{2}[-./]\d{1,2}[-./]\d{1,2}\b",
            r"\b\d{1,2}[-./]\d{1,2}[-./]20\d{2}\b",
        ]

        return any(
            re.search(pattern, text)
            for pattern in patterns
        )

    @staticmethod
    def _extract_price(text):
        matches = re.findall(
            r"(?<!\d)"
            r"-?\d{1,6}[.,]\d{2}"
            r"(?!\d)",
            text
        )

        if not matches:
            return None

        return (
            matches[-1]
            .replace(",", ".")
        )

    @staticmethod
    def _looks_like_item_name(text):
        if len(text) < 3:
            return False

        letters = re.findall(
            r"[A-Za-zĄČĘĖĮŠŲŪŽąčęėįšųūž]",
            text
        )

        return len(letters) >= 3

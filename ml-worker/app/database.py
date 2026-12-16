import os
from decimal import Decimal, InvalidOperation

import psycopg
from psycopg.rows import dict_row

DB_HOST = os.getenv(
    "DB_HOST",
    "localhost",
)

DB_PORT = os.getenv(
    "DB_PORT",
    "5432",
)

DB_NAME = os.getenv(
    "DB_NAME",
    "personal_finance_manager",
)

DB_USER = os.getenv(
    "DB_USER",
    "postgres",
)

DB_PASSWORD = os.environ["DB_PASSWORD"]


# =========================================================
# CONNECTION
# =========================================================

def get_connection():
    return psycopg.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
        row_factory=dict_row,
    )


# =========================================================
# DECIMAL
# =========================================================

def parse_decimal(value):
    if value is None:
        return None

    if isinstance(
            value,
            Decimal,
    ):
        return value

    try:

        return Decimal(
            str(value)
            .replace(
                ",",
                ".",
            )
        )

    except (
            InvalidOperation,
            ValueError,
            TypeError,
    ):
        return None


# =========================================================
# CURRENCY
# =========================================================

def currency_exists(
        connection,
        currency_code,
):
    if not currency_code:
        return False

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT 1
            FROM currencies
            WHERE code = %s LIMIT 1
            """,
            (
                currency_code,
            ),
        )

        return (
                cursor.fetchone()
                is not None
        )


# =========================================================
# GET NEXT RECEIPT
# =========================================================

def get_next_receipt():
    """
    Atomically claims one receipt.

    UPLOADED
        ↓
    PROCESSING

    FOR UPDATE SKIP LOCKED allows multiple workers
    without processing the same receipt twice.
    """

    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id,
                       image_path,
                       status,
                       created_at
                FROM receipts
                WHERE status = 'UPLOADED'
                ORDER BY created_at
                    FOR UPDATE SKIP LOCKED
                LIMIT 1
                """
            )

            receipt = (
                cursor.fetchone()
            )

            if receipt is None:
                return None

            cursor.execute(
                """
                UPDATE receipts
                SET status       = 'PROCESSING',
                    processed_at = NULL
                WHERE id = %s
                """,
                (
                    receipt["id"],
                ),
            )

        connection.commit()

        # Make returned object consistent
        # with its new database state.
        receipt[
            "status"
        ] = "PROCESSING"

        return receipt


# =========================================================
# PROCESSING
# =========================================================

def mark_receipt_processing(
        receipt_id,
):
    """
    Useful for manual/local processing.

    Normal worker loop does NOT need to call this because
    get_next_receipt() already performs the atomic claim.
    """

    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE receipts
                SET status       = 'PROCESSING',
                    processed_at = NULL
                WHERE id = %s
                """,
                (
                    receipt_id,
                ),
            )

            if cursor.rowcount == 0:
                raise ValueError(
                    f"Receipt {receipt_id} "
                    f"does not exist"
                )

        connection.commit()


# =========================================================
# FAILED
# =========================================================

def mark_receipt_failed(
        receipt_id,
):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE receipts
                SET status       = 'FAILED',
                    processed_at = NOW()
                WHERE id = %s
                """,
                (
                    receipt_id,
                ),
            )

        connection.commit()


# =========================================================
# SAVE RESULT
# =========================================================

def save_receipt_result(
        receipt_id,
        parsed_result,
):
    """
    Saves receipt-level fields + line items atomically.

    Expected ReceiptAssembler result:

        {
            "merchant": ...,
            "date": ...,
            "total": Decimal | None,
            "currency_code": ...,

            "line_items": [
                {
                    "name": ...,
                    "quantity": Decimal | None,
                    "unit_price": Decimal | None,
                    "total_amount": Decimal | None
                }
            ]
        }

    Successful transaction ends with:

        status = DONE
    """

    merchant = parsed_result.get(
        "merchant"
    )

    recognized_date = (
        parsed_result.get(
            "date"
        )
    )

    recognized_total = (
        parse_decimal(
            parsed_result.get(
                "total"
            )
        )
    )

    # IMPORTANT:
    # ReceiptAssembler returns currency_code.
    currency_code = (
        parsed_result.get(
            "currency_code"
        )
    )

    line_items = (
            parsed_result.get(
                "line_items",
                [],
            )
            or []
    )

    with get_connection() as connection:

        # -------------------------------------------------
        # Currency FK validation
        # -------------------------------------------------

        if not currency_exists(
                connection,
                currency_code,
        ):
            currency_code = None

        with connection.cursor() as cursor:

            # =============================================
            # RECEIPT FIELDS
            # =============================================

            cursor.execute(
                """
                UPDATE receipts
                SET recognized_merchant      = %s,
                    recognized_date          = %s,
                    recognized_total         = %s,
                    recognized_currency_code = %s
                WHERE id = %s
                """,
                (
                    merchant,
                    recognized_date,
                    recognized_total,
                    currency_code,
                    receipt_id,
                ),
            )

            if cursor.rowcount == 0:
                raise ValueError(
                    f"Receipt {receipt_id} "
                    f"does not exist"
                )

            # =============================================
            # DELETE OLD LINE ITEMS
            # =============================================

            cursor.execute(
                """
                DELETE
                FROM line_items
                WHERE receipt_id = %s
                """,
                (
                    receipt_id,
                ),
            )

            # =============================================
            # INSERT NEW LINE ITEMS
            # =============================================

            for item in line_items:

                name = (
                        item.get(
                            "name"
                        )
                        or ""
                ).strip()

                quantity = (
                    parse_decimal(
                        item.get(
                            "quantity"
                        )
                    )
                )

                unit_price = (
                    parse_decimal(
                        item.get(
                            "unit_price"
                        )
                    )
                )

                total_amount = (
                    parse_decimal(
                        item.get(
                            "total_amount"
                        )
                    )
                )

                # Empty item name is useless.
                if not name:
                    continue

                # We require at least the actual
                # recognized line amount.
                if total_amount is None:
                    continue

                cursor.execute(
                    """
                    INSERT INTO line_items (receipt_id,
                                            category_id,
                                            name,
                                            quantity,
                                            unit_price,
                                            total_amount,
                                            created_at,
                                            updated_at)
                    VALUES (%s,
                            NULL,
                            %s,
                            %s,
                            %s,
                            %s,
                            NOW(),
                            NOW())
                    """,
                    (
                        receipt_id,
                        name,
                        quantity,
                        unit_price,
                        total_amount,
                    ),
                )

            # =============================================
            # DONE
            # =============================================

            cursor.execute(
                """
                UPDATE receipts
                SET status       = 'DONE',
                    processed_at = NOW()
                WHERE id = %s
                """,
                (
                    receipt_id,
                ),
            )

        # IMPORTANT:
        #
        # Receipt update + DELETE old line items +
        # INSERT new line items + DONE
        #
        # are committed together.
        connection.commit()

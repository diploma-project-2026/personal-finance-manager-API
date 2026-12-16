import shutil
import tempfile
import time
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import (
    Request,
    urlopen,
)

from app.database import (
    get_next_receipt,
    mark_receipt_failed,
    save_receipt_result,
)

from app.recognition.receipt_word_recognizer import (
    ReceiptWordRecognizer,
)

from app.semantic.layoutlm_semantic_extractor import (
    LayoutLMv3SemanticExtractor,
)

from app.assembly.receipt_assembler import (
    ReceiptAssembler,
)


# =========================================================
# PATHS
# =========================================================

APP_DIR = (
    Path(__file__)
    .resolve()
    .parent
)

ML_WORKER_DIR = (
    APP_DIR.parent
)

MODEL_PATH = (
    ML_WORKER_DIR
    / "models"
    / "layoutlmv3_receipts_final"
)


class ReceiptWorker:

    def __init__(
        self,
        poll_interval_seconds: int = 3,
        ocr_batch_size: int = 16,
    ):
        self.poll_interval_seconds = (
            poll_interval_seconds
        )

        print(
            "=" * 80
        )

        print(
            "Initializing Receipt Worker"
        )

        print(
            "=" * 80
        )

        # -------------------------------------------------
        # OCR
        #
        # Loaded ONCE.
        # -------------------------------------------------

        print()
        print(
            "Loading word-level OCR..."
        )

        self.word_recognizer = (
            ReceiptWordRecognizer(
                batch_size=ocr_batch_size
            )
        )

        # -------------------------------------------------
        # LayoutLMv3
        #
        # Loaded ONCE.
        # -------------------------------------------------

        print()
        print(
            "Loading LayoutLMv3..."
        )

        self.semantic_extractor = (
            LayoutLMv3SemanticExtractor(
                model_path=str(
                    MODEL_PATH
                )
            )
        )

        # -------------------------------------------------
        # Assembler
        # -------------------------------------------------

        print()
        print(
            "Loading ReceiptAssembler..."
        )

        self.assembler = (
            ReceiptAssembler()
        )

        print()
        print(
            "=" * 80
        )

        print(
            "Receipt Worker ready."
        )

        print(
            "=" * 80
        )

    # =====================================================
    # MAIN LOOP
    # =====================================================

    def run_forever(
        self,
    ):

        print()
        print(
            "Waiting for UPLOADED receipts..."
        )

        while True:

            try:

                # IMPORTANT:
                #
                # get_next_receipt() already atomically:
                #
                # UPLOADED -> PROCESSING
                #
                # using FOR UPDATE SKIP LOCKED.
                receipt = (
                    get_next_receipt()
                )

                if receipt is None:

                    time.sleep(
                        self.poll_interval_seconds
                    )

                    continue

                self.process_receipt(
                    receipt
                )

            except KeyboardInterrupt:

                print()
                print(
                    "Receipt Worker stopped."
                )

                break

            except Exception as error:

                # Error outside one specific receipt
                # must not kill the permanent worker.
                print()
                print(
                    "[WORKER LOOP ERROR]"
                )

                print(
                    type(
                        error
                    ).__name__,
                    ":",
                    error,
                )

                time.sleep(
                    self.poll_interval_seconds
                )

    # =====================================================
    # PROCESS RECEIPT FROM DB
    # =====================================================

    def process_receipt(
        self,
        receipt: dict,
    ):

        receipt_id = (
            receipt[
                "id"
            ]
        )

        image_location = (
            receipt.get(
                "image_path"
            )
        )

        print()
        print(
            "=" * 80
        )

        print(
            f"Processing receipt "
            f"id={receipt_id}"
        )

        print(
            "=" * 80
        )

        temporary_file = None

        try:

            if not image_location:

                raise ValueError(
                    f"Receipt {receipt_id} "
                    f"has no image_path"
                )

            # ---------------------------------------------
            # IMAGE
            # ---------------------------------------------

            print()
            print(
                "[1/4] Preparing image..."
            )

            (
                image_path,
                temporary_file,
            ) = self._prepare_image(
                image_location
            )

            print(
                "Image:",
                image_path,
            )

            # ---------------------------------------------
            # WORD OCR
            # ---------------------------------------------

            print()
            print(
                "[2/4] Word-level OCR..."
            )

            words = (
                self.word_recognizer
                .recognize(
                    str(
                        image_path
                    )
                )
            )

            print(
                f"Recognized words: "
                f"{len(words)}"
            )

            # Notice:
            #
            # Empty OCR is not necessarily a Python crash.
            # But LayoutLM receives nothing, so produce
            # an empty semantic result.
            if words:

                # -----------------------------------------
                # LayoutLMv3
                # -----------------------------------------

                print()
                print(
                    "[3/4] LayoutLMv3..."
                )

                predictions = (
                    self.semantic_extractor
                    .predict_words(
                        image_path=str(
                            image_path
                        ),
                        words=words,
                    )
                )

            else:

                print()
                print(
                    "OCR returned no words."
                )

                predictions = []

            # ---------------------------------------------
            # ASSEMBLY
            # ---------------------------------------------

            print()
            print(
                "[4/4] Receipt assembly..."
            )

            result = (
                self.assembler.assemble(
                    predictions=predictions,
                    ocr_words=words,
                )
            )

            # ---------------------------------------------
            # LOG RESULT
            # ---------------------------------------------

            self._print_result(
                receipt_id=receipt_id,
                result=result,
            )

            # ---------------------------------------------
            # DATABASE
            # ---------------------------------------------

            print()
            print(
                "Saving result to PostgreSQL..."
            )

            # save_receipt_result performs one transaction:
            #
            # receipt fields
            # DELETE old line_items
            # INSERT new line_items
            # status -> DONE
            save_receipt_result(
                receipt_id,
                result,
            )

            print()
            print(
                f"Receipt {receipt_id} "
                f"processed successfully."
            )

            print(
                "Status -> DONE"
            )

            return result

        except Exception as error:

            print()
            print(
                f"Receipt {receipt_id} "
                f"processing FAILED."
            )

            print(
                "Error:",
                f"{type(error).__name__}: "
                f"{error}",
            )

            # -------------------------------------------------
            # A recognition field being None is NOT an error.
            #
            # FAILED is used for actual processing exceptions.
            # -------------------------------------------------

            try:

                mark_receipt_failed(
                    receipt_id
                )

                print(
                    "Status -> FAILED"
                )

            except Exception as db_error:

                print(
                    "Could not mark receipt "
                    "as FAILED:"
                )

                print(
                    db_error
                )

            return None

        finally:

            # ---------------------------------------------
            # Remove downloaded temporary file
            # ---------------------------------------------

            if (
                temporary_file is not None
                and temporary_file.exists()
            ):

                try:

                    temporary_file.unlink()

                except OSError:

                    pass

    # =====================================================
    # LOCAL TESTING
    # =====================================================

    def process_local_receipt(
        self,
        receipt_id,
        image_path,
        save_to_database: bool = True,
    ):
        """
        Keeps your old manual testing workflow available.

        Example:

            worker.process_local_receipt(
                receipt_id=2,
                image_path="receipt.jpg"
            )

        This does NOT claim a job through get_next_receipt().
        """

        image_path = Path(
            image_path
        )

        if not image_path.exists():

            raise FileNotFoundError(
                f"Receipt image not found: "
                f"{image_path}"
            )

        print()
        print(
            "=" * 80
        )

        print(
            f"Local receipt test "
            f"id={receipt_id}"
        )

        print(
            "=" * 80
        )

        words = (
            self.word_recognizer
            .recognize(
                str(
                    image_path
                )
            )
        )

        if words:

            predictions = (
                self.semantic_extractor
                .predict_words(
                    image_path=str(
                        image_path
                    ),
                    words=words,
                )
            )

        else:

            predictions = []

        result = (
            self.assembler.assemble(
                predictions=predictions,
                ocr_words=words,
            )
        )

        self._print_result(
            receipt_id=receipt_id,
            result=result,
        )

        if save_to_database:

            save_receipt_result(
                receipt_id,
                result,
            )

        return result

    # =====================================================
    # IMAGE PREPARATION
    # =====================================================

    def _prepare_image(
        self,
        image_location,
    ):
        """
        Supports both:

            local path:
                C:/.../receipt.jpg

        and:

            HTTP/HTTPS URL:
                https://.../receipt.jpg

        Returns:

            (image_path, temporary_file_or_none)
        """

        image_location = str(
            image_location
        ).strip()

        parsed = urlparse(
            image_location
        )

        # -------------------------------------------------
        # REMOTE URL
        # -------------------------------------------------

        if parsed.scheme in (
            "http",
            "https",
        ):

            temp_path = (
                self._download_remote_image(
                    image_location
                )
            )

            return (
                temp_path,
                temp_path,
            )

        # -------------------------------------------------
        # LOCAL PATH
        # -------------------------------------------------

        image_path = Path(
            image_location
        )

        if not image_path.exists():

            raise FileNotFoundError(
                "Receipt image does not exist: "
                f"{image_path}"
            )

        return (
            image_path,
            None,
        )

    # =====================================================
    # REMOTE IMAGE
    # =====================================================

    @staticmethod
    def _download_remote_image(
        image_url: str,
    ) -> Path:

        parsed = urlparse(
            image_url
        )

        suffix = (
            Path(
                parsed.path
            ).suffix
        )

        if suffix.lower() not in (
            ".jpg",
            ".jpeg",
            ".png",
            ".webp",
        ):
            suffix = ".jpg"

        with tempfile.NamedTemporaryFile(
            prefix="receipt_",
            suffix=suffix,
            delete=False,
        ) as temp_file:

            temp_path = Path(
                temp_file.name
            )

        request = Request(
            image_url,
            headers={
                "User-Agent":
                    "PersonalFinanceManager-MLWorker"
            },
        )

        try:

            with urlopen(
                request,
                timeout=30,
            ) as response:

                with temp_path.open(
                    "wb"
                ) as output:

                    shutil.copyfileobj(
                        response,
                        output,
                    )

        except Exception:

            if temp_path.exists():
                temp_path.unlink()

            raise

        return temp_path

    # =====================================================
    # PRINT RESULT
    # =====================================================

    @staticmethod
    def _print_result(
        receipt_id,
        result,
    ):

        print()
        print(
            "-" * 80
        )

        print(
            f"RECEIPT {receipt_id} RESULT"
        )

        print(
            "-" * 80
        )

        print(
            "Merchant:",
            result.get(
                "merchant"
            ),
        )

        print(
            "Date:",
            result.get(
                "date"
            ),
        )

        print(
            "Total:",
            result.get(
                "total"
            ),
        )

        print(
            "Currency:",
            result.get(
                "currency_code"
            ),
        )

        line_items = (
            result.get(
                "line_items"
            )
            or []
        )

        print(
            "Line items:",
            len(
                line_items
            ),
        )

        for index, item in enumerate(
            line_items,
            start=1,
        ):

            print(
                f"{index:02d}. "
                f"{item.get('name')}"
            )

            print(
                "    quantity="
                f"{item.get('quantity')}"
            )

            print(
                "    unit_price="
                f"{item.get('unit_price')}"
            )

            print(
                "    total_amount="
                f"{item.get('total_amount')}"
            )
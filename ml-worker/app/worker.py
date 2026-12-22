
import os
import shutil
import tempfile
import time
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from app.database import (
    get_next_receipt,
    mark_receipt_failed,
    save_receipt_result,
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

APP_DIR = Path(__file__).resolve().parent

ML_WORKER_DIR = APP_DIR.parent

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
        self.poll_interval_seconds = poll_interval_seconds

        print("=" * 80)
        print("Initializing Receipt Worker")
        print("=" * 80)

        # -------------------------------------------------
        # OCR MODE
        #
        # fast     -> FAST-Tiny + CRNN MobileNetV3 Small
        # original -> DB-ResNet50 + TrOCR
        # -------------------------------------------------

        print()
        print("Loading word-level OCR...")

        self.ocr_mode = os.getenv(
            "OCR_MODE", "fast"
        ).strip().lower()

        self.debug_enabled = os.getenv(
            "OCR_DEBUG", "false"
        ).strip().lower() == "true"

        print(f"OCR mode: {self.ocr_mode}")
        print(f"OCR debug: {self.debug_enabled}")

        if self.ocr_mode == "fast":

            from app.recognition.fast_ocr_recognizer import (
                FastOCRRecognizer,
            )

            self.word_recognizer = FastOCRRecognizer()

        elif self.ocr_mode == "original":

            from app.recognition.receipt_word_recognizer import (
                ReceiptWordRecognizer,
            )

            self.word_recognizer = ReceiptWordRecognizer(
                batch_size=ocr_batch_size
            )

        else:

            raise ValueError(
                f"Unsupported OCR mode: {self.ocr_mode}"
            )

        print("Word-level OCR initialized successfully.")

        # -------------------------------------------------
        # LayoutLMv3
        # -------------------------------------------------

        print()
        print("Loading LayoutLMv3...")

        self.semantic_extractor = (
            LayoutLMv3SemanticExtractor(
                model_path=str(MODEL_PATH)
            )
        )

        # -------------------------------------------------
        # Assembler
        # -------------------------------------------------

        print()
        print("Loading ReceiptAssembler...")

        self.assembler = ReceiptAssembler()

        print()
        print("=" * 80)
        print("Receipt Worker ready.")
        print(f"Active OCR mode: {self.ocr_mode}")
        print("=" * 80)

    # =====================================================
    # MAIN LOOP
    # =====================================================

    def run_forever(self):

        print()
        print("Waiting for UPLOADED receipts...")

        while True:

            try:

                # UPLOADED -> PROCESSING
                # using FOR UPDATE SKIP LOCKED.

                receipt = get_next_receipt()

                if receipt is None:

                    time.sleep(
                        self.poll_interval_seconds
                    )

                    continue

                self.process_receipt(receipt)

            except KeyboardInterrupt:

                print()
                print("Receipt Worker stopped.")

                break

            except Exception as error:

                print()
                print("[WORKER LOOP ERROR]")

                print(
                    type(error).__name__,
                    ":",
                    error,
                )

                time.sleep(
                    self.poll_interval_seconds
                )

    # =====================================================
    # PROCESS RECEIPT FROM DB
    # =====================================================

    def process_receipt(self, receipt: dict):

        receipt_started_at = time.perf_counter()

        receipt_id = receipt["id"]
        image_location = receipt.get("image_path")

        print()
        print("=" * 80)
        print(f"Processing receipt id={receipt_id}")
        print(f"OCR mode: {self.ocr_mode}")
        print("=" * 80)

        temporary_file = None

        image_time = 0.0
        ocr_time = 0.0
        semantic_time = 0.0
        assembly_time = 0.0
        database_time = 0.0

        try:

            if not image_location:
                raise ValueError(
                    f"Receipt {receipt_id} has no image_path"
                )

            # ---------------------------------------------
            # IMAGE
            # ---------------------------------------------

            print()
            print("[1/4] Preparing image...")

            stage_started_at = time.perf_counter()

            image_path, temporary_file = (
                self._prepare_image(image_location)
            )

            image_time = (
                time.perf_counter() - stage_started_at
            )

            print("Image:", image_path)
            print(
                f"Image preparation time: "
                f"{image_time:.2f} seconds"
            )

            # ---------------------------------------------
            # WORD OCR
            # ---------------------------------------------

            print()
            print("[2/4] Word-level OCR...")

            stage_started_at = time.perf_counter()

            words = self.word_recognizer.recognize(
                str(image_path)
            )

            ocr_time = (
                time.perf_counter() - stage_started_at
            )

            print(f"Recognized words: {len(words)}")
            print(
                f"OCR processing time: "
                f"{ocr_time:.2f} seconds"
            )

            # ---------------------------------------------
            # LayoutLMv3
            # ---------------------------------------------

            if words:

                print()
                print("[3/4] LayoutLMv3...")

                stage_started_at = time.perf_counter()

                predictions = (
                    self.semantic_extractor.predict_words(
                        image_path=str(image_path),
                        words=words,
                    )
                )

                semantic_time = (
                    time.perf_counter() - stage_started_at
                )

                print(
                    f"LayoutLMv3 processing time: "
                    f"{semantic_time:.2f} seconds"
                )

            else:

                print()
                print("OCR returned no words.")

                predictions = []

            # ---------------------------------------------
            # DEBUG OUTPUT
            # ---------------------------------------------

            self._print_debug(words, predictions)

            # ---------------------------------------------
            # ASSEMBLY
            # ---------------------------------------------

            print()
            print("[4/4] Receipt assembly...")

            stage_started_at = time.perf_counter()

            result = self.assembler.assemble(
                predictions=predictions,
                ocr_words=words,
            )

            assembly_time = (
                time.perf_counter() - stage_started_at
            )

            print(
                f"Receipt assembly time: "
                f"{assembly_time:.2f} seconds"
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
            print("Saving result to PostgreSQL...")

            stage_started_at = time.perf_counter()

            save_receipt_result(
                receipt_id,
                result,
            )

            database_time = (
                time.perf_counter() - stage_started_at
            )

            # ---------------------------------------------
            # PERFORMANCE SUMMARY
            # ---------------------------------------------

            total_time = (
                time.perf_counter() - receipt_started_at
            )

            print()
            print("=" * 80)
            print("PERFORMANCE SUMMARY")
            print("=" * 80)

            print(f"Receipt ID: {receipt_id}")
            print(f"OCR mode: {self.ocr_mode}")
            print(f"Recognized words: {len(words)}")

            print(
                f"Image preparation: {image_time:.2f}s"
            )
            print(
                f"OCR processing:    {ocr_time:.2f}s"
            )
            print(
                f"LayoutLMv3:        {semantic_time:.2f}s"
            )
            print(
                f"Receipt assembly:  {assembly_time:.2f}s"
            )
            print(
                f"Database:          {database_time:.2f}s"
            )

            print("-" * 80)

            print(
                f"TOTAL PROCESSING TIME: "
                f"{total_time:.2f} seconds"
            )

            print("=" * 80)
            print()
            print(
                f"Receipt {receipt_id} processed successfully."
            )
            print("Status -> DONE")

            return result

        except Exception as error:

            total_time = (
                time.perf_counter() - receipt_started_at
            )

            print()
            print(
                f"Receipt {receipt_id} processing FAILED."
            )

            print(
                "Error:",
                f"{type(error).__name__}: {error}",
            )

            print(
                f"Processing failed after "
                f"{total_time:.2f} seconds."
            )

            try:

                mark_receipt_failed(receipt_id)

                print("Status -> FAILED")

            except Exception as db_error:

                print(
                    "Could not mark receipt as FAILED:"
                )
                print(db_error)

            return None

        finally:

            # Remove downloaded temporary file.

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
        Keeps local manual testing available.

        This does NOT claim a job through
        get_next_receipt().
        """

        started_at = time.perf_counter()

        image_path = Path(image_path)

        if not image_path.exists():

            raise FileNotFoundError(
                f"Receipt image not found: {image_path}"
            )

        print()
        print("=" * 80)
        print(f"Local receipt test id={receipt_id}")
        print(f"OCR mode: {self.ocr_mode}")
        print("=" * 80)

        words = self.word_recognizer.recognize(
            str(image_path)
        )

        if words:

            predictions = (
                self.semantic_extractor.predict_words(
                    image_path=str(image_path),
                    words=words,
                )
            )

        else:

            predictions = []

        self._print_debug(words, predictions)

        result = self.assembler.assemble(
            predictions=predictions,
            ocr_words=words,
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

        elapsed = time.perf_counter() - started_at

        print()
        print(
            f"TOTAL LOCAL PROCESSING TIME: "
            f"{elapsed:.2f} seconds"
        )

        return result

    # =====================================================
    # IMAGE PREPARATION
    # =====================================================

    def _prepare_image(self, image_location):

        image_location = str(
            image_location
        ).strip()

        parsed = urlparse(image_location)

        if parsed.scheme in ("http", "https"):

            temp_path = self._download_remote_image(
                image_location
            )

            return temp_path, temp_path

        image_path = Path(image_location)

        if not image_path.exists():

            raise FileNotFoundError(
                "Receipt image does not exist: "
                f"{image_path}"
            )

        return image_path, None

    # =====================================================
    # REMOTE IMAGE
    # =====================================================

    @staticmethod
    def _download_remote_image(
        image_url: str,
    ) -> Path:

        parsed = urlparse(image_url)

        suffix = Path(parsed.path).suffix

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

            temp_path = Path(temp_file.name)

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

                with temp_path.open("wb") as output:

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
    # DEBUG OUTPUT
    # =====================================================

    def _print_debug(self, words, predictions):

        if not self.debug_enabled:
            return

        print()
        print("=" * 80)
        print("RAW OCR WORDS")
        print("=" * 80)

        for word in words:
            print(word)

        print()
        print("=" * 80)
        print("SEMANTIC PREDICTIONS")
        print("=" * 80)

        for prediction in predictions:
            print(prediction)

        print("=" * 80)
        print("END DEBUG OUTPUT")
        print("=" * 80)
        print()

    # =====================================================
    # PRINT RESULT
    # =====================================================

    @staticmethod
    def _print_result(receipt_id, result):

        print()
        print("-" * 80)
        print(f"RECEIPT {receipt_id} RESULT")
        print("-" * 80)

        print("Merchant:", result.get("merchant"))
        print("Date:", result.get("date"))
        print("Total:", result.get("total"))
        print("Currency:", result.get("currency_code"))

        line_items = result.get("line_items") or []

        print("Line items:", len(line_items))

        for index, item in enumerate(
            line_items,
            start=1,
        ):

            print(
                f"{index:02d}. {item.get('name')}"
            )

            print(
                f"    quantity={item.get('quantity')}"
            )

            print(
                f"    unit_price={item.get('unit_price')}"
            )

            print(
                f"    total_amount={item.get('total_amount')}"
            )

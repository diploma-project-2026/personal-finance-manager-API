from app.worker import ReceiptWorker


def main():
    worker = ReceiptWorker(
        poll_interval_seconds=3,
        ocr_batch_size=16,
    )

    worker.run_forever()


if __name__ == "__main__":
    main()
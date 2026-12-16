from pathlib import Path

import torch
from PIL import Image
from transformers import (
    TrOCRProcessor,
    VisionEncoderDecoderModel
)


class TrOCRRecognizer:

    def __init__(self):
        self.model_name = (
            "microsoft/trocr-base-printed"
        )

        print(
            "Loading TrOCR model..."
        )

        self.processor = (
            TrOCRProcessor.from_pretrained(
                self.model_name
            )
        )

        self.model = (
            VisionEncoderDecoderModel
            .from_pretrained(
                self.model_name
            )
        )

        self.device = torch.device(
            "cuda"
            if torch.cuda.is_available()
            else "cpu"
        )

        self.model.to(
            self.device
        )

        self.model.eval()

        print(
            "TrOCR loaded. Device:",
            self.device
        )

    def recognize(self, image):

        if isinstance(
            image,
            (str, Path)
        ):
            image = Image.open(
                image
            ).convert("RGB")

        else:
            image = Image.fromarray(
                image[:, :, ::-1]
            ).convert("RGB")

        pixel_values = (
            self.processor(
                images=image,
                return_tensors="pt"
            )
            .pixel_values
            .to(self.device)
        )

        with torch.no_grad():
            generated_ids = (
                self.model.generate(
                    pixel_values,
                    max_new_tokens=64
                )
            )

        text = (
            self.processor
            .batch_decode(
                generated_ids,
                skip_special_tokens=True
            )[0]
        )

        return text.strip()

    def recognize_batch(self, images):
        pil_images = []

        for image in images:

            if isinstance(
                image,
                (str, Path)
            ):
                pil_image = Image.open(
                    image
                ).convert("RGB")

            else:
                pil_image = Image.fromarray(
                    image[:, :, ::-1]
                ).convert("RGB")

            pil_images.append(
                pil_image
            )

        pixel_values = (
            self.processor(
                images=pil_images,
                return_tensors="pt"
            )
            .pixel_values
            .to(self.device)
        )

        with torch.no_grad():
            generated_ids = (
                self.model.generate(
                    pixel_values,
                    max_new_tokens=64
                )
            )

        texts = (
            self.processor
            .batch_decode(
                generated_ids,
                skip_special_tokens=True
            )
        )

        return [
            text.strip()
            for text in texts
        ]
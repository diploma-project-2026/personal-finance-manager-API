from pathlib import Path

import cv2
import numpy as np


class ReceiptPreprocessor:

    def process(self, image_path, output_path=None):
        image_path = Path(image_path)

        if not image_path.exists():
            raise FileNotFoundError(
                f"Image not found: {image_path}"
            )

        image = cv2.imread(
            str(image_path)
        )

        if image is None:
            raise ValueError(
                f"Cannot read image: {image_path}"
            )

        cropped = self._crop_receipt(image)

        enhanced = self._enhance(cropped)

        if output_path:
            cv2.imwrite(
                str(output_path),
                enhanced
            )

        return enhanced

    def _crop_receipt(self, image):
        original = image.copy()

        gray = cv2.cvtColor(
            image,
            cv2.COLOR_BGR2GRAY
        )

        blurred = cv2.GaussianBlur(
            gray,
            (5, 5),
            0
        )

        edges = cv2.Canny(
            blurred,
            50,
            150
        )

        contours, _ = cv2.findContours(
            edges,
            cv2.RETR_LIST,
            cv2.CHAIN_APPROX_SIMPLE
        )

        contours = sorted(
            contours,
            key=cv2.contourArea,
            reverse=True
        )

        for contour in contours[:10]:
            perimeter = cv2.arcLength(
                contour,
                True
            )

            approx = cv2.approxPolyDP(
                contour,
                0.02 * perimeter,
                True
            )

            # Ищем четырехугольник
            if len(approx) == 4:
                points = approx.reshape(
                    4,
                    2
                )

                return self._perspective_transform(
                    original,
                    points
                )

        return original

    def _perspective_transform(
            self,
            image,
            points
    ):
        rect = self._order_points(
            points
        )

        top_left, top_right, bottom_right, bottom_left = rect

        width_a = np.linalg.norm(
            bottom_right - bottom_left
        )

        width_b = np.linalg.norm(
            top_right - top_left
        )

        max_width = int(
            max(width_a, width_b)
        )

        height_a = np.linalg.norm(
            top_right - bottom_right
        )

        height_b = np.linalg.norm(
            top_left - bottom_left
        )

        max_height = int(
            max(height_a, height_b)
        )

        destination = np.array([
            [0, 0],
            [max_width - 1, 0],
            [
                max_width - 1,
                max_height - 1
            ],
            [
                0,
                max_height - 1
            ]
        ], dtype="float32")

        matrix = cv2.getPerspectiveTransform(
            rect,
            destination
        )

        warped = cv2.warpPerspective(
            image,
            matrix,
            (
                max_width,
                max_height
            )
        )

        return warped

    def _order_points(
            self,
            points
    ):
        points = points.astype(
            "float32"
        )

        rect = np.zeros(
            (4, 2),
            dtype="float32"
        )

        sums = points.sum(
            axis=1
        )

        rect[0] = points[
            np.argmin(sums)
        ]

        rect[2] = points[
            np.argmax(sums)
        ]

        differences = np.diff(
            points,
            axis=1
        )

        rect[1] = points[
            np.argmin(differences)
        ]

        rect[3] = points[
            np.argmax(differences)
        ]

        return rect

    def _enhance(self, image):
        gray = cv2.cvtColor(
            image,
            cv2.COLOR_BGR2GRAY
        )

        clahe = cv2.createCLAHE(
            clipLimit=2.0,
            tileGridSize=(8, 8)
        )

        enhanced = clahe.apply(
            gray
        )

        enhanced = cv2.fastNlMeansDenoising(
            enhanced,
            None,
            10,
            7,
            21
        )

        return enhanced

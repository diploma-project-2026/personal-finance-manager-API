import cv2


class TextLineGrouper:

    def __init__(
        self,
        y_tolerance=12,
        padding_x=8,
        padding_y=5
    ):
        self.y_tolerance = y_tolerance
        self.padding_x = padding_x
        self.padding_y = padding_y

    def group(
        self,
        regions,
        original_image
    ):
        if not regions:
            return []

        image_height, image_width = (
            original_image.shape[:2]
        )


        regions = sorted(
            regions,
            key=lambda item: (
                self._center_y(item["bbox"]),
                item["bbox"][0]
            )
        )

        lines = []

        for region in regions:
            bbox = region["bbox"]

            center_y = self._center_y(
                bbox
            )

            best_line = None
            best_distance = None

            for line in lines:
                distance = abs(
                    center_y
                    - line["center_y"]
                )

                if (
                    distance
                    <= self.y_tolerance
                ):
                    if (
                        best_distance is None
                        or distance < best_distance
                    ):
                        best_line = line
                        best_distance = distance

            if best_line is None:
                lines.append({
                    "regions": [region],
                    "center_y": center_y
                })

            else:
                best_line[
                    "regions"
                ].append(region)

                centers = [
                    self._center_y(
                        item["bbox"]
                    )
                    for item
                    in best_line[
                        "regions"
                    ]
                ]

                best_line[
                    "center_y"
                ] = sum(centers) / len(
                    centers
                )

        result = []

        for line in lines:

            line_regions = sorted(
                line["regions"],
                key=lambda item:
                item["bbox"][0]
            )

            x1 = min(
                item["bbox"][0]
                for item
                in line_regions
            )

            y1 = min(
                item["bbox"][1]
                for item
                in line_regions
            )

            x2 = max(
                item["bbox"][2]
                for item
                in line_regions
            )

            y2 = max(
                item["bbox"][3]
                for item
                in line_regions
            )

            x1 = max(
                0,
                x1 - self.padding_x
            )

            y1 = max(
                0,
                y1 - self.padding_y
            )

            x2 = min(
                image_width,
                x2 + self.padding_x
            )

            y2 = min(
                image_height,
                y2 + self.padding_y
            )

            crop = original_image[
                y1:y2,
                x1:x2
            ]

            result.append({
                "bbox": [
                    x1,
                    y1,
                    x2,
                    y2
                ],
                "regions": line_regions,
                "image": crop
            })

        result.sort(
            key=lambda item:
            item["bbox"][1]
        )

        return result

    @staticmethod
    def _center_y(bbox):
        return (
            bbox[1]
            + bbox[3]
        ) / 2
import json
from pathlib import Path


class LayoutDatasetBuilder:

    @staticmethod
    def normalize_bbox(
        bbox,
        image_width,
        image_height
    ):
        x1, y1, x2, y2 = bbox

        return [
            max(0, min(1000, int(1000 * x1 / image_width))),
            max(0, min(1000, int(1000 * y1 / image_height))),
            max(0, min(1000, int(1000 * x2 / image_width))),
            max(0, min(1000, int(1000 * y2 / image_height))),
        ]

    def build_sample(
        self,
        file_name,
        lines,
        image_width,
        image_height
    ):
        result = {
            "file_name": file_name,
            "lines": []
        }

        for line in lines:
            result["lines"].append({
                "text": line["text"],
                "bbox": self.normalize_bbox(
                    line["bbox"],
                    image_width,
                    image_height
                ),
                "label": None
            })

        return result

    @staticmethod
    def save(sample, output_path):
        output_path = Path(output_path)

        output_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        with open(
            output_path,
            "w",
            encoding="utf-8"
        ) as file:
            json.dump(
                sample,
                file,
                ensure_ascii=False,
                indent=2
            )
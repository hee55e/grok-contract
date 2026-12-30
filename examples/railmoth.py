"""Build an image-readback request offline; no network or credentials."""
import json
from grok_contract import build_responses_payload


def request(image="square"):
    if image not in ("poster", "square", "control"):
        raise ValueError(image)
    url = f"https://raw.githubusercontent.com/hee55e/kait-proof/master/railmoth/{image}.png"
    fields = {key: {"type": "string"} for key in ("name", "date", "city", "time")}
    schema = {"type": "object", "properties": fields, "required": list(fields),
              "additionalProperties": False}
    return build_responses_payload(
        "grok-4.6", [{"role": "user", "content": [
            {"type": "input_text", "text": "Read the printed event details. Leave unclear fields empty."},
            {"type": "input_image", "image_url": url},
        ]}],
        schema=schema, store=False,
    )


if __name__ == "__main__":
    print(json.dumps(request(), indent=2))

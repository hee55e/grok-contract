from examples.railmoth import request


def test_readback_inputs():
    for image in ("poster", "square", "control"):
        body = request(image)
        assert body["input"][0]["content"][1]["image_url"].endswith(f"/{image}.png")
        assert body["text"]["format"]["schema"]["required"] == ["name", "date", "city", "time"]
        assert "23:30" not in str(body) and "23:50" not in str(body)

# One event, two times

**Hee Lee (이강희) · 30 December 2026** · [Watch the run](https://raw.githubusercontent.com/hee55e/kait-proof/master/railmoth/studio.mp4) · [Inspect the PNGs and readbacks](https://github.com/hee55e/kait-proof)

[![RAILMOTH poster and square](https://raw.githubusercontent.com/hee55e/kait-proof/master/railmoth/cover.png)](https://github.com/hee55e/kait-proof)

I made a matched pair of images in KAIT Studio, then changed just the square’s show time. A second agent given the images without the brief read 23:30 and 23:50. That was a KAIT experiment, **not a Grok result**.

## Try the Grok request builder offline

```sh
python -m examples.railmoth
```

[The example](../examples/railmoth.py) builds a request with a public PNG reference and four required string fields: name, date, city and time. Call `request("poster")`, `request("square")` or `request("control")` to switch images. The expected time is deliberately absent from the prompt. No image is uploaded and no request is sent. A local build does not prove live endpoint support.

## What I would test with Grok

Read each image independently, compare the four fields, then repeat with smaller text and Korean dates. Track missed changes separately from false alarms on matching pairs. Publish the inputs, raw field values and failure cases so other developers can check the result.

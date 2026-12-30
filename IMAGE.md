# Optional offline image experiments

Use a new PNG path outside the raw directory. Existing files are never replaced.
The experiment uses no scanner commands. It does not change normal OCR or PDF
generation. Keep inputs and copies private.

```sh
python3 -m venv .image-env
.image-env/bin/python -m pip install Pillow==13.0.0
.image-env/bin/python -m unittest test_improve
.image-env/bin/python improve.py input.png corrected.png --balance --deskew
.image-env/bin/python improve.py input.png grey.png --grey
```

- **Balance** maps each channel's 90th percentile to 245. Use only on neutral,
  light paper. Tinted paper, photos and coloured backgrounds may shift or clip.
  The two synthetic sheets with different casts both reached neutral grey
  (245, 245, 245). Review real scans before adopting this correction.
- **Deskew** estimates tilt from dark horizontal lines within four degrees.
  The canvas expands to retain margins. Synthetic tests check opposite tilts,
  four corner marks, residual angle and a blank control. Sparse writing,
  diagrams or vertical layouts can mislead the estimate.
- **Grey** converts colour PNG data to 8-bit luminance in software. Native
  greyscale remains disabled. Colour-dependent information can be lost.

In an offline test with Pillow 13.0.0 on Apple silicon, a synthetic 2480 × 3508
RGB sheet containing 20 identical dark-blue lines on near-white paper shrank
from 230,439 to 115,244 bytes. Conversion took 35–40 ms across three runs.
Tesseract 5.5.6 read all 20 lines in both versions. This uniform chart cannot
predict size savings or OCR accuracy for real scans.

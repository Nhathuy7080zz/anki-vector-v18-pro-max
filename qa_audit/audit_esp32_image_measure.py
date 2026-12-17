"""Measure actual ESP32-S3-CAM board dimensions and pin #1 / pin #20 offsets from
shop pinout photos using the 2.54mm header pin pitch as ground-truth scale.
"""
import pathlib
from PIL import Image
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
imgs = [
    ROOT / "research" / "shop_data" / "images" / "dttn_s3cam_desc2_conv.jpg",
    ROOT / "research" / "shop_data" / "images" / "icdr_esp32s3cam_pinout.jpg",
]
for p in imgs:
    im = Image.open(p)
    print(f"{p.name}: size={im.size}, mode={im.mode}")

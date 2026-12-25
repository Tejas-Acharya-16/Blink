"""Vercel entry point. Serves the Flask app as a serverless function.

The hosted build installs only Flask (see requirements.txt), so the on-device OCR
model is not present there. That is fine: the demo uses saved letter readings, and
the live-OCR path falls back to them. Full local use (reading a new image) still has
OCR via requirements-ocr.txt."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app  # noqa: E402  (WSGI app Vercel's @vercel/python serves)

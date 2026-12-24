#!/bin/sh
# Builds the public demo in public/: the same pages, plus the same Python files, which then run in the visitor's browser.
set -e
rm -rf public
cp -r static public
mkdir public/py
cp blink.py policy.py payments.py reader.py store.py gate.py api.py public/py/
echo 'window.BLINK_IN_BROWSER = true;' > public/config.js

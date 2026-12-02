#!/bin/sh
# Run the payments service locally on http://127.0.0.1:8080
cd "$(dirname "$0")" && exec python3 -m larkspur.app

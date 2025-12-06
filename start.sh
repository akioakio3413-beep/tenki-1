#!/usr/bin/env bash
echo "Starting Flask app..."
gunicorn bot:app -b 0.0.0.0:$PORT






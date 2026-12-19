#!/bin/zsh
set -e
set -o pipefail
cd "$(dirname "$0")"
export MPLCONFIGDIR="${TMPDIR:-/tmp}/piyano-mpl"
export PYTHONDONTWRITEBYTECODE=1
export PATH="$PATH:/opt/homebrew/bin:/usr/local/bin"
py=".venv/bin/python"
if [[ ! -x "$py" ]]; then
    echo "Sanal Orkestra için Python ortamı hazırlanıyor."
    if ! command -v python3.13 >/dev/null; then
        echo "Python 3.13 bulunamadı. Python 3.13 kurulumunu kontrol et."
        exit 1
    fi
    python3.13 -m venv .venv
fi
if ! "$py" -c "import cv2, numpy, sounddevice, PIL, mediapipe as mp; mp.tasks.vision.HandLandmarker" 2>/dev/null; then
    "$py" -m pip install -r requirements.txt
fi
if [[ "${1:-}" == "--test" ]]; then
    export PYTHONPATH="$PWD"
    for script in testler/test_*.py; do
        echo "$script"
        "$py" "$script"
    done
    echo "Tüm kontroller geçti."
    exit 0
fi
"$py" -u konser.py "$@" 2>&1 | tee .konser.log

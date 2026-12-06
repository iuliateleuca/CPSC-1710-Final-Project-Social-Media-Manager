#!/bin/zsh
cd "$(dirname "$0")"
export PATH="/opt/homebrew/opt/ffmpeg-full/bin:/opt/homebrew/bin:$PATH"
source .venv/bin/activate
CERT="$HOME/cutroom-cacert.pem"
if [ ! -s "$CERT" ]; then
  security find-certificate -a -p /System/Library/Keychains/SystemRootCertificates.keychain /Library/Keychains/System.keychain > "$CERT"
fi
export SSL_CERT_FILE="$CERT"
echo "ffmpeg: $(which ffmpeg)"
echo "whisper: $(which whisper)"
python app.py

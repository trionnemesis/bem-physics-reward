#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p models
model="models/model.safetensors"
sha="fdf756fa7fcbe7404d5c60e26bff1a0c8b8aa1f72ced49e7dd0210fe288fb7fe"
url="https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct/resolve/7ae557604adf67be50417f59c2c2f167def9a775"
if [ ! -f "$model" ]; then
  curl --fail --location --retry 3 "$url/model.safetensors" --output "$model.part"
  echo "$sha  $model.part" | sha256sum -c -
  mv "$model.part" "$model"
fi
echo "$sha  $model" | sha256sum -c -
if [ "${1:-}" = "audit" ]; then
  for name in tokenizer.json tokenizer_config.json config.json generation_config.json; do
    curl --fail --location --retry 3 "$url/$name" --output "models/$name"
  done
fi

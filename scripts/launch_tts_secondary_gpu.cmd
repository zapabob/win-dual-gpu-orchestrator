@echo off
setlocal
set CUDA_DEVICE_ORDER=PCI_BUS_ID
set CUDA_VISIBLE_DEVICES=1
py -3 -m irodori_openai_tts --host 127.0.0.1 --port 8088 %*

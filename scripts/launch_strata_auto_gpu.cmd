@echo off
setlocal
set CUDA_DEVICE_ORDER=PCI_BUS_ID
set PYTHONPATH=%~dp0..\src
py -3 -u -m win_dual_gpu_orchestrator --mode auto --watch %*

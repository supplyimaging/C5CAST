#!/bin/bash
# Linux build of the C5CAST firmware with ESP-IDF v6.1.1.   bash tools/build-firmware.sh firmware
# One-time setup (into /tmp/idf, using only GitHub and PyPI):
#   mkdir -p /tmp/idf && cd /tmp/idf
#   curl -sSLo i.zip https://github.com/espressif/esp-idf/releases/download/v6.1.1/esp-idf-v6.1.1.zip && unzip -q i.zip && rm i.zip
#   export IDF_TOOLS_PATH=/tmp/idf/tools
#   python3 esp-idf-v6.1.1/tools/idf_tools.py install --targets=esp32c5 riscv32-esp-elf cmake ninja esp-rom-elfs
#   python3 -m venv /tmp/idf/tools/python_env/idf6.1_env
#   /tmp/idf/tools/python_env/idf6.1_env/bin/pip install -r esp-idf-v6.1.1/tools/requirements/requirements.core.txt
# export.sh is skipped on purpose: it insists on tools this build does not need.
T=/tmp/idf/tools
export IDF_PATH=/tmp/idf/esp-idf-v6.1.1 IDF_TOOLS_PATH=$T IDF_PYTHON_CHECK_CONSTRAINTS=no IDF_COMPONENT_MANAGER=0 ESP_IDF_VERSION=6.1
export IDF_PYTHON_ENV_PATH=$(ls -d $T/python_env/idf6.1*_env | tail -1) ESP_ROM_ELF_DIR=$(ls -d $T/tools/esp-rom-elfs/* | tail -1)/
export PATH=$IDF_PYTHON_ENV_PATH/bin:$(ls -d $T/tools/riscv32-esp-elf/*/riscv32-esp-elf/bin):$(ls -d $T/tools/cmake/*/bin):$(ls -d $T/tools/ninja/*):$PATH
cd "$1" && python $IDF_PATH/tools/idf.py build > build.log 2>&1; tail -8 build.log
grep -q "Project build complete" build.log && ls -l build/pdx_c5_probe.bin    # this file becomes firmware/c5cast.bin

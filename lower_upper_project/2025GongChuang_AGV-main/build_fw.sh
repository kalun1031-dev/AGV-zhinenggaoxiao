#!/bin/bash
# ============================================================
# STM32F407VETx 底盘固件编译脚本
# 芯片: STM32F407VETx (512KB Flash, Cortex-M4 + FPU)
# ============================================================
set -e

ROOT="C:/Users/kalun/Desktop/2025GongChuang_AGV-main/下位机/Chassis_v2.0/Chassis_v2.0"
DRIVE_SRC="$ROOT/Drive/Source"
DRIVE_INC="$ROOT/Drive/Include"
MY="$ROOT/MY"
STM32="$ROOT/STM32"
CMSIS="$STM32/CMSIS"
STDPERIPH="$STM32/STM32F4xx_StdPeriph_Driver"
BUILD="$ROOT/build"
TOOLCHAIN="C:/Program Files (x86)/Arm GNU Toolchain arm-none-eabi/14.2 rel1/bin"

export PATH="$TOOLCHAIN:$PATH"

rm -rf "$BUILD"
mkdir -p "$BUILD"

# ============ 编译参数 ============
CPU="-mcpu=cortex-m4 -mthumb -mfloat-abi=hard -mfpu=fpv4-sp-d16"
DEFS="-DSTM32F40_41xxx -DSTM32F407xx -DUSE_STDPERIPH_DRIVER -DARM_MATH_CM4"
INC="-I$MY -I$DRIVE_INC -I$STDPERIPH/inc -I$CMSIS/Include -I$CMSIS/Device/ST/STM32F4xx/Include -I$ROOT/ARM_MATH"
CFLAGS="$CPU $DEFS $INC -O2 -Wall -ffunction-sections -fdata-sections"
LDFLAGS="$CPU -Wl,--gc-sections -Wl,-Map=$BUILD/firmware.map -specs=nosys.specs -specs=nano.specs"

echo "=== Compiling source files ==="

# Drive sources (excluding specific files)
for f in "$DRIVE_SRC"/*.c; do
    base=$(basename "$f")
    echo "  $base"
    arm-none-eabi-gcc $CFLAGS -c "$f" -o "$BUILD/${base%.c}.o"
done

# MY sources
for f in "$MY"/*.c; do
    base=$(basename "$f")
    echo "  $base"
    arm-none-eabi-gcc $CFLAGS -c "$f" -o "$BUILD/${base%.c}.o"
done

# CMSIS system
echo "  system_stm32f4xx.c"
arm-none-eabi-gcc $CFLAGS -c "$CMSIS/Device/ST/STM32F4xx/Source/Templates/system_stm32f4xx.c" -o "$BUILD/system_stm32f4xx.o" 2>/dev/null || \
arm-none-eabi-gcc $CFLAGS -D__FPU_PRESENT=1 -c "$CMSIS/Device/ST/STM32F4xx/Source/Templates/system_stm32f4xx.c" -o "$BUILD/system_stm32f4xx.o"

echo "=== All objects compiled ==="
ls "$BUILD"/*.o | wc -l
echo "objects"

# Write minimal linker script
cat > "$BUILD/stm32f407.ld" << 'LDEOF'
MEMORY
{
  FLASH (rx) : ORIGIN = 0x08000000, LENGTH = 512K
  RAM (rwx)  : ORIGIN = 0x20000000, LENGTH = 128K
}

SECTIONS
{
  .isr_vector : { KEEP(*(.isr_vector)) } >FLASH
  .text : { *(.text*) } >FLASH
  .rodata : { *(.rodata*) } >FLASH
  .data : { *(.data*) } >RAM AT>FLASH
  .bss : { *(.bss*) *(COMMON) } >RAM
}
LDEOF

echo "=== Linking ==="
arm-none-eabi-gcc $LDFLAGS -T "$BUILD/stm32f407.ld" "$BUILD"/*.o -o "$BUILD/firmware.elf"

echo "=== Generating hex ==="
arm-none-eabi-objcopy -O ihex "$BUILD/firmware.elf" "$BUILD/firmware.hex"

ls -la "$BUILD/firmware.hex"
echo "=== DONE ==="
echo "Hex file: $BUILD/firmware.hex"

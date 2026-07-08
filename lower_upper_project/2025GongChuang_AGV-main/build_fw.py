"""Build the STM32F407 chassis firmware with arm-none-eabi-gcc."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


PROJECT_NAME = "Chassis_v2.0"
TOOLCHAIN_DIR = Path(r"C:\Program Files (x86)\Arm GNU Toolchain arm-none-eabi\14.2 rel1\bin")
GCC = TOOLCHAIN_DIR / "arm-none-eabi-gcc.exe"
OBJCOPY = TOOLCHAIN_DIR / "arm-none-eabi-objcopy.exe"


def find_firmware_root(repo_root: Path) -> Path:
    matches = [
        path
        for path in repo_root.glob(f"*/{PROJECT_NAME}/{PROJECT_NAME}")
        if path.is_dir() and (path / "Drive").is_dir() and (path / "MY").is_dir()
    ]
    if not matches:
        raise FileNotFoundError(f"Cannot find {PROJECT_NAME} firmware tree under {repo_root}")
    if len(matches) > 1:
        print("Multiple firmware trees found; using the first one:")
        for item in matches:
            print(f"  {item}")
    return matches[0]


def run(cmd: list[str], desc: str) -> None:
    result = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    if result.stdout:
        print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, end="")
    if result.returncode != 0:
        raise RuntimeError(f"{desc} failed with exit code {result.returncode}")


def compile_source(gcc_args: list[str], src: Path, obj: Path) -> None:
    run([str(GCC), *gcc_args, str(src), "-o", str(obj)], src.name)


def main() -> int:
    repo_root = Path(__file__).resolve().parent
    firmware_root = find_firmware_root(repo_root)

    if not GCC.exists():
        print(f"ERROR: ARM GCC not found: {GCC}")
        return 1
    if not OBJCOPY.exists():
        print(f"ERROR: objcopy not found: {OBJCOPY}")
        return 1

    tmp_root = Path(tempfile.gettempdir()) / "stm32_build_agv" / str(os.getpid())
    if tmp_root.exists():
        shutil.rmtree(tmp_root)

    for name in ("Drive", "MY", "STM32", "ARM_MATH"):
        src_dir = firmware_root / name
        if src_dir.is_dir():
            shutil.copytree(src_dir, tmp_root / name)

    drive_src = tmp_root / "Drive" / "Source"
    drive_inc = tmp_root / "Drive" / "Include"
    my_dir = tmp_root / "MY"
    stm32_dir = tmp_root / "STM32"
    cmsis = stm32_dir / "CMSIS"
    stdperiph = stm32_dir / "STM32F4xx_StdPeriph_Driver"
    arm_math = tmp_root / "ARM_MATH"
    build_dir = tmp_root / "build"
    build_dir.mkdir(parents=True, exist_ok=True)

    cpu_flags = ["-mcpu=cortex-m4", "-mthumb", "-mfloat-abi=hard", "-mfpu=fpv4-sp-d16"]
    defines = [
        "-DSTM32F40_41xxx",
        "-DUSE_STDPERIPH_DRIVER",
        "-DARM_MATH_CM4",
        "-D__FPU_PRESENT=1",
        "-D__FPU_USED=1",
    ]
    includes = [
        f"-I{my_dir}",
        f"-I{drive_inc}",
        f"-I{stdperiph / 'inc'}",
        f"-I{cmsis / 'Include'}",
        f"-I{cmsis / 'Device' / 'ST' / 'STM32F4xx' / 'Include'}",
        f"-I{arm_math}",
    ]
    common_cflags = [
        *cpu_flags,
        *defines,
        *includes,
        "-O2",
        "-Wall",
        "-Wextra",
        "-Wno-missing-braces",
        "-ffunction-sections",
        "-fdata-sections",
        "-c",
    ]
    asflags = [*cpu_flags, "-c"]

    print("=== Building STM32 chassis firmware ===")
    print(f"Source: {firmware_root}")
    print(f"Build:  {build_dir}")

    objects: list[Path] = []
    for src in sorted(drive_src.glob("*.c")) + sorted(my_dir.glob("*.c")):
        obj = build_dir / f"{src.stem}.o"
        compile_source(common_cflags, src, obj)
        objects.append(obj)

    startup_candidates = [
        cmsis / "Device" / "ST" / "STM32F4xx" / "Source" / "Templates" / "gcc_ride7" / "startup_stm32f40_41xxx.s",
        cmsis / "Device" / "ST" / "STM32F4xx" / "Source" / "Templates" / "SW4STM32" / "startup_stm32f40_41xxx.s",
    ]
    startup = next((path for path in startup_candidates if path.exists()), None)
    if startup is None:
        raise FileNotFoundError("Cannot find startup_stm32f40_41xxx.s")
    startup_obj = build_dir / "startup.o"
    run([str(GCC), *asflags, str(startup), "-o", str(startup_obj)], "startup")
    objects.append(startup_obj)

    system_src = cmsis / "Device" / "ST" / "STM32F4xx" / "Source" / "Templates" / "system_stm32f4xx.c"
    system_obj = build_dir / "system.o"
    compile_source(common_cflags, system_src, system_obj)
    objects.append(system_obj)

    driver_names = [
        "misc",
        "stm32f4xx_rcc",
        "stm32f4xx_gpio",
        "stm32f4xx_usart",
        "stm32f4xx_tim",
        "stm32f4xx_dma",
        "stm32f4xx_exti",
        "stm32f4xx_syscfg",
        "stm32f4xx_spi",
        "stm32f4xx_i2c",
        "stm32f4xx_flash",
        "stm32f4xx_pwr",
        "stm32f4xx_rtc",
        "stm32f4xx_adc",
        "stm32f4xx_iwdg",
        "stm32f4xx_wwdg",
    ]
    for name in driver_names:
        src = stdperiph / "src" / f"{name}.c"
        if src.exists():
            obj = build_dir / f"{name}.o"
            compile_source(common_cflags, src, obj)
            objects.append(obj)

    if len(objects) < 10:
        raise RuntimeError(f"Too few objects compiled: {len(objects)}")

    linker_script = build_dir / "link.ld"
    linker_script.write_text(
        """MEMORY {
  FLASH (rx) : ORIGIN = 0x08000000, LENGTH = 512K
  RAM (rwx)  : ORIGIN = 0x20000000, LENGTH = 128K
}
_estack = ORIGIN(RAM) + LENGTH(RAM);
ENTRY(Reset_Handler)
SECTIONS {
  .isr_vector : { KEEP(*(.isr_vector)) } >FLASH
  .text : { *(.text*) } >FLASH
  .rodata : { *(.rodata*) } >FLASH
  .ARM.extab : { *(.ARM.extab*) } >FLASH
  .preinit_array : { KEEP(*(.preinit_array)) } >FLASH
  .init_array : { KEEP(*(.init_array)) } >FLASH
  .fini_array : { KEEP(*(.fini_array)) } >FLASH
  _sidata = LOADADDR(.data);
  .data : { _sdata = .; *(.data*) ; _edata = .; } >RAM AT>FLASH
  .bss : { _sbss = .; *(.bss*) *(COMMON) ; _ebss = .; } >RAM
}
""",
        encoding="ascii",
    )

    elf = build_dir / "firmware.elf"
    map_file = build_dir / "firmware.map"
    ldf_flags = [
        *cpu_flags,
        "-Wl,--gc-sections",
        f"-Wl,-Map={map_file}",
        "-specs=nosys.specs",
        "-specs=nano.specs",
        "-T",
        str(linker_script),
    ]
    print(f"Linking {len(objects)} objects...")
    run([str(GCC), *ldf_flags, *(str(obj) for obj in objects), "-lm", "-o", str(elf)], "link")

    hex_file = build_dir / "firmware.hex"
    run([str(OBJCOPY), "-O", "ihex", str(elf), str(hex_file)], "objcopy")

    desktop_hex = Path.home() / "Desktop" / "stm32_new.hex"
    shutil.copy2(hex_file, desktop_hex)

    print("=== BUILD SUCCESS ===")
    print(f"Objects: {len(objects)}")
    print(f"HEX size: {desktop_hex.stat().st_size:,} bytes")
    print(f"HEX file: {desktop_hex}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}")
        raise SystemExit(1)

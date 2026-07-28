#!/usr/bin/env sh
set -eu

project_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
build_dir="$project_dir/build"
compiler=${PSXSL_GCC:-mipsel-none-elf-gcc}
python_cmd=${PSXSL_PYTHON:-python3}

mkdir -p "$build_dir"
cd "$project_dir"

common_flags="
	-march=r3000 -mabi=32 -mfp32 -mno-mt -mno-llsc -mno-abicalls -G0
	-Os -g -Wall -Wextra -ffreestanding -fno-builtin -fno-pic
	-fdata-sections -ffunction-sections -fno-strict-overflow
	-mno-check-zero-division -nostdlib -Isrc
"

objects=""
for source in \
	src/crt0.s \
	src/bios_calls.s \
	src/launch.s \
	src/serial.c \
	src/tty.c \
	src/loader.c \
	src/main.c
do
	object="$build_dir/$(basename "${source%.*}").o"
	# shellcheck disable=SC2086
	"$compiler" $common_flags -c "$source" -o "$object"
	objects="$objects $object"
done

# shellcheck disable=SC2086
"$compiler" $common_flags $objects -Tlinker.ld \
	-Wl,--gc-sections,-Map,"$build_dir/psx-serial-loader.map" \
	-static -lgcc -o "$build_dir/psx-serial-loader.elf"

"$python_cmd" tools/elf2psexe.py \
	"$build_dir/psx-serial-loader.elf" \
	"$build_dir/psx-serial-loader.exe"

echo "Built $build_dir/psx-serial-loader.exe"

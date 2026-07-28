#!/usr/bin/env python3
"""Convert a 32-bit little-endian MIPS ELF into a PS-X EXE."""

from argparse import ArgumentParser
from dataclasses import dataclass
from pathlib import Path
import struct


ELF_HEADER = struct.Struct("<4s4B8x2H5I6H")
PROGRAM_HEADER = struct.Struct("<8I")
PS_EXE_HEADER = struct.Struct("<8s8x4I16x2I20x1972s")
SECTOR_SIZE = 2048


@dataclass
class Segment:
    address: int
    data: bytes


def align(data: bytearray, amount: int) -> None:
    padding = (-len(data)) % amount
    if padding:
        data.extend(bytes(padding))


def read_elf(path: Path) -> tuple[int, int, bytearray]:
    source = path.read_bytes()
    values = ELF_HEADER.unpack_from(source)
    (
        magic,
        word_size,
        endianness,
        _version,
        _abi,
        elf_type,
        architecture,
        _elf_version,
        entry,
        program_offset,
        _section_offset,
        _flags,
        elf_header_size,
        program_header_size,
        program_count,
        _section_header_size,
        _section_count,
        _string_index,
    ) = values

    if magic != b"\x7fELF":
        raise ValueError("input is not an ELF")
    if word_size != 1 or endianness != 1:
        raise ValueError("ELF must be 32-bit little-endian")
    if elf_type != 2 or architecture != 8:
        raise ValueError("ELF must be a MIPS executable")
    if elf_header_size != ELF_HEADER.size:
        raise ValueError("unsupported ELF header size")
    if program_header_size != PROGRAM_HEADER.size:
        raise ValueError("unsupported program header size")

    segments: list[Segment] = []
    for index in range(program_count):
        offset = program_offset + index * program_header_size
        (
            kind,
            file_offset,
            virtual_address,
            _physical_address,
            file_size,
            _memory_size,
            _segment_flags,
            _segment_alignment,
        ) = PROGRAM_HEADER.unpack_from(source, offset)
        if kind == 1 and file_size:
            end = file_offset + file_size
            segments.append(Segment(virtual_address, source[file_offset:end]))

    if not segments:
        raise ValueError("ELF has no loadable segments")

    first = min(segment.address for segment in segments)
    last = max(segment.address + len(segment.data) for segment in segments)
    image = bytearray(last - first)
    for segment in segments:
        offset = segment.address - first
        image[offset:offset + len(segment.data)] = segment.data

    align(image, SECTOR_SIZE)
    return entry, first, image


def convert(input_path: Path, output_path: Path, stack: int) -> None:
    entry, load_address, image = read_elf(input_path)
    header = PS_EXE_HEADER.pack(
        b"PS-X EXE",
        entry,
        0,
        load_address,
        len(image),
        stack,
        0,
        b"Sony Computer Entertainment Inc. for North America area",
    )
    output_path.write_bytes(header + image)


def main() -> None:
    parser = ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--stack", type=lambda value: int(value, 0),
                        default=0x801FFF00)
    args = parser.parse_args()

    try:
        convert(args.input, args.output, args.stack)
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()


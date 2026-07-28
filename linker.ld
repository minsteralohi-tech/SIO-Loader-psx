ENTRY(_start)

MEMORY {
	/*
	 * Keep the receiver above ordinary low-memory homebrew. Leave the last
	 * 4 KiB below 0x80200000 untouched for conventional application stacks.
	 */
	LOADER_RAM (rwx) : ORIGIN = 0x801E0000, LENGTH = 0x0001F000
}

SECTIONS {
	.loader_start = ORIGIN(LOADER_RAM);

	.text : ALIGN(4) {
		*(.text._start)
		*(.text .text.*)
	} > LOADER_RAM

	.rodata : ALIGN(4) {
		*(.rodata .rodata.*)
	} > LOADER_RAM

	.data : ALIGN(4) {
		_gp = ALIGN(16);
		*(.data .data.*)
		*(.sdata .sdata.*)
	} > LOADER_RAM

	.bss (NOLOAD) : ALIGN(4) {
		_bss_start = .;
		*(.sbss .sbss.*)
		*(.bss .bss.*)
		*(COMMON)
		. = ALIGN(16);
		_bss_end = .;
	} > LOADER_RAM

	_loader_end = .;

	/DISCARD/ : {
		*(.note.*)
		*(.comment)
		*(.MIPS.abiflags)
		*(.reginfo)
	}
}

ASSERT(_loader_end <= ORIGIN(LOADER_RAM) + LENGTH(LOADER_RAM),
	"standalone serial loader does not fit in reserved high RAM")

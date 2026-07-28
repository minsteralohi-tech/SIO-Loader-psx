#include <stdint.h>

#include "loader.h"
#include "serial.h"

#define HEADER_SIZE          2048u
#define CHUNK_SIZE           2048u
#define BYTE_TIMEOUT         4000000u
#define NEGOTIATION_TIMEOUT  4000000u
#define LOADER_PHYSICAL_BASE 0x001E0000u
#define RAM_PHYSICAL_END     0x00200000u
#define USER_RAM_MIN         0x00010000u

typedef struct {
	char magic[8];
	uint32_t reserved[2];
	uint32_t pc;
	uint32_t gp;
	uint32_t text_address;
	uint32_t text_size;
	uint32_t data_address;
	uint32_t data_size;
	uint32_t bss_address;
	uint32_t bss_size;
	uint32_t stack_base;
	uint32_t stack_offset;
} PsExeHeader;

extern __attribute__((noreturn)) void launch_exe(
	uint32_t pc, uint32_t gp, uint32_t sp
);

static uint8_t header_bytes[HEADER_SIZE] __attribute__((aligned(4)));

static int bytes_equal(const void *left, const void *right, uint32_t length) {
	const uint8_t *a = (const uint8_t *) left;
	const uint8_t *b = (const uint8_t *) right;

	for (uint32_t i = 0; i < length; i++) {
		if (a[i] != b[i])
			return 0;
	}
	return 1;
}

static int write_tag(const char tag[4]) {
	return serial_write(tag, 4, BYTE_TIMEOUT);
}

static int read_u32(uint32_t *output) {
	uint8_t bytes[4];

	if (!serial_read(bytes, 4, BYTE_TIMEOUT))
		return 0;

	*output =
		(uint32_t) bytes[0] |
		((uint32_t) bytes[1] << 8) |
		((uint32_t) bytes[2] << 16) |
		((uint32_t) bytes[3] << 24);
	return 1;
}

static int wait_for_sexe(void) {
	static const char command[4] = { 'S', 'E', 'X', 'E' };
	char window[4] = { 0, 0, 0, 0 };

	for (;;) {
		int value = serial_getc(SERIAL_TIMEOUT_FOREVER);
		window[0] = window[1];
		window[1] = window[2];
		window[2] = window[3];
		window[3] = (char) value;

		if (bytes_equal(window, command, 4))
			return 1;
	}
}

static uint32_t physical_address(uint32_t address) {
	return address & 0x1FFFFFFFu;
}

static int valid_range(uint32_t address, uint32_t size) {
	uint32_t start = physical_address(address);

	if (start < USER_RAM_MIN || start >= LOADER_PHYSICAL_BASE)
		return 0;
	if (size == 0 || size > LOADER_PHYSICAL_BASE - start)
		return 0;
	return 1;
}

static int overlaps_loader(uint32_t address, uint32_t size) {
	uint32_t start = physical_address(address);

	if (!size)
		return 0;
	if (start >= RAM_PHYSICAL_END || size > RAM_PHYSICAL_END - start)
		return 1;

	return start < RAM_PHYSICAL_END &&
		(start + size) > LOADER_PHYSICAL_BASE;
}

static void report_failure(const char *reason) {
	serial_write_text("\r\nLoader error: ");
	serial_write_text(reason);
	serial_write_text("\r\nNoPS V2 ready; send an EXE.\r\n");
	serial_drain();
}

static int receive_one(void) {
	static const char exe_magic[8] =
		{ 'P', 'S', '-', 'X', ' ', 'E', 'X', 'E' };
	char upgrade[4];
	uint32_t entry;
	uint32_t load_address;
	uint32_t load_size;
	uint32_t expected_checksum;

	wait_for_sexe();

	if (!write_tag("OKV2") ||
		!serial_read(upgrade, 4, NEGOTIATION_TIMEOUT) ||
		!bytes_equal(upgrade, "UPV2", 4) ||
		!write_tag("OKAY")) {
		report_failure("V2 negotiation timed out.");
		return 0;
	}

	if (!serial_read(header_bytes, HEADER_SIZE, BYTE_TIMEOUT) ||
		!read_u32(&entry) ||
		!read_u32(&load_address) ||
		!read_u32(&load_size) ||
		!read_u32(&expected_checksum)) {
		report_failure("EXE header or metadata timed out.");
		return 0;
	}

	const PsExeHeader *header = (const PsExeHeader *) header_bytes;
	uint32_t entry_physical = physical_address(entry);

	if (!bytes_equal(header->magic, exe_magic, 8)) {
		report_failure("bad PS-X EXE signature.");
		return 0;
	}
	if (entry != header->pc || load_address != header->text_address) {
		report_failure("NoPS metadata does not match the EXE header.");
		return 0;
	}
	if (!valid_range(load_address, load_size)) {
		report_failure("text range overlaps the resident loader.");
		return 0;
	}
	if (entry_physical < USER_RAM_MIN ||
		entry_physical >= LOADER_PHYSICAL_BASE) {
		report_failure("entry point overlaps reserved memory.");
		return 0;
	}
	if (overlaps_loader(header->bss_address, header->bss_size)) {
		report_failure("declared BSS overlaps the resident loader.");
		return 0;
	}

	/*
	 * Always receive through cached KSEG0. NoPS may supply a physical or
	 * uncached alias in the header, but normal PS-EXE execution expects KSEG0.
	 */
	volatile uint8_t *destination =
		(volatile uint8_t *)(0x80000000u | physical_address(load_address));
	uint32_t transferred = 0;
	uint32_t total_checksum = 0;

	while (transferred < load_size) {
		uint32_t remaining = load_size - transferred;
		uint32_t chunk_size = remaining < CHUNK_SIZE ? remaining : CHUNK_SIZE;

		for (;;) {
			uint32_t chunk_checksum = 0;

			for (uint32_t i = 0; i < chunk_size; i++) {
				int value = serial_getc(BYTE_TIMEOUT);
				if (value < 0) {
					report_failure("body transfer timed out.");
					return 0;
				}
				destination[transferred + i] = (uint8_t) value;
				chunk_checksum += (uint8_t) value;
			}

			uint32_t host_checksum;
			if (!write_tag("CHEK") || !read_u32(&host_checksum)) {
				report_failure("chunk checksum exchange timed out.");
				return 0;
			}
			if (host_checksum != chunk_checksum) {
				if (!write_tag("ERR!")) {
					report_failure("could not request chunk retry.");
					return 0;
				}
				continue;
			}

			total_checksum += chunk_checksum;
			transferred += chunk_size;

			if (!write_tag("MORE")) {
				report_failure("could not acknowledge chunk.");
				return 0;
			}
			break;
		}
	}

	/* Per-chunk verification implies this should only catch bad metadata. */
	if (total_checksum != expected_checksum) {
		report_failure("whole-body checksum mismatch.");
		return 0;
	}

	uint32_t stack = header->stack_base
		? header->stack_base + header->stack_offset
		: 0x801FFF00u;
	uint32_t cached_entry = 0x80000000u | entry_physical;

	launch_exe(cached_entry, header->gp, stack);
}

__attribute__((noreturn)) void loader_run(void) {
	for (;;) {
		(void) receive_one();
	}
}

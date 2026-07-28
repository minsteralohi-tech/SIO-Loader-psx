#include <stdint.h>

#include "serial.h"
#include "tty.h"

extern int bios_add_device(const void *dcb);
extern int bios_remove_device(const char *name);
extern int bios_open(const char *name, int mode);
extern int bios_close(int fd);

typedef struct {
	const char *name;
	uint32_t flags;
	uint32_t block_size;
	const char *description;
	void *init;
	void *open;
	void *action;
	void *close;
	void *ioctl;
	void *read;
	void *write;
	void *erase;
	void *undelete;
	void *first_file;
	void *next_file;
	void *format;
	void *deinit;
	void *check;
} DeviceControlBlock;

static int tty_stub(void) {
	return 0;
}

static int tty_action(void *request, int operation) {
	if (operation == 2) {
		const char *base = (const char *) request;
		const char *buffer = *(const char *const *)(base + 0x08);
		int length = *(const int *)(base + 0x0C);

		(void) serial_write(buffer, (uint32_t) length, 20002u);
		return length;
	}

	return 0;
}

static const char tty_name[] = "tty";
static const char tty_description[] = "SIO1_TTY";

static DeviceControlBlock tty_device = {
	.name = tty_name,
	.flags = 3,
	.block_size = 1,
	.description = tty_description,
	.init = (void *) tty_stub,
	.open = (void *) tty_stub,
	.action = (void *) tty_action,
	.close = (void *) tty_stub,
	.ioctl = (void *) tty_stub,
	.read = (void *) tty_stub,
	.write = (void *) tty_stub,
	.erase = (void *) tty_stub,
	.undelete = (void *) tty_stub,
	.first_file = (void *) tty_stub,
	.next_file = (void *) tty_stub,
	.format = (void *) tty_stub,
	.deinit = (void *) tty_stub,
	.check = (void *) tty_stub
};

static uint32_t disable_interrupts(void) {
	uint32_t status;

	__asm__ volatile("mfc0 %0, $12\nnop\n" : "=r"(status));
	__asm__ volatile("mtc0 %0, $12\nnop\n" :: "r"(status & ~1u));
	return status;
}

static void restore_interrupts(uint32_t status) {
	__asm__ volatile("mtc0 %0, $12\nnop\n" :: "r"(status));
}

void tty_install(void) {
	uint32_t status = disable_interrupts();

	(void) bios_close(0);
	(void) bios_close(1);
	(void) bios_remove_device(tty_name);
	(void) bios_add_device(&tty_device);
	(void) bios_open(tty_name, 2);
	(void) bios_open(tty_name, 1);

	restore_interrupts(status);
}


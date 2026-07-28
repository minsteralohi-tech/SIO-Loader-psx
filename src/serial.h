#pragma once

#include <stdint.h>

enum {
	SERIAL_TIMEOUT_FOREVER = 0
};

void serial_init(void);
void serial_drain(void);
int serial_getc(uint32_t timeout);
int serial_putc(uint8_t value, uint32_t timeout);
int serial_read(void *output, uint32_t length, uint32_t timeout);
int serial_write(const void *data, uint32_t length, uint32_t timeout);
void serial_write_text(const char *text);


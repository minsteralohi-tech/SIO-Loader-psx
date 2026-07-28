#include "serial.h"

#define SIO1_DATA (*(volatile uint8_t  *) 0xBF801050u)
#define SIO1_STAT (*(volatile uint8_t  *) 0xBF801054u)
#define SIO1_MODE (*(volatile uint16_t *) 0xBF801058u)
#define SIO1_CTRL (*(volatile uint16_t *) 0xBF80105Au)
#define SIO1_BAUD (*(volatile uint16_t *) 0xBF80105Eu)

#define SIO_STAT_TX_READY 0x05u
#define SIO_STAT_RX_READY 0x02u
#define SIO_CTRL_ACK      0x0010u

#define TEXT_BYTE_TIMEOUT 20002u

void serial_init(void) {
	SIO1_CTRL = 0x0040u;
	SIO1_BAUD = 0x0012u;
	SIO1_MODE = 0x00CEu;
	SIO1_CTRL = 0x0005u;
}

static uint8_t take_byte(void) {
	/* UniROM acknowledges the receive state before reading the data byte. */
	SIO1_CTRL |= SIO_CTRL_ACK;
	return SIO1_DATA;
}

void serial_drain(void) {
	uint32_t guard = 4096;

	while ((SIO1_STAT & SIO_STAT_RX_READY) && --guard)
		(void) take_byte();

	SIO1_CTRL = 0x0005u | SIO_CTRL_ACK;
}

int serial_getc(uint32_t timeout) {
	while (!(SIO1_STAT & SIO_STAT_RX_READY)) {
		if (timeout && --timeout == 0)
			return -1;
	}

	return (int) take_byte();
}

int serial_putc(uint8_t value, uint32_t timeout) {
	while (!(SIO1_STAT & SIO_STAT_TX_READY)) {
		if (timeout && --timeout == 0)
			return 0;
	}

	SIO1_DATA = value;
	return 1;
}

int serial_read(void *output, uint32_t length, uint32_t timeout) {
	uint8_t *bytes = (uint8_t *) output;

	for (uint32_t i = 0; i < length; i++) {
		int value = serial_getc(timeout);
		if (value < 0)
			return 0;
		bytes[i] = (uint8_t) value;
	}

	return 1;
}

int serial_write(const void *data, uint32_t length, uint32_t timeout) {
	const uint8_t *bytes = (const uint8_t *) data;

	for (uint32_t i = 0; i < length; i++) {
		if (!serial_putc(bytes[i], timeout))
			return 0;
	}

	return 1;
}

void serial_write_text(const char *text) {
	while (*text)
		(void) serial_putc((uint8_t) *text++, TEXT_BYTE_TIMEOUT);
}


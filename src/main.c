#include "loader.h"
#include "serial.h"
#include "tty.h"

int main(void) {
	serial_init();
	tty_install();
	serial_drain();

	serial_write_text("\r\nPSX Serial Loader Standalone\r\n");
	serial_write_text("NoPS V2 ready; send an EXE.\r\n");

	loader_run();
}


.set noreorder
.set noat

.section .text.bios_calls, "ax", @progbits

.macro bios_b0 name, number
.global \name
.type \name, @function
\name:
	li      $t2, 0xB0
	jr      $t2
	li      $t1, \number
.size \name, . - \name
.endm

bios_b0 bios_add_device,    0x47
bios_b0 bios_remove_device, 0x48
bios_b0 bios_open,          0x32
bios_b0 bios_close,         0x36


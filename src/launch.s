.set noreorder
.set noat

.section .text.launch_exe, "ax", @progbits
.global launch_exe
.type launch_exe, @function

/*
 * a0 = entry PC, a1 = initial GP, a2 = initial SP.
 * Save them in callee-saved registers because the BIOS FlushCache call may
 * clobber all argument registers.
 */
launch_exe:
	move    $s0, $a0
	move    $s1, $a1
	move    $s2, $a2

	/* Disable CPU interrupts before the final handoff. */
	mfc0    $t0, $12
	nop
	li      $t1, -2
	and     $t0, $t0, $t1
	mtc0    $t0, $12
	nop

	/* BIOS A0(0x44): FlushCache. */
	li      $t1, 0x44
	li      $t2, 0xA0
	jalr    $t2
	nop

	move    $gp, $s1
	move    $sp, $s2
	move    $a0, $zero
	move    $a1, $zero
	jr      $s0
	nop

.size launch_exe, . - launch_exe

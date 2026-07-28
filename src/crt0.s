.set noreorder

.set STACK_SIZE, 4096

.section .text._start, "ax", @progbits
.global _start
.type _start, @function

_start:
	la      $gp, _gp
	la      $sp, loader_stack
	addiu   $sp, $sp, STACK_SIZE - 16

	/* Clear all zero-initialized storage without requiring libc. */
	la      $t0, _bss_start
	la      $t1, _bss_end
1:
	beq     $t0, $t1, 2f
	nop
	sw      $zero, 0($t0)
	addiu   $t0, $t0, 4
	b       1b
	nop

2:
	move    $a0, $zero
	move    $a1, $zero
	jal     main
	nop

3:
	b       3b
	nop

.size _start, . - _start

.section .bss.loader_stack, "aw", @nobits
.balign 16
loader_stack:
	.space STACK_SIZE


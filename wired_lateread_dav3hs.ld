/* Tail-Flash -> RAM Linker Script for DeathAdder V3 HyperSpeed (00C5/00C4, v1.10.01_r1)
 * Wired USB 1 kHz SOF Adaptive Late-Read Engine.
 *
 * Verified Flash & SRAM Map (nRF52840, 1 MB Flash, 256 KB SRAM 0x20000000..0x20040000):
 *   Flash 0x00010000..0x00026DC4 (93,636 B) : Stock Dev2 image (untouched)
 *   Scatter Entry 1 @ 0x000168F4            : src=0x00016B88, dst=0x20020000, len=0x1023C (memcpy)
 *   Flash 0x00026DC8..0x00027DC8            : Tail Wired Late-Read Engine (blank Flash)
 *   RAM   0x20030240..0x20031240            : Auto-copied by stock __scatterload Entry 1
 *   RAM   0x2003F000                        : Existing hook_0b86_dav3hs PERSIST_RAM
 *   RAM   0x2003F400 (48 B)                 : wl_state_t (wired late-read state)
 */
MEMORY
{
    TAIL (rx) : ORIGIN = 0x20030240, LENGTH = 0x1000
}

SECTIONS
{
    .text : {
        KEEP(*(.text.wl.entry))
        *(.text.wl)
        KEEP(*(.text.wlcmd.entry))
        *(.text.wlcmd)
        *(.text*)
        *(.rodata*)
    } > TAIL

    /DISCARD/ : {
        *(.ARM.exidx*)
        *(.ARM.attributes*)
        *(.comment*)
        *(.data*)
        *(.bss*)
    }
}

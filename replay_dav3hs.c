/* DeathAdder V3 HyperSpeed (00C5/00C4, v1.10.01_r1 Dev2) post-mode-tail persistent replay.
 * Installed in compacted M0 cave (0x17D94..0x17EEA). All 4 mode tables (M0..M3) tail-call
 * post_mode_tail(reg, val) instead of STOCK_SPI_WRITE(reg, val).
 * 1. Calls STOCK_SPI_WRITE(reg, val) first (exact stock tail write).
 * 2. If PERSIST_RAM has valid double-magic and 0 < count <= 16, replays all (bank, reg, val) entries
 *    and restores Bank 0 after each non-zero bank write.
 * Offline Unicorn simulation only. No hardware/flashing claims.
 */
#include <stdint.h>

#define PERSIST_RAM_BASE ((volatile uint32_t *)0x2003F000u)
#define PERSIST_MAGIC1   0x44334853u /* "D3HS" */
#define PERSIST_MAGIC2   0xB9CCB7ACu /* paired persist magic2 (consistent across hook/replay/test) */
#define PERSIST_MAX      16u

typedef void (*spi_write_fn)(uint32_t reg, uint32_t val);

#define STOCK_SPI_WRITE  ((spi_write_fn)0x00023449u)

void post_mode_tail(uint32_t tail_reg, uint32_t tail_val) {
    STOCK_SPI_WRITE(tail_reg, tail_val);

    volatile uint32_t *ram = PERSIST_RAM_BASE;
    if (ram[0] != PERSIST_MAGIC1 || ram[1] != PERSIST_MAGIC2) {
        return;
    }
    uint32_t cnt = ram[2];
    if (cnt == 0u || cnt > PERSIST_MAX) {
        return;
    }

    for (uint32_t i = 0u; i < cnt; i++) {
        uint32_t entry = ram[3u + i];
        uint8_t bank = (uint8_t)((entry >> 16) & 0xFFu);
        uint8_t reg  = (uint8_t)((entry >> 8) & 0xFFu);
        uint8_t val  = (uint8_t)(entry & 0xFFu);

        if (bank > 0x18u || reg >= 0x7Fu) {
            if (bank) {
                STOCK_SPI_WRITE(0x7Fu, 0u);
            }
            continue;
        }
        if (bank != 0u) {
            STOCK_SPI_WRITE(0x7Fu, bank);
        }
        STOCK_SPI_WRITE(reg, val);
        if (bank != 0u) {
            STOCK_SPI_WRITE(0x7Fu, 0u);
        }
    }
}

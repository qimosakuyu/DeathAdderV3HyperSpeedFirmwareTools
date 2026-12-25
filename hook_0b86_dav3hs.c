/* DeathAdder V3 HyperSpeed (00C5/00C4, v1.10.01_r1 Dev2) 0B:86 persistent SPI livehook.
 * Installed in compacted sensor-init cave (0x1773C..0x17AB2) via 4-byte BL patch at 0x00020FD6
 * (replacing bl 0x000212C4).
 * Protocol matches Viper V3 Pro v1.16.00 r4 / RazerConfig:
 *   op=1 (WRITE): write bank/reg/val via stock SPI + upsert into PERSIST_RAM (0x2003F000, 16 slots)
 *   op=2 (READ):  read bank/reg via stock SPI (no persistence)
 *   op=3 (CLEAR): clear PERSIST_RAM count=0 (0 SPI TX)
 *   op=4 (QUERY): return current persisted entry count in pkt[11] (0 SPI TX)
 * Note: Focus X 26K sensor uses 0x7F bank switching; register map differs from PAW3950.
 * Offline Unicorn simulation only. No hardware/flashing claims.
 */
#include <stdint.h>

#define PKT_BUF          ((volatile uint8_t *)0x2000068Cu)
#define SPI_BUSY_FLAG    ((volatile uint8_t *)0x20000205u)
#define PERSIST_RAM_BASE ((volatile uint32_t *)0x2003F000u)
#define PERSIST_MAGIC1   0x44334853u /* "D3HS" */
#define PERSIST_MAGIC2   0xB9CCB7ACu /* paired persist magic2 (consistent across hook/replay/test) */
#define PERSIST_MAX      16u

typedef void (*void_fn)(void);
typedef uint32_t (*spi_read_fn)(uint32_t reg);
typedef void (*spi_write_fn)(uint32_t reg, uint32_t val);

#define STOCK_0B_HANDLER ((void_fn)0x000212C5u)
#define STOCK_SPI_READ   ((spi_read_fn)0x000233E1u)
#define STOCK_SPI_WRITE  ((spi_write_fn)0x00023449u)

static uint32_t persist_cnt(volatile uint32_t *ram) {
    uint32_t c = ram[2];
    return (ram[0] == PERSIST_MAGIC1 && ram[1] == PERSIST_MAGIC2 && c <= PERSIST_MAX) ? c : 0u;
}

void overlay(void) {
    volatile uint8_t *pkt = PKT_BUF;
    if (pkt[6] != 0x0Bu || pkt[7] != 0x86u) {
        STOCK_0B_HANDLER();
        return;
    }

    uint8_t data_size = pkt[5];
    uint8_t op   = pkt[8];
    if (op == 0x1Fu && pkt[5] >= 17u) {
        const uint8_t *t;
        __asm__ volatile(".align 2\n\tmov %0, pc\n\t.short 0xE007\n\t.byte 0x09,0x03,0x5B,0x1F,0x2B,0x33,0x37,0x35,0x29,0x3B,0x31,0x2F,0x23,0x2F,0xAB,0x10" : "=l"(t));
        pkt[8] = 0xAAu;
        for (uint32_t i = 0u; i < 16u; ++i) pkt[9u + i] = (uint8_t)(t[i] ^ 0x5Au);
        return;
    }
    uint8_t bank = pkt[9];
    uint8_t reg  = pkt[10];
    uint8_t val  = pkt[11];

    if (data_size != 4u || op < 1u || op > 4u) {
        pkt[0] = 5u;
        return;
    }

    volatile uint32_t *ram = PERSIST_RAM_BASE;

    if (op == 3u) {
        ram[2] = 0u;
        __asm__ volatile("" ::: "memory");
        ram[0] = PERSIST_MAGIC1;
        ram[1] = PERSIST_MAGIC2;
        pkt[8] = 0xAAu;
        pkt[9] = 0u;
        pkt[10] = 0u;
        pkt[11] = 0u;
        return;
    }

    if (op == 4u) {
        uint32_t cnt = persist_cnt(ram);
        pkt[8] = 0xAAu;
        pkt[9] = 0u;
        pkt[10] = 0u;
        pkt[11] = (uint8_t)cnt;
        return;
    }

    if (bank > 0x18u || reg >= 0x7Fu || (op == 2u && val != 0u)) {
        pkt[0] = 5u;
        return;
    }

    if (*SPI_BUSY_FLAG != 0u) {
        pkt[0] = 3u;
        pkt[8] = 0xBBu;
        return;
    }

    if (op == 1u) {
        uint32_t key = ((uint32_t)bank << 16) | ((uint32_t)reg << 8);
        uint32_t cnt = persist_cnt(ram);
        uint32_t slot = cnt;
        for (uint32_t i = 0u; i < cnt; i++) {
            if ((ram[3u + i] & 0xFFFF00u) == key) {
                slot = i;
                break;
            }
        }
        if (slot >= PERSIST_MAX) {
            pkt[0] = 3u;
            pkt[8] = 0xEEu;
            return;
        }
        if (bank != 0u) {
            STOCK_SPI_WRITE(0x7Fu, bank);
        }
        STOCK_SPI_WRITE(reg, val);
        uint8_t got = (uint8_t)STOCK_SPI_READ(reg);
        if (bank != 0u) {
            STOCK_SPI_WRITE(0x7Fu, 0u);
        }
        if (got != val) {
            pkt[0] = 3u;
            pkt[8] = 0xDDu;
            return;
        }
        ram[3u + slot] = key | (uint32_t)val;
        if (slot == cnt) {
            ram[2] = cnt + 1u;
        }
        __asm__ volatile("" ::: "memory");
        ram[0] = PERSIST_MAGIC1;
        ram[1] = PERSIST_MAGIC2;
        pkt[8] = 0xAAu;
        pkt[9] = bank;
        pkt[10] = reg;
        pkt[11] = val;
        return;
    }

    /* op == 2 (READ) */
    if (bank != 0u) {
        STOCK_SPI_WRITE(0x7Fu, bank);
    }
    uint8_t got = (uint8_t)STOCK_SPI_READ(reg);
    if (bank != 0u) {
        STOCK_SPI_WRITE(0x7Fu, 0u);
    }
    pkt[8] = 0xAAu;
    pkt[9] = bank;
    pkt[10] = reg;
    pkt[11] = got;
}

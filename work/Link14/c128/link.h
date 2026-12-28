#ifndef LINK_128_H
#define LINK_128_H
#include <stdint.h>
/* One request at a time. Status 0 = success. Read returns 0 bytes when idle. */
extern uint8_t link_data[256],link_wifi;
extern uint16_t link_size,link_pages;
uint8_t link_init(void);
uint8_t link_ping(void);
uint8_t link_info(void);
uint8_t link_put(uint16_t page);
uint8_t link_get(uint16_t page);
uint8_t link_open(const uint8_t *ip,uint16_t port);
uint8_t link_write(uint16_t n);
uint8_t link_read(void);
uint8_t link_close(void);
void link_end(void);
#endif

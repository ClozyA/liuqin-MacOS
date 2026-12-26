// SPDX-License-Identifier: MIT
// liuqin r103 panel transform: physical (column,row) = (height-1-y,x).
// Read short contiguous source spans and write full 64-byte bursts to the GOP.
static bool liuqinLandscapeCopy(volatile uint8_t *dst, uint64_t dstBytes, uint64_t dstStride,
                                const uint8_t *src, uint64_t srcBytes, uint64_t srcStride,
                                uint32_t width, uint32_t height, bool half, const uint8_t *table) {
    const unsigned pixel = half ? 8 : 4;
    if (!dst || !src || (half && !table) || !width || !height || width > 16384 || height > 16384 ||
        ((uintptr_t(src) | srcStride) & (pixel-1)) || ((uintptr_t(dst) | dstStride) & 3) ||
        srcStride < uint64_t(width)*pixel || dstStride < uint64_t(height)*4 ||
        srcStride > srcBytes/height || dstStride > dstBytes/width) return false;
    uint32_t tile[8][16];
    for (uint32_t col=0; col<height; col+=16) {
        const uint32_t rows = height-col < 16 ? height-col : 16;
        for (uint32_t x=0; x<width; x+=8) {
            const uint32_t n = width-x < 8 ? width-x : 8;
            for (uint32_t j=0; j<rows; ++j) {
                const uint8_t *row=src+(height-1-col-j)*srcStride+x*pixel;
                if (half) {
                    const auto *p=reinterpret_cast<const uint64_t *>(row);
                    for (uint32_t i=0; i<n; ++i) {
                        const uint64_t v=p[i];
                        const uint16_t r=uint16_t(v), g=uint16_t(v>>16), b=uint16_t(v>>32);
                        tile[i][j]=0xff000000u | ((r&0x8000)?0u:uint32_t(table[r])<<16) |
                                   ((g&0x8000)?0u:uint32_t(table[g])<<8) | ((b&0x8000)?0u:table[b]);
                    }
                } else {
                    const auto *p=reinterpret_cast<const uint32_t *>(row);
                    for (uint32_t i=0; i<n; ++i) tile[i][j]=p[i]|0xff000000u;
                }
            }
            for (uint32_t i=0; i<n; ++i) {
                auto *out=reinterpret_cast<volatile uint32_t *>(dst+(x+i)*dstStride)+col;
                for (uint32_t j=0; j<rows; ++j) out[j]=tile[i][j];
            }
        }
    }
    return true;
}

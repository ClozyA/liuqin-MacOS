#include <cstdint>
#include <cstddef>
#include <cstring>
#include <cstdio>
#include <vector>
#include <string>
static const size_t kDataMax = 4096 * 64;
static const int kIOReturnSuccess = 0;
struct Sha { uint8_t x[32]; };
typedef Sha SHA256_CTX;
static void SHA256_Init(SHA256_CTX *) {}
static void SHA256_Update(SHA256_CTX *, const void *, size_t) {}
static void SHA256_Final(uint8_t *, SHA256_CTX *) {}
struct Diag { const char *stage = ""; uint64_t first=0,last=0; uint32_t magic0=0,magic1=0,manifest=0,windows=0; };
static Diag gRootDiagnostic;
static std::vector<uint8_t> disk; // 4096-byte LBA image
static int hostRead4k(int lun, uint64_t lba, uint32_t blocks, void *dst) {
  if (lun || lba + blocks > disk.size() / 4096) return 1;
  memcpy(dst, disk.data() + lba * 4096, blocks * 4096);
  return 0;
}
#include "RootLayout.h"
static uint32_t lcrc(const uint8_t *d, size_t n, bool header = false) {
  uint32_t crc = 0xffffffffU;
  for (size_t i = 0; i < n; ++i) { crc ^= header && i >= 16 && i < 20 ? 0 : d[i];
    for (int b = 0; b < 8; ++b) crc = (crc >> 1) ^ (0xedb88320U & (0U - (crc & 1))); }
  return ~crc;
}
static void put32(uint8_t *p, uint32_t v) { memcpy(p, &v, 4); }
static void put64(uint8_t *p, uint64_t v) { memcpy(p, &v, 8); }
static void entry(uint8_t *e, const char *name, uint64_t first, uint64_t last) {
  for (int i = 0; i < 16; ++i) e[i] = 1;
  put64(e + 32, first); put64(e + 40, last);
  for (size_t i = 0; name[i]; ++i) { e[56 + 2 * i] = (uint8_t)name[i]; e[57 + 2 * i] = 0; }
}
int main() {
  const uint64_t n = 4096; disk.assign(n * 4096, 0);
  // GPT: entries at LBA 2 covering LBA 34..4093; userdata 100..499, hfs 500..3999.
  put64(disk.data() + 4096 + 24, 1); put64(disk.data() + 4096 + 32, n - 1);
  put64(disk.data() + 4096 + 40, 34); put64(disk.data() + 4096 + 48, n - 34);
  put64(disk.data() + 4096 + 72, 2); put32(disk.data() + 4096 + 80, 128); put32(disk.data() + 4096 + 84, 128);
  uint8_t *ents = disk.data() + 2 * 4096;
  entry(ents + 0 * 128, "userdata", 100, 499);
  entry(ents + 1 * 128, "hfs", 500, 3999);
  put32(disk.data() + 4096 + 88, lcrc(ents, 128 * 128));
  put32(disk.data() + 4096 + 12, 92);
  put32(disk.data() + 4096 + 16, lcrc(disk.data() + 4096, 92, true));
  uint8_t *h = disk.data() + 4096;
  memcpy(h, "EFI PART", 8); put32(h + 8, 0x10000); put32(h + 12, 92);
  put64(h + 24, 1); put64(h + 32, n - 1); put64(h + 40, 34); put64(h + 48, n - 34);
  put64(h + 72, 2); put32(h + 80, 128); put32(h + 84, 128);
  put32(h + 88, lcrc(ents, 128 * 128)); put32(h + 16, lcrc(h, 92, true));
  put32(disk.data() + 100 * 4096, 0x11112222); put32(disk.data() + 100 * 4096 + 4, 0x33334444);
  put32(disk.data() + 500 * 4096, 0x55556666); put32(disk.data() + 500 * 4096 + 4, 0x77778888);
  RootLayout l; const char *why = "";
  if (!findRootLayout(&l, &why)) { printf("default failed: %s\n", why); return 1; }
  if (l.userdataFirst != 100 || l.userdataLast != 499 || l.magic0 != 0x11112222) return puts("default mismatch"), 2;
  if (!findRootLayout(&l, &why, "hfs")) { printf("hfs failed: %s\n", why); return 3; }
  if (l.userdataFirst != 500 || l.userdataLast != 3999 || l.magic0 != 0x55556666 || l.manifestStatus != 1) return puts("hfs mismatch"), 4;
  if (findRootLayout(&l, &why, "user")) return puts("prefix incorrectly matched"), 5;
  if (findRootLayout(&l, &why, "userdataX")) return puts("longer name incorrectly matched"), 6;
  if (findRootLayout(&l, &why, "")) return puts("empty name accepted"), 7;
  char toolong[40]; memset(toolong, 'a', 32); toolong[32] = 0;
  if (findRootLayout(&l, &why, toolong)) return puts("too-long name accepted"), 8;
  if (strcmp(why, "invalid root partition name") != 0) return puts("wrong invalid-name reason"), 9;
  if (findRootLayout(&l, &why, "nosuch")) { return puts("missing partition found"), 10; }
  if (strcmp(why, "no root partition") != 0) return puts("wrong missing reason"), 11;
  puts("RootLayout host test PASS: default=userdata, ufsroot=hfs, rejects prefix/empty/long/missing");
  return 0;
}

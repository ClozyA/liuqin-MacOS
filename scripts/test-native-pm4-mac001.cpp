#include "pm4_a740/ib_writer.hpp"
#include <cassert>
#include <cstdio>
using namespace nm::pm4;
int main() {
    for (uint32_t chip : {NM_ADRENO730V3_CHIP_ID, NM_ADRENO740_CHIP_ID}) {
        IbLimits limits{};
        limits.chip_id = chip;
        IbWriter writer(limits);
        assert(writer.ensure_budget(16, 0, 0, 0) == NM_EMIT_OK);
        SegmentedBatch result;
        assert(writer.finish(result) == NM_EMIT_OK);
        assert(result.segments.size() == 1);
        if (chip == NM_ADRENO740_CHIP_ID) {
            assert(result.ib2_patches.empty());
            continue;
        }
        assert(result.ib2_patches.size() == 1);
        const auto &patch = result.ib2_patches.front();
        const size_t pos = patch.ib1_word_offset;
        assert(pos > 0 && pos + 6 < result.words.size());
        assert(result.words[pos - 1] == 0x48a9b402);
        assert(result.words[pos] == 0 && result.words[pos + 1] == 0);
        assert(result.words[pos + 2] == pm4_pkt7_hdr(CP_EXEC_CS, 4));
        assert(result.words[pos + 4] == 12);
        assert(patch.ib2_word_count == 10 && result.ib2_words.size() == 10);
        assert(result.ib2_words.back() == 0x03000000);
        printf("A730v3 preamble + epilogue: %zu words; shader relocation at %zu\n", result.words.size(), pos);
    }
}

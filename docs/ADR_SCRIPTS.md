# Script Architecture Decision Records (ADRs)

Extracted from inline comments in `skill/ai-image-production/scripts/image_qa_kit.py` to keep production code concise while preserving non-obvious QA invariants.

## `image_qa_kit.py`

### ADR-I01: Three-ring purity check for `white_bg_main`
- **Location**: border purity check (`role == "white_bg_main"`)
- **Decision**: Evaluate all three border views: the composited border `ring`, the `opaque_ring` subset, and the non-zero-alpha `raw_rgb_ring[raw_alpha_ring > 0]` pixels.
- **Rationale**: Checking only composited pixels lets semi-transparent gray border pixels blend toward white and bypass `WHITE_BG_IMPURE`.

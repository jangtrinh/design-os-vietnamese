# Changelog (`CHANGELOG.md`)

All notable changes to `design-os-vietnamese` are documented in this file.

## [Unreleased]

## [5.3.1] — 2026-12-26

### Changed
- `register-matrix.md` calls the `eng-readme` surface “Public READMEs”, in `shared/` and in all 16 skills. The register covers any public README, whatever its license.

### Fixed
- **Skill descriptions over 1,024 characters**: `vietnamese-education-copy`, `vietnamese-legal-contracts`, `vietnamese-finance-copy` and `vietnamese-healthcare-copy` were longer than the skill format allows. They are shorter and keep every law and circular number and every register name. A test checks the length for all 16 skills.
- **Evidence quotes**: four quotes in the knowledge pack were too short to check a claim against. They now carry the full line of the frozen source, and a test keeps every quote at 6 words and 30 characters or more.

## [5.3.0] — 2026-12-25

### Changed
- README and site: new design-standard cover and flow images, social preview, FREE-only wording, corrected counts (270 tests, 126 anchors, 139 rules).
- CI runs on `ubuntu-24.04` so Python 3.9 still installs. `ubuntu-latest` (26.04) has no 3.9 build.
- Vietnamese page: 139 rules (30 core, 109 domain) and the same social preview as the English page.
- Public counts: 139 rules, 126 anchors, 16 skills, 270 tests. Removed the unused Vietnamese social image.
- Test wording says 270 tests plus 489 domain pairs and 86 context pairs.

### Fixed
- **Input that was never read is no longer "clean"**: `vi-validate-copy` and `vi-font-coverage` exit 2 when a path does not exist, even next to good files. A file, stdin or `--output` source that is not UTF-8 is reported (`IO001`, or exit 2 in the font checker) instead of being skipped or crashing. `vi-i18n-parity` refuses to pair an `.xcstrings` catalog with another format, and reads the second of two `.xcstrings` files instead of ignoring it.
- **`vi-font-coverage Font.ttf` checks the font**: the documented command read the font file as text and answered "clean" for fonts with no Vietnamese glyph. Fonts, and `--from-css` or `--font-file` without copy, are now checked against all 135 required characters. `.woff`, `.woff2`, `.eot`, `.ttc` and `.otc` are refused with the next step, and a damaged font is an error.
- **`ENC001` on correct uppercase text**: “CỘNG HOÀ XÃ HỘI”, “ĐÃ LÊN” and “NHẬP MÃ” were reported as mojibake, while garbled “nhà”, “về” and “giờ” passed. The pattern is now built from the 134 Vietnamese letters.
- **`NUM001`–`NUM004` on code**: in `.css`, `.html`, `.vue`, `.svelte`, `.json` and `.xcstrings` files, style sheets, scripts, SVG paths, attributes and JSON arrays are no longer read as copy. Visible text, readable attributes, JSON strings and Vietnamese strings in scripts still are.
- **Pre-commit hooks**: `validate-copy` and `check-font-coverage` run on the file types a directory scan covers, plus `.xcstrings` for `validate-copy`, not on every text file (`.py` and `.csv` are left alone).
- **Slow domain rules on large files**: five engines searched the whole document once per line. With `--domain all`, a 4,000-line HTML page took over 50 seconds and now takes about 8.
- **`I18N003` misses**: `%lld`, `%02d`, `%5.2f`, `%,d`, `%-10s` and similar formats were not compared. “%@” now equals “%1$@”, and a changed count or order of arguments is reported.
- **`NUM001` false positive on `0,xxx` decimals**: `NUM_COMMA_GROUP_RE` now requires a non-leading-zero first digit (`[1-9]\d{0,2}`), so Vietnamese 3-decimal values like `0,005` or `0,336` are no longer flagged as English thousands separators while `1,250` and `1,250,000` still fail.
- **`PLAIN007` and `PLAIN001` on Markdown link URLs**: `plain_tone.py` now strips Markdown link targets (`](url)`) of equal length before counting prose parentheses and words, preserving exact error columns.
- **`PLAIN004` literal-grammar guard**: added narrow follower guards for `nhìn chung một/về/hướng` and `một cách để/làm/khác/...` so idiomatic Vietnamese prose stays clean while genuine fillers still warn.
- **`PRO002` false positive on `con`**: registers that forbid the child pronoun (`eng-impersonal`, `edu-uni`, `edu-parent`, `gov-admin`) flagged `con` in `con số`, `con trỏ`, `thư mục con` and `tiến trình con`. The compound guard now skips `con` as a classifier and as a "child/sub-" suffix; `con` addressing the reader is still flagged. Documented in `register-matrix.md` §5, covered by a new test.

### Added
- **30 tech, AI, and voice-over calques + 15 glossary entries**: expanded `shared/references/banned-phrases.md` (9 `error`, 21 `warn`) and `skills/vietnamese-tech-writing/references/glossary.md` (15 rows) from recent video scripts, enterprise AI reports (`tác tử ai`, `kho vết`, `kho vector`, `khung lập trình agent`, `cổng dừng`, `lát cắt dọc`), and game/engineering prose, with `tests/test_vo_calque_rules.py`.
- **JS `Intl` & data-visualization locale traps** (`shared/references/locale-formatting.md`): documented the `vi-VN` 4-digit year grouping trap (`2.024`), short `day+month` hyphen trap (`23-09`), and D3 `formatLocale` / scale conventions.
- **Data-story figures and 4 voice-over rules** (`shared/references/long-form-and-voice-over.md`): added §3b covering chart chrome, explicit data-gap labeling, consistent rounding, and 2025 administrative rename notes; extended §4 with rules 10–13 (no phonetic tech units, no TTS stage tags/ALL-CAPS/clichés, no costume dialect in narration, and video-clock pause bounds).
- **`long-form-and-voice-over.md`** (shared, synced to every skill): rules for articles, explainers, data stories and voice-over scripts that the validator cannot see. Covers the shape of a piece (title carries the thesis, deck, concrete opening, caveats next to their numbers, exact credits for generated media), ten sentence rules with before/after pairs (full-sentence headings and labels, a doer in every sentence, colons only for lists and quotes, real connectives, no English frames, short-then-long rhythm, named referents, sharp numbers, terms explained at first use, trade terms kept in English), nine voice-over rules (explain rather than telegraph, length follows the explanation, one linked idea per beat, no repeated phrase across beats, rounded spoken numbers, softened slang, text-to-speech spelling, speech-to-text check) and the steps of a clarity pass. Linked from `vietnamese-tech-writing` (new section 8) and `vietnamese-media-journalism-pr`. Evidence class `proposed`.
- **`CAL001` — calques from real copy**: 10 literal table rows (`viết ra giấy`, `nằm trên đường đi`, `đặt lên đường đi`, `giết process`, `giết tiến trình`, `lần thử mù`, `khớp với danh tính`, `onboard được lên`, `onboard vào`, `được giấu khỏi`) and 10 context-restricted patterns that emit `WARN` only in the abstract sense (`chạy trên 1 hệ thống`, sentence-initial `đổi lại vậy`, `có mặt` for a thing, `giữ vững` + quality or rules, `đứng trên` for priority, `nằm trong` for state or logic, `không thương lượng` for a standard, `sống cùng bài toán`, `dòng chảy` for a process, `N trên M` as a ratio). Legitimate uses (`có mặt ở buổi họp`, `giữ vững tinh thần`, `giá không thương lượng`, `dòng chảy của sông`, `Với mình, đổi lại vậy vẫn đáng`, `nhà trên đường Lê Lợi`) stay clean.
- **`SYN001` — 5 new patterns**: `chỉ vì … nên là`, `không … được mà không`, `trạng thái/luật/logic/quy tắc nằm trong/ở`, `bắt đầu/kết thúc bằng việc`, `ai cần … thì bị`.
- **`CAL002`** (`WARN`, heuristic): two or more abstract nouns (`đường đi`, `dòng chảy`, `danh tính`, `vị trí`, `tầng`) on physical verbs (`nằm`, `đứng`, `đặt`, `giữ`, `mang`, `đi`) in one sentence with no concrete object. Disabled by the casual chat presets, like `CAL001` and `SYN001`. `--strict` still exits non-zero on any warning, `CAL002` included.
- **Plain-tone rules `PLAIN001`–`PLAIN007`**: prose that passes every mechanical check can still read as long-winded and machine-written. New rules flag a sentence over 25 words (`--max-sentence-words N`), audit labels left in prose (`FACT`, `INFERENCE`, `ASSUMPTION`, `UNKNOWN`), meta openers (`Bản đánh giá này`, `Phần mới:`, `Lưu ý:`, `Hệ quả:`), filler (`điều này`, `nhìn chung`, `đáng chú ý`, `một cách`, `thực hiện`, `tiến hành`), `không chỉ … mà còn` in one sentence, spaced dash asides, and more than two parentheses in one sentence. Warnings by default; errors under `--context doc-for-executives`; switched off by the casual chat presets `chat-close-friend` and `chat-colleague`; `--strict` still fails on any warning. They run on `.md`, `.mdx`, `.markdown`, `.txt` and stdin only, ignore code, URLs, headings, tables, quoted lines and sentences with no Vietnamese letter, and respect `vlc-disable`. The phrase list is a table in the new `shared/references/plain-vietnamese.md` (synced to every skill) with before/after pairs that the tests execute; the logic lives in the new `shared/scripts/plain_tone.py`.
- **Reading check** (`plain-vietnamese.md` §6): four questions no rule can answer (heading is a claim, caption informs, terms explained at first use, spoken text is said rather than read), each with a before/after pair, plus how to run the check with a second reader.
- `tests/test_plain_tone_rules.py`: each rule on a bad and a good sample, code masking, `vlc-disable`, severity by context, the phrase table, and the reference page examples.
- `tests/test_calque_rules_opc.py`: positive fixtures, must-stay-clean fixtures and per-rule severity checks for the rules above.

## [5.2.0] — 2026-10-29

### Added
- **Writing context (`--context <preset>`)**: a new dimension for one person writing to a specific person, next to `--register` (organisation to customer). Ten presets (`chat-close-friend`, `chat-colleague`, `chat-to-manager`, `email-to-manager`, `email-to-colleague`, `email-to-team`, `email-to-client`, `job-application`, `doc-for-executives`, `doc-for-engineers`) are bundles over five facets in the new `shared/references/context-matrix.md`, synced to every skill. New rules `CTX001`–`CTX005` (forbidden address terms, missing politeness particle, chat abbreviations, missing email greeting/sign-off, missing executive summary). Casual chat presets relax rules that do not suit them (`DIA001`, `CAL001`, `LAW001`, `SYN001`, `NUM004`, `TONE001`, plus `NUM002` for `chat-close-friend` only) while keeping `NFC001`, `ENC001` and `PRO001`. Logic lives in the new `shared/scripts/writing_context.py`, `context_matrix.py` and `context_suggestion.py`, loaded by file path from the repo script, every skill copy and the installed wheel. Presets and word lists are marked `proposed` (convention, not statute).
- Without `--context`, the linter may print one stderr hint (never a finding, never in `--json` stdout, never an exit-code change) when strong signals appear, for example `Kính gửi anh/chị` plus `Em xin…`.
- `evals/contexts/pairs.jsonl`: bad/good pairs for all ten presets plus must-stay-clean casual texts, run by `tests/test_writing_context.py`.
- **Installable console commands**: `pip install` / `uvx` now provides `vi-validate-copy`, `vi-i18n-parity` and `vi-font-coverage` (same flags and exit codes as the `shared/scripts/` checkers). `shared/` and `skills/` rule data ship inside the `vi_design_os` package as siblings, so domain rules and references resolve exactly as in a checkout. Runtime stays standard-library only.
- CI job `packaging`: installs the package into a fresh virtualenv, smokes the three commands from outside the checkout, and runs all three hooks through `pre-commit try-repo` in a scratch consumer repository.
- README (EN/VI): pip/uvx usage and a working `.pre-commit-config.yaml` snippet.
- **Knowledge grounded in frozen statutory texts**: `knowledge/` is now backed by frozen primary and corroborating legal texts under `knowledge/_evidence/` (65 verified claims from 28 independent sources, 126 inline anchors, `python3 tools/verify_ukmc.py` → `STOP_SUFFICIENT`). New variant tables for `FIN001`, `MED002`, `REA001` and `REA002` carry evidence classes, negation cases and held-out candidates; a test re-checks every quote and hash against its frozen source. Personal-data fines are grounded in NĐ 330/2026.

### Fixed
- **pre-commit hooks failed in every consumer repository**: hooks used `language: system` with `entry: python3 shared/scripts/...`, which pre-commit runs in the consumer's working directory (`can't open file`). Hooks now use `language: python` with the `vi-*` commands as entry; hook ids are unchanged.
- **`pip install` installed no code and no commands**: `pyproject.toml` declared `py-modules = []` and no `[project.scripts]`.
- **Personal-path hygiene test failed locally**: it walked untracked local worktrees under `.claude/`. It now scans only git-tracked files (filesystem walk skipping `.git` and `.claude` when git is unavailable).
- **Expired PDPD citations**: `SEC001`/`SEC006`, `EDU010`, `LND002`, `PROD004` and `LEG007` now cite Luật 91/2025/QH15 and NĐ 356/2025/NĐ-CP (Mẫu số 08) instead of Nghị định 13/2023/NĐ-CP, and name the receiving body by its statutory term instead of the code A05; `SEC001` still accepts legacy "Cục A05" copy. `FIN001` is based on Luật Chứng khoán 2019 Điều 91 khoản 1 (Điều 12 and NĐ 38/2018 contain no guarantee ban). A guard test fails on any current-law citation of Decree 13/2023.

## [5.1.0] — 2026-10-27

### Added
- **Multi-Domain Rule Composition (`--domain finance,legal,cybersecurity` & `--domain all`)**: `validate_copy.py` now accepts comma-separated domain lists or `all` to audit hybrid documents (e.g., Bancassurance contracts, PropTech mortgage agreements, or FinTech privacy notices) in a single pass.
- **Stdin (`-`) & Pre-Commit / CI Integration**: Added `validate_copy.py -` stdin support, `.pre-commit-hooks.yaml`, `pyproject.toml`, and `.github/workflows/ci.yml` (Python 3.9/3.11/3.12 matrix).
- **Apple Xcode `.xcstrings` & Android `strings.xml` Parity Support**: `check_i18n_parity.py` now natively parses `.xcstrings` String Catalogs (single-file or dual-file), Android `strings.xml`, nested JSON arrays (`list`), ICU `{count, number}` formatted placeholders, and positional printf tokens (`%1$s`, `%@`).
- **Complete Reference Suites for All 16 Skills**: Added comprehensive `references/glossary.md`, `references/banned-phrases.md`, and `references/qa-checklist.md` across all 6 v5.0 regulated industry skills (`realestate`, `ecommerce`, `gov`, `insurance`, `cybersecurity`, `media`).
- **Statutory Coverage Expansion**: Added `Luật Giao dịch điện tử 2005` / `Luật Viễn thông 2009` detection (`LEG005`, replaced by 2023 Laws) and logistics calque detection (`ECOM005`: `pod`, `awb`, `3pl`, `out for delivery`).

### Fixed (Red Team Hardening)
- **Unicode NFD Normalization Before Rule Evaluation**: `validate_copy.py` now normalizes decomposed NFD lines to NFC in memory immediately after recording `NFC001`, preventing NFD text from bypassing linguistic, calque, tone, pronoun, or statutory regex rules.
- **Vietnamese Thousand Grouping vs Decimal Period (`NUM003`)**: Refined `NUM003` so valid Vietnamese thousand-grouped figures (`5.000 tỷ`, `20.000 m²`, `1.500 điểm`) are never falsely flagged as Anglo-American decimal points.
- **Unaccented Diacritic Detector (`DIA001`)**: Fixed `"thanh cong"` entry in `DIACRITIC_PHRASES` so properly accented `", thành công"` never triggers a false positive.
- **Square/Cubic Meter & Hardware `M2 SSD` Disambiguation (`NUM004`)**: Catches unspaced `50m2` / `120m3` while exempting hardware terms (`Apple M2`, `chip M2`, `Ổ cứng M2 SSD 1TB`).
- **Superlative Ordinals (`LAW001`) & Pronoun Compounds (`PRO002`)**: Exempted ordinal labels (`bước số 1`, `trang số 1`, `phụ lục số 1`, `để có trải nghiệm tốt nhất`) and compound nouns (`người bạn`, `bạn cùng phòng`, `quý công ty`, `quý này`).
- **Code Block & JSON Key Masking (`ICU001`, `ICU002`)**: Masked Markdown fenced code blocks before `ICU001`/`ICU002` checks and masked JSON keys in `.json`/`.xcstrings` files.
- **Negation & Meta-Discourse Context Guard**: Added `_is_negated_or_meta()` across domain rule engines so regulatory explanations (e.g., `"đã bãi bỏ hợp đồng mùa vụ"`, `"không được quảng cáo là thần dược"`) and HTML `<ul>` tags (`FIN008`), student loans (`tín dụng sinh viên`, `EDU005`), or revenue milestones (`Doanh thu đợt 1`, `REA002`) do not trigger false positives.
- **Font Coverage JSON & Non-Latin Symbol Filtering (`check_font_coverage.py`)**: Added `--json` output and `--strict-symbols` so Markdown arrows (`→`) and emojis (`✅`) do not trigger false font subset failures by default.

## [5.0.0] — 2026-10-26

### Added
- **Multi-Industry Expansion to 16 Production Skills**: Added 6 regulated Vietnamese industry skills:
  - `vietnamese-real-estate-construction` (`REA001`–`REA006`): Law on Real Estate Business 2023 (5% deposit cap Art. 23, 30%/70%/95% off-plan payment schedule Art. 25), Land Law 2024 (official certificate title & condotel/officetel tenure), Housing Law 2023 (`thông thủy` vs `tim tường` Art. 141 & 2% maintenance fund Art. 152), and Construction BOQ (Decree 37/2015/NĐ-CP).
  - `vietnamese-ecommerce-retail` (`ECOM001`–`ECOM006`): Decrees 52/2013 & 85/2021 (`Đã thông báo BCT` vs `Đã đăng ký BCT`), Decrees 81/2018 & 128/2024 (50% promotion discount cap), Consumer Protection Law 2023 (return/COD inspection rights & anti-dark-patterns), and Decrees 43/2017 & 111/2021 product labeling.
  - `vietnamese-government-public-service` (`GOV001`–`GOV006`): Decree 42/2022 (`DVC trực tuyến toàn trình` & `một phần`), Law on Identification 2023 (`Thẻ căn cước` & expiration of 9-digit CMND), Decree 69/2024 (`VNeID Mức độ 1 / Mức độ 2`), and Law on Residence 2020 (abolition of paper `Sổ hộ khẩu`).
  - `vietnamese-insurance-insurtech` (`INS001`–`INS006`): Law on Insurance Business 2022 & Circular 67/2023/TT-BTC (ban on disguising investment-linked insurance as fixed-interest deposits, 21-day free-look period Art. 35, affirmative exclusion disclosure Art. 19, 15-day claim payout Art. 31, and bancassurance anti-coercion).
  - `vietnamese-cybersecurity-infosec` (`SEC001`–`SEC006`): Decree 13/2023/NĐ-CP Article 23 (<=72-hour personal data breach reporting to A05 Ministry of Public Security & Sensitive vs Basic data classification), Decree 85/2016 & Circular 12/2022/TT-BTTTT (`ATTT Cấp độ 1–5`), and VNCERT/NCSC CVE advisory standards.
  - `vietnamese-media-journalism-pr` (`MEDJ001`–`MEDJ006`): Press Law 2016 & Decree 147/2024/NĐ-CP (Press Agency vs ICP distinction, Article 42 correction formatting, Article 9 presumption of innocence `nghi phạm / bị can / bị cáo`), Law on Children 2016 Article 21 (<16 child anonymization), and Crisis PR standards.
- **31 Audience Registers, 126 Deterministic Rules, 18 UKMC.v1 Modules & 489 Golden Evaluation Pairs**: Expanded `register-matrix.md`, `validate_copy.py`, `knowledge/` (`66 anchors`, `STOP_SUFFICIENT`), and `evals/*/pairs.jsonl` (150 new golden pairs across the 6 new domains).
- **Resolved All Issue #2 QA Findings**: Fixed `--domain` `SKILL_DIR` binding, `CAL001` span deduplication, `--output` parent directory creation & single-file guard, license wording parity (`source-available`), and removed personal workstation paths.

## [4.0.0] — 2026-10-26

### Added
- **Multi-Industry Expansion to 10 Production Skills**: Added `vietnamese-healthcare-copy` (`MED001`–`MED007`), `vietnamese-legal-contracts` (`LEG001`–`LEG007`), `vietnamese-hospitality-travel` (`HOS001`–`HOS006`), and `vietnamese-hr-recruitment` (`HR001`–`HR006`).
- **Full 7-Tier Vietnamese Pedagogy Continuum**: Upgraded `vietnamese-education-copy` (`EDU001`–`EDU012`, 46 golden pairs) covering Preschool (`Mầm non: Nhà trẻ 3–36 tháng & Mẫu giáo 3–6 tuổi` — VBHN 01/VBHN-BGDĐT), Primary (TT 27/2020), Secondary/High School (TT 22/2021), TVET (TT 04/2022), Undergraduate VQF Level 6 (TT 08/2021), Master's VQF Level 7 (TT 23/2021), and Doctoral VQF Level 8 + `GS./PGS.` Academic Ranks (TT 18/2021 & QĐ 37/2018/QĐ-TTg).
- **24 Audience Registers & 339 Golden Evaluation Pairs**: Expanded `register-matrix.md` and `validate_copy.py` to 24 registers and 339 benchmark pairs across `evals/*/pairs.jsonl`.
- **12 UKMC.v1 Cryptographic Knowledge Modules**: Added 4 new verified modules in `knowledge/` (`53 anchors`, `STOP_SUFFICIENT`) and portable `tools/verify_ukmc.py`.
- **9-Tier GitHub Pages Site & 5-Layer AI-Ready Delivery Package**: Added `docs/index.html`, `docs/cookbook.md`, `llms.txt`, `.claude-plugin`, `.codex-plugin`, `.agents`, `.factory-plugin`, `/doctor`, and `scripts/self_check.py`.
- **Resolved All PR #1 QA Findings (`F-01`–`F-06`)**: Added `shared/references/{glossary,banned-phrases}.md`, `--domain`, `--output`, `--source/--target` CLI flags, and standardized on `PolyForm Shield License 1.0.0`.

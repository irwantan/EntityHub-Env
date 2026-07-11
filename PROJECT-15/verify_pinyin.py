#!/usr/bin/env python3
"""
Verify Hanzi-Pinyin pairs in KATERN text files.
Reports mismatches between the given pinyin and what pypinyin suggests.
"""

import os
import sys
from collections import defaultdict
from pypinyin import pinyin, Style

TEXT_DIR = "/root/PROJECT-15/OUTPUT/TEXT"

# Characters where pypinyin default differs from common Buddhist text readings
# These are known polyphonic characters with context-specific readings
BUDDHIST_EXCEPTIONS = {
    "南": {"nā", "nán"},  # 南无 can be nāmó or nánwú
    "摩": {"mó"},
    "般": {"bō", "bān"},  # 般若 is bōrě
    "若": {"rě", "ruò"},  # 般若 is bōrě
    "伽": {"qié", "gā", "jiā"},  # multiple readings
    "那": {"nuó", "nà", "nèi", "nā"},
    "呵": {"hē", "ā"},
    "叶": {"xié", "yè"},  # 叶波 etc.
    "阿": {"ā", "ē"},
    "弥": {"mí"},
    "佛": {"fó", "fú", "bì", "bó"},
    "供": {"gòng", "gōng"},
    "藏": {"zàng", "cáng"},
    "行": {"xíng", "háng", "hèng"},
    "长": {"cháng", "zhǎng"},
    "重": {"zhòng", "chóng"},
    "传": {"chuán", "zhuàn"},
    "教": {"jiào", "jiāo"},
    "觉": {"jué", "jiào"},
    "乐": {"lè", "yuè"},
    "着": {"zhe", "zhuó", "zháo", "zhāo"},
    "和": {"hé", "hè", "huó", "huò", "hú"},
    "率": {"shuài", "lǜ"},
    "便": {"biàn", "pián"},
    "为": {"wèi", "wéi"},
    "好": {"hǎo", "hào"},
    "难": {"nán", "nàn"},
    "分": {"fēn", "fèn"},
    "应": {"yīng", "yìng"},
    "当": {"dāng", "dàng"},
    "见": {"jiàn", "xiàn"},
    "说": {"shuō", "shuì", "yuè"},
    "王": {"wáng", "wàng"},
    "相": {"xiāng", "xiàng"},
    "都": {"dōu", "dū"},
    "种": {"zhǒng", "zhòng"},
    "间": {"jiān", "jiàn"},
    "中": {"zhōng", "zhòng"},
    "空": {"kōng", "kòng", "kǒng"},
    "大": {"dà", "dài", "tài"},
    "会": {"huì", "kuài"},
    "正": {"zhèng", "zhēng"},
    "治": {"zhì"},
    "华": {"huá", "huà"},
    "曲": {"qǔ", "qū"},
    "量": {"liàng", "liáng"},
    "舍": {"shě", "shè"},
    "给": {"gěi", "jǐ"},
    "降": {"jiàng", "xiáng"},
    "调": {"diào", "tiáo"},
    "朝": {"cháo", "zhāo"},
    "便": {"biàn", "pián"},
    "乘": {"chéng", "shèng"},
    "恶": {"è", "wù", "ě"},
    "血": {"xuè", "xiě"},
    "露": {"lù", "lòu"},
    "地": {"dì", "de"},
    "得": {"dé", "de", "děi"},
    "了": {"le", "liǎo"},
    "还": {"hái", "huán"},
    "更": {"gèng", "gēng"},
    "曾": {"céng", "zēng"},
    "属": {"shǔ", "zhǔ"},
    "数": {"shù", "shǔ", "shuò"},
    "结": {"jié", "jiē"},
    "散": {"sàn", "sǎn"},
    "参": {"cān", "shēn", "cēn"},
    "差": {"chā", "chà", "chāi", "cī"},
    "宿": {"sù", "xiǔ", "xiù"},
    "提": {"tí", "dī", "dǐ"},
    "拉": {"lā"},
}


def get_pinyin_for_char(char):
    """Get pinyin for a single character using pypinyin."""
    if char == "。":
        return None  # punctuation
    if char.strip() == "":
        return None  # whitespace
    try:
        result = pinyin(char, style=Style.TONE)
        if result and result[0]:
            return result[0][0]
    except Exception:
        pass
    return None


def get_all_pinyin_for_char(char):
    """Get all possible pinyin readings for a character."""
    try:
        result = pinyin(char, style=Style.TONE, heteronym=True)
        if result and result[0]:
            return set(result[0])
    except Exception:
        pass
    return set()


def parse_file(filepath):
    """
    Parse a KATERN file and return list of (column, hanzi, pinyin) tuples.
    Structure:
      KOLOM N
      HANZI
      char
      char
      ...
      PINYIN
      pinyin
      pinyin
      ...
    """
    with open(filepath, "r", encoding="utf-8") as f:
        lines = f.readlines()

    pairs = []  # (column_num, hanzi_char, pinyin_str, line_num)
    current_column = 0
    section = None  # 'hanzi' or 'pinyin'
    hanzi_chars = []
    pinyin_list = []
    hanzi_line_start = 0
    pinyin_line_start = 0

    for i, line in enumerate(lines, 1):
        line = line.rstrip("\n").rstrip("\r")

        if line.startswith("KOLOM"):
            # Save previous section if exists
            if section == "pinyin" and hanzi_chars:
                # Match hanzi to pinyin
                # Filter out None (punctuation/blank)
                hz_filtered = [(h, hl) for h, hl in hanzi_chars if h != "。"]
                py_clean = [(p, pl) for p, pl in pinyin_list if p and p.strip()]

                # Align them
                min_len = min(len(hz_filtered), len(py_clean))
                for idx in range(min_len):
                    h, hl = hz_filtered[idx]
                    p, pl = py_clean[idx]
                    pairs.append((current_column, h, p, hl, pl))

            hanzi_chars = []
            pinyin_list = []
            section = None
            try:
                current_column = int(line.split()[1])
            except (IndexError, ValueError):
                pass
            continue

        if line.strip() == "HANZI":
            section = "hanzi"
            continue

        if line.strip() == "PINYIN":
            section = "pinyin"
            continue

        if section == "hanzi":
            if line.strip() == "":
                continue
            for ch in line.strip():
                hanzi_chars.append((ch, i))
        elif section == "pinyin":
            if line.strip() == "":
                continue
            # Each line should have one pinyin syllable
            py = line.strip()
            if py:
                pinyin_list.append((py, i))

    # Don't forget the last section
    if section == "pinyin" and hanzi_chars:
        hz_filtered = [(h, hl) for h, hl in hanzi_chars if h != "。"]
        py_clean = [(p, pl) for p, pl in pinyin_list if p and p.strip()]
        min_len = min(len(hz_filtered), len(py_clean))
        for idx in range(min_len):
            h, hl = hz_filtered[idx]
            p, pl = py_clean[idx]
            pairs.append((current_column, h, p, hl, pl))

    return pairs


def verify_pair(hanzi, given_pinyin):
    """
    Check if given_pinyin matches the expected pinyin for hanzi.
    Returns (is_valid, expected_pinyin, all_readings)
    """
    if hanzi == "。" or not hanzi.strip():
        return (True, None, set())  # punctuation

    expected = get_pinyin_for_char(hanzi)
    all_readings = get_all_pinyin_for_char(hanzi)

    if not expected:
        return (False, "?", all_readings)  # unknown character

    # Direct match
    if given_pinyin.lower().strip() == expected.lower():
        return (True, expected, all_readings)

    # Check against all possible readings
    normalized_given = given_pinyin.lower().strip()
    for reading in all_readings:
        if normalized_given == reading.lower():
            return (True, expected, all_readings)  # valid alternative

    # Check Buddhist exceptions
    if hanzi in BUDDHIST_EXCEPTIONS:
        if normalized_given in {r.lower() for r in BUDDHIST_EXCEPTIONS[hanzi]}:
            return (True, expected, all_readings | BUDDHIST_EXCEPTIONS[hanzi])

    return (False, expected, all_readings)


def main():
    files = sorted(
        f for f in os.listdir(TEXT_DIR)
        if f.startswith("KATERN") and f.endswith(".txt")
    )

    total_pairs = 0
    total_errors = 0
    errors_by_file = defaultdict(list)

    for fname in files:
        filepath = os.path.join(TEXT_DIR, fname)
        pairs = parse_file(filepath)
        total_pairs += len(pairs)

        for col, hanzi, given_py, hz_line, py_line in pairs:
            is_valid, expected, all_readings = verify_pair(hanzi, given_py)
            if not is_valid:
                total_errors += 1
                readings_str = ", ".join(sorted(all_readings)) if all_readings else "?"
                errors_by_file[fname].append(
                    {
                        "column": col,
                        "hanzi": hanzi,
                        "given": given_py,
                        "expected": expected,
                        "all_readings": readings_str,
                        "hanzi_line": hz_line,
                        "pinyin_line": py_line,
                    }
                )

    # Print results
    print(f"=== VERIFICATION REPORT ===")
    print(f"Files checked: {len(files)}")
    print(f"Total hanzi-pinyin pairs: {total_pairs}")
    print(f"Total errors found: {total_errors}")
    print(f"Files with errors: {len(errors_by_file)}")
    print()

    if errors_by_file:
        for fname in sorted(errors_by_file.keys()):
            errs = errors_by_file[fname]
            print(f"\n--- {fname} ({len(errs)} errors) ---")
            for e in errs:
                print(
                    f"  Kolom {e['column']} | Hanzi: {e['hanzi']} "
                    f"| Given: {e['given']} | Expected: {e['expected']} "
                    f"| All readings: {e['all_readings']} "
                    f"| (line {e['hanzi_line']}/{e['pinyin_line']})"
                )
    else:
        print("No errors found! All pinyin matches are valid.")

    # Summary
    print(f"\n=== SUMMARY ===")
    print(f"Total pairs: {total_pairs}")
    print(f"Errors: {total_errors}")
    if total_pairs > 0:
        accuracy = (total_pairs - total_errors) / total_pairs * 100
        print(f"Accuracy: {accuracy:.2f}%")


if __name__ == "__main__":
    main()

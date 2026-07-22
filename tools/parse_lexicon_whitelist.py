#!/usr/bin/env python3
"""Bare lexicon extractor mirroring STEP definition.properties whitelist.

Reads lexicon_greek.txt / lexicon_hebrew.txt style files:
  $=KEY=headword==============
  @FieldName=<tab>value

Only @ fields listed in WHITELIST are kept. Unmapped fields (e.g. @AS_Def) are dropped.
"""

import sys
from pathlib import Path

# Lucene field -> raw @ tag(s). "|" = either tag fills the same field.
# Copied from step-core/.../definition.properties (entity.fields.* only).
WHITELIST = {
    "strongNumber": ["@dStrNo"],
    "accentedUnicode": ["@STEPUnicodeAccented"],
    "relatedNumbers": ["@StepRelatedNos2"],
    "stepGloss": ["@StepGloss"],
    "betaAccented": ["@StrBetaAccented"],
    "briefDefinition": ["@BriefDef"],
    "shortDefinition": ["@ShortDef"],
    "shortDefinitionMounce": ["@MounceShortDef"],
    "mediumDefinition": ["@MounceMedDef", "@BdbMedDef"],
    "es_Definition": ["@es_Definition"],
    "zh_tw_Definition": ["@zh_tw_Definition"],
    "zh_Definition": ["@zh_Definition"],
    "es_Gloss": ["@es_Gloss"],
    "zh_tw_Gloss": ["@zh_tw_Gloss"],
    "zh_Gloss": ["@zh_Gloss"],
    "vi_Definition": ["@vi_Definition"],
    "km_Gloss": ["@km_Gloss"],
    "km_Definition": ["@km_Definition"],
    "stopWord": ["@StopWord"],
    "lsjDefinition": ["@FLsjDefs"],
    "twoLetter": ["@2llUnaccented"],
    "otherTransliteration": ["@STEPTranslit"],
    "STEP_DetailLexicalTag": ["@STEP_DetailLexicalTag"],
    "SearchResultRange": ["@SearchResultRange"],
    "STEP_Link": ["@STEP_Link"],
    "STEP_Type": ["@STEP_Type"],
    "translations": ["@Translations"],
    "popularity": ["@StrFreq"],
    "popularityList": ["@StrFreqList"],
    "alternativeTagging": ["@AltStrongTags"],
}

RAW_TO_FIELD = {}
for field, tags in WHITELIST.items():
    for tag in tags:
        RAW_TO_FIELD[tag] = field


def parse_lexicon(path):
    entries = []
    current = None

    with open(path, encoding="utf-8-sig", errors="replace") as f:
        for line in f:
            line = line.rstrip("\n")

            if line.startswith("$="):
                if current is not None:
                    entries.append(current)
                current = {"_header": line, "_fields": {}}
                continue

            if current is None:
                continue

            if not line.startswith("@"):
                continue

            if "\t" not in line:
                continue

            # File form is @FieldName=\tvalue — strip trailing '=' like HeadwordLineBasedLoader
            raw_key, value = line.split("\t", 1)
            tag = raw_key[:-1] if raw_key.endswith("=") else raw_key
            field = RAW_TO_FIELD.get(tag)
            if field is None:
                continue  # not in whitelist — dropped (same as EntityIndexWriterImpl)

            # first mapped tag wins for multi-source fields (e.g. MounceMedDef|BdbMedDef)
            if field not in current["_fields"]:
                current["_fields"][field] = value

        if current is not None:
            entries.append(current)

    return entries


def main():
    if len(sys.argv) < 2:
        print("Usage: parse_lexicon_whitelist.py <lexicon_greek.txt|lexicon_hebrew.txt> [limit]", file=sys.stderr)
        sys.exit(1)

    path = Path(sys.argv[1])
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else None
    entries = parse_lexicon(path)

    n = 0
    for entry in entries:
        print(entry["_header"])
        for field, value in entry["_fields"].items():
            print(f"{field}\t{value}")
        print("---")
        n += 1
        if limit is not None and n >= limit:
            break

    print(f"# entries_output={n} total_parsed={len(entries)}", file=sys.stderr)


if __name__ == "__main__":
    main()

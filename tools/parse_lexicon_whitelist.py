#!/usr/bin/env python3
"""Parse lexicon_*.txt keeping only definition.properties whitelist fields."""

# Lucene field -> raw @ tag(s). From definition.properties entity.fields.*.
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

RAW_TO_FIELD = {tag: field for field, tags in WHITELIST.items() for tag in tags}


def parse_lexicon(path):
    """Return list of dicts: whitelisted Lucene fields only (@AS_Def etc. dropped)."""
    entries = []
    current = None

    with open(path, encoding="utf-8-sig", errors="replace") as f:
        for line in f:
            line = line.rstrip("\n")

            if line.startswith("$="):
                if current is not None:
                    entries.append(current)
                current = {}
                continue

            if current is None or not line.startswith("@") or "\t" not in line:
                continue

            raw_key, value = line.split("\t", 1)
            tag = raw_key[:-1] if raw_key.endswith("=") else raw_key
            field = RAW_TO_FIELD.get(tag)
            if field is None or field in current:
                continue
            current[field] = value

        if current is not None:
            entries.append(current)

    return entries

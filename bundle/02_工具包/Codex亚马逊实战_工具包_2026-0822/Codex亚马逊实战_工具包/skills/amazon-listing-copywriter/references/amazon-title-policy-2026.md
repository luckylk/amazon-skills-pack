# Amazon Title Policy 2026 Reference

Source learned from internal policy research report:

```text
Report title: 亚马逊产品标题新规 · 75 字符情报报告
Report date: 2026-06-11
```

Use this reference whenever writing or optimizing Amazon product titles, especially for Amazon US listings.

## Core Policy

- Non-Media titles: **75 characters or less, including spaces**.
- Item Highlights: **125 characters or less, including spaces**.
- Combined indexed copy budget: **200 characters = 75 title + 125 Item Highlights**.
- Media categories are the exception. If the category is unclear, default to the non-Media rule.
- For new copywriting work, apply the 75-character rule immediately.

## Required Writing Behavior

1. Put compliance before SEO density.
2. Keep the title compact, fact-based, and mobile-readable.
3. Target **45-65 characters** when possible.
4. Preserve the three mission-critical terms:
   - Brand name, if available.
   - Product type / root keyword.
   - One primary differentiator, specification, size, pack count, material, or use case.
5. Move secondary keywords, long-tail modifiers, extra scenarios, and support claims into Item Highlights, bullets, A+ copy, or Search Terms.
6. Avoid title stuffing. Do not repeat the same meaningful word more than twice unless unavoidable for brand or model naming.
7. Avoid promotional language, subjective exaggeration, coupon language, warranty claims, shipping claims, unsupported compatibility claims, and competitor brand terms.

## Title Templates

Use the shortest template that preserves the commercial intent:

```text
[Brand] [Product Type] [Primary Differentiator]
[Brand] [Product Type], [Size/Pack/Variant]
[Brand] [Product Type] for [Use Case]
[Brand] [Material/Product Type], [Key Spec]
```

For unbranded or unknown-brand products:

```text
[Product Type] [Primary Differentiator], [Size/Pack/Variant]
```

## Item Highlights Rules

- Write Item Highlights as **3-5 compact phrases or short clauses**.
- Keep them within **125 characters** total.
- Use Item Highlights for:
  - Material
  - Size or pack count
  - Use case
  - Compatibility
  - Key functional benefit
  - Care or reusable details
- Do not duplicate the title mechanically.
- Item Highlights should recover important facts removed from the old long title.

## Existing Listing Rewrite Workflow

When rewriting an existing title over 75 characters:

1. Count the original title characters.
2. Extract the top three terms that must survive.
3. Write a compliant title at 75 characters or less.
4. Write Item Highlights at 125 characters or less.
5. Show a migration map:
   - Kept in title
   - Moved to Item Highlights
   - Moved to bullets / A+ / Search Terms
   - Removed as redundant or risky
6. Warn if a high-value keyword was removed from the title and explain where it was relocated.

For SKU catalogs, prioritize manual rewriting for the highest-volume ASINs first.
Treat this as a catalog cleanup project rather than waiting for Amazon AI rewriting.

## Output Checklist

Every listing output must include a title compliance block:

```text
Title Compliance:
- Category assumption: Non-Media / Media / Unknown
- Title characters: __ / 75
- Item Highlights characters: __ / 125
- Core terms preserved: Brand / product type / primary differentiator
- Terms moved out of title: ...
- Risk notes: ...
```

For multi-variant listings, run the check per variant.
Do not let variant-specific terms crowd out the root keyword.

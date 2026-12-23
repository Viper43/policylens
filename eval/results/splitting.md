# Comparing ways to split the documents

Measured on 24 December 2026.

| Method | Pieces | Average length | Right section first (tuning) | In the closest 4 (tuning) | Right section first (held back) | In the closest 4 (held back) |
|---|---|---|---|---|---|---|
| section | 183 | 395 characters | 24 of 30 (80%) | 27 of 30 (90%) | 20 of 30 (67%) | 29 of 30 (97%) |
| fixed_500 | 181 | 446 characters | 20 of 30 (67%) | 28 of 30 (93%) | 18 of 30 (60%) | 22 of 30 (73%) |
| fixed_1000 | 95 | 897 characters | 18 of 30 (60%) | 25 of 30 (83%) | 16 of 30 (53%) | 26 of 30 (87%) |
| page | 33 | 2195 characters | 14 of 30 (47%) | 24 of 30 (80%) | 9 of 30 (30%) | 22 of 30 (73%) |

## How close is the best match? (section, tuning half)

| Kind of question | Lowest | Highest |
|---|---|---|
| answerable | 0.627 | 0.874 |
| uncovered | 0.552 | 0.761 |
| off_topic | 0.392 | 0.587 |

The refusal threshold in use is 0.6. With it, search alone refuses:

| Kind of question | Tuning | Held back |
|---|---|---|
| answerable | 0 of 30 (0%) | 0 of 30 (0%) |
| uncovered | 2 of 8 (25%) | 2 of 7 (29%) |
| off_topic | 7 of 7 (100%) | 8 of 8 (100%) |

## Questions where section did not put the right section first

- A01 (tune), right section at none of the closest 4: "Why should I keep paying for insurance if I never make a claim?" found "How customers can stay out of trouble"
- A02 (held_back), right section at 2: "If my hospital bill is less than my cover amount, do I get the full cover amount?" found "Why part of a hospital bill is not paid"
- A03 (tune), right section at none of the closest 4: "Can I take out a policy on my neighbour's car?" found "What happens to car insurance when I sell the car?"
- A08 (held_back), right section at 4: "My family shares one policy. If my wife uses up all the cover, what is left for me?" found "Common policy structures"
- A11 (tune), right section at 2: "Does a cancer policy pay my hospital bill or a fixed amount?" found "Hospital cash policy"
- A18 (held_back), right section at 2: "What does term life insurance pay if I'm still alive at the end?" found "Does life insurance pay in case of suicide or accident?"
- A23 (tune), right section at none of the closest 4: "One company refused me. Can I try another?" found "Scenario D: Cashless rejected"
- A36 (held_back), right section at 2: "My father died. How soon should the life insurer pay my mother?" found "Does life insurance pay in case of suicide or accident?"
- A40 (held_back), right section at 2: "What if the insurer ignores the Ombudsman's decision?" found "Case study: Kabir goes to the Ombudsman"
- A42 (held_back), right section at 2: "How long before the sample plan pays for having a baby?" found "Sample Health Plan: about this document"
- A44 (held_back), right section at 4: "When would the sample plan start covering my existing thyroid problem?" found "Case study: Farah's claim is refused for an old illness"
- A46 (held_back), right section at 3: "Does the sample plan pay for glasses or hearing aids?" found "Sample Health Plan: about this document"
- A47 (tune), right section at 3: "Will the sample plan pay for gloves and masks used in hospital?" found "Consumables and non-medical items"
- A49 (tune), right section at 4: "Does the sample plan pay for tests done before I was admitted?" found "Sample Health Plan: about this document"
- A56 (held_back), right section at 3: "I missed my renewal date by ten days. Have I lost everything?" found "Renewal, grace and lapse"
- A60 (held_back), right section at none of the closest 4: "What is the short summary that comes with a health policy, and is it enough on its own?" found "Individual health policy"

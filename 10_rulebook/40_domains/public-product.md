---
type: Rule
title: Public Product
volume: domains
status: draft
verified: {by: none, at: none}
---
# Public Product

## Brief
Duties of products that other people use: licenses, personal data, accessibility, store policies. Which rules apply follows the project definition's `audience`; `personal` projects skip this file. Rules state only what primary sources say; not legal advice.

## Core
- **pb-01** Which rules here apply follows the project definition's `audience`: `personal` none; `shared` pb-03 only; `public` pb-03 to pb-08; `store` all.
- **pb-02** The user decides when `audience` rises above `personal`; before it does, add `domains/public-product` to the definition's `rules` and list the applicable duties in its Done.
- **pb-03** Bundled third-party code, fonts, icons, and images have a license that permits the use; required notices (MIT text, Apache NOTICE) ship with the product.
- **pb-04** Collect only the data a feature needs; each runtime permission is requested when that feature is first used, with a one-line purpose.
- **pb-05** A product that collects personal data links a privacy policy in the store listing and inside the App or on the site, stating data types, purposes, retention and deletion, and developer contact.
- **pb-06** Products with user-generated content ship terms acceptance, in-app report, user block, and a contact before release.
- **pb-07** Digital content or online services sold to buyers in Taiwan state the exclusion of the 7-day cancellation right at contract time and get consent before delivery.
- **pb-08** Images that carry information have text alternatives: `alt` on web, `contentDescription` on native Android.
- **pb-09** Apps that let users create accounts offer account deletion inside the App; Google Play also needs a web deletion path, which may be a form or email.
- **pb-10** Store data declarations (Play Data safety, App Store privacy details) match what the App and every bundled SDK actually collect.
- **pb-11** Apps with AI-generated content include an in-app way to report or flag it; sending user data to a third-party AI needs explicit consent first.
- **pb-12** Store builds are signed with a release keystore kept per data/secrets and installed from the store; ad-06 and ad-14 do not apply to them.

## Reference
### Scope and division
- Not legal advice: each rule restates what the cited primary source says, checked 2026-12-02.
- Keys, encryption in transit and at rest: data/secrets sc-02, sc-04, sc-06. Contrast and keyboard: engineering/frontend fe-09, fe-16.
- Release packs (export, allowlist, LICENSE, README, CHANGELOG): engineering/delivery.
- Not written yet: terms of service and arbitration, cookie banners (unverified); fake reviews, App Tracking Transparency, subscriptions, deceptive design, breach notice, consent boxes not pre-ticked, children's data and parental consent (no current product needs them). Add when a project needs them, after checking the primary source.

### pb-01
| `audience` | Meaning | Applies |
|---|---|---|
| `personal` | own use, sideloaded or local | none |
| `shared` | source code public | pb-03 |
| `public` | public website or service, or an App given to others outside a store | pb-03 to pb-08 |
| `store` | listed on Google Play or the App Store | pb-03 to pb-12 |

- Field format: data/formats fm-03 Reference. Values are matching values (fm-10).
- Each rule still applies only when its condition holds (accounts, user-generated content, AI features, sales in Taiwan).
- Personal and household use is outside GDPR Art 2(2)(c) and Taiwan Personal Data Protection Act Art 51(1)(1).

### pb-02
- Getting the rules: a card on that project lists `domains/public-product` in `rules`, so the worker receives Core.

### pb-03
- MIT covers only code the project wrote; outside content quoted under `origins/` needs a `NOTICE.md` or stays out of the release pack.
- Sources: App Store Review Guidelines 5.2; Apache License 2.0 section 4; MIT license text.

### pb-04
- Sources: GDPR Art 5(1)(c); Taiwan Personal Data Protection Act Art 5; App Store Review Guidelines 5.1.1(iii); Google Play User Data policy.

### pb-05
- Google Play: the link goes in Play Console and inside the App; not a PDF.
- Sources: GDPR Art 13; Taiwan Personal Data Protection Act Art 8; App Store Review Guidelines 1.5, 5.1.1(i); Google Play User Data policy.

### pb-06
- Sources: App Store Review Guidelines 1.2; Google Play User Generated Content policy; 17 U.S.C. 512.

### pb-07
- Sources: Consumer Protection Act Art 18(1), Art 19; 通訊交易解除權合理例外情事適用準則 Art 2(5).

### pb-08
- Sources: WCAG 2.1 and 2.2 success criterion 1.1.1.

### pb-09
- Google Play: the web path may be a form or email; deletion need not be automatic.
- Sources: Google Play account deletion requirements; App Store Review Guidelines 5.1.1(v).

### pb-10
- Sources: Google Play Data safety; App Store Review Guidelines 2.3.

### pb-11
- Sources: Google Play AI-Generated Content policy; App Store Review Guidelines 5.1.2(i).

### pb-12
- Key storage and labels: data/secrets. The debug keystore path and reinstall notes stay in domains/android ad-06 Reference.

### Sources
- App Store Review Guidelines: https://developer.apple.com/app-store/review/guidelines/
- Google Play account deletion: https://support.google.com/googleplay/android-developer/answer/13327111
- Google Play Data safety: https://support.google.com/googleplay/android-developer/answer/10787469
- Google Play User Data: https://support.google.com/googleplay/android-developer/answer/10144311
- Google Play User Generated Content: https://support.google.com/googleplay/android-developer/answer/9876937
- Google Play AI-Generated Content: https://support.google.com/googleplay/android-developer/answer/13985936
- Taiwan Personal Data Protection Act: https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode=I0050021
- Consumer Protection Act: https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode=J0170001
- 通訊交易解除權合理例外情事適用準則: https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode=J0170012
- GDPR: https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32016R0679
- 17 U.S.C. 512: https://www.govinfo.gov/content/pkg/USCODE-2023-title17/html/USCODE-2023-title17-chap5-sec512.htm
- WCAG 2.1: https://www.w3.org/TR/WCAG21/ ; WCAG 2.2: https://www.w3.org/TR/WCAG22/
- Apache License 2.0: https://www.apache.org/licenses/LICENSE-2.0 ; MIT: https://opensource.org/license/mit

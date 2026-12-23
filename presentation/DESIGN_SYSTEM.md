# Design system

**Idea.** The deck looks like the product: dark graphite-green screens, ivory paper, and the pink, yellow and blue of a carbon-copy invoice book. Those three tints always mean "three readings of the same value", in the app and on the slides.

| Use | Colour |
|---|---|
| Dark slides (1, 2, 3, 6, 8, 10) | Graphite `101815`, panels `1C2823`, text ivory `F6F2E7`, quiet text `9BA8A1` |
| Light slides (4, 5, 7, 9) | Warm ivory `F6F2E7`, cards `FBF8F0`, text graphite, quiet text `55625C` |
| Accepted, or Patram's part of a diagram | Emerald `57CB8F` on dark, `0F5A3C` on ivory |
| Needs a person, or pending | Amber `F0B95B` on dark, `8A4B00` on ivory |
| Unsafe, failed or withheld | Coral `FF9D90` on dark, `B3261A` on ivory |
| Whole page, field alone, enlarged half | `F9C3CF`, `FAE08A`, `B9D8F5` |

The colours are theme colours, so changing the PowerPoint theme restyles most of the deck. Chart series colours and the three tints are fixed values.

**Type.** Inter. Titles 32 pt bold (48 pt on the cover and close), body 13 to 16 pt, captions 10 to 12 pt. Patram's own answers are in Courier New. The font files are in `assets/fonts` (SIL Open Font License).

**Grid.** 13.33 × 7.5 in. Margins 0.6 in. Section label at 0.42, title at 0.72, content from about 1.5 to 6.8, source line at 7.02. Three-card rows are 3.91 in wide with 0.2 in gaps.

**Rules.**
- One message per slide; the source line says which data a slide rests on.
- Every number has its denominator and test set on the same slide.
- Pictures of the product are photographs of the running app. Pictures of invoices are crops of our synthetic set. Neither is retouched; the two red outlines on slide 2 are PowerPoint shapes.
- No animation, stock photos, gradients or decorative lines.

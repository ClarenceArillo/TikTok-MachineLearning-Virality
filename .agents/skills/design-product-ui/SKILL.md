---
name: design-product-ui
description: Design, implement, or review creator-facing Reach Lab screens, components, forms, reports, charts, and copy. Use for visual direction, responsive layout, interaction states, or accessibility.
---

# Design product UI

Read [the design system](../../../web/design-system.html), [shared styles](../../../web/style.css), and the relevant journey in the [product engineering guide](../../../doc/TikTok_Virality_Product_Engineering_Guide.md). Reuse established tokens, controls, and layout conventions. Update shared tokens deliberately when the product needs a new visual direction or an existing token fails an accessibility check.

## Design around the creator's decision

- Identify the audience, task, first useful information, and primary action. Order the page by how the user works. For a creator report, lead with the assessment and what to do next. Follow with the relevant measurements, up to three prioritized actions, and one next-post experiment. Keep source, age, denominator, and material limitations close to the relevant number. Use disclosure for detailed model evidence and genuinely optional inputs. Keep required fields, consequential warnings, and consent visible at the point of action.
- Give the page one clear focal point. Find character in the subject and composition: an evidence-led results layout, a well-annotated growth chart, or a real creator example with permission. Align elements to a consistent grid and use spacing and type scale to show relationships. Use a box when it makes a group interactive, distinguishes a distinct surface, or contains a dense unit. Start with open sections, whitespace, or a divider for ordinary content.
- Keep existing semantic color roles. Reserve the accent for primary actions, focus, and key links. Give success, error, and warning meaning through labels or icons as well as color. Use a gradient only for a specific visual or data purpose with contrast checked across its range. Avoid decorating every section with a gradient, glow, shadow, card, badge, or icon. Remove elements that carry no information and support no interaction.
- Use the existing system font stack by default. Choose any new font for legibility, tone, and glyph coverage. Establish roles for heading, body, labels, and data. Keep reading measures comfortable, align comparable figures, and use tabular numerals for numeric columns or counters. Use concise, sentence-case copy and specific action labels. Cut repeated headings, decorative numbering, generic promises, and help text that repeats a label.
- Choose data displays for the question. Use a table for exact comparisons and a chart for a meaningful trend or relationship. Label units and time range, and provide a text summary or accessible table where the visual alone carries the result. Preserve missing values and uncertainty. Link reviews receive text and statistics only. Keep local findings usable when Gemini is unavailable and avoid presenting estimates as guarantees.

## Build and verify the whole interaction

- Use semantic landmarks, headings, native controls, associated labels, accessible names, and a sensible focus order. Keep focus visible and unobscured. Announce relevant asynchronous status changes without stealing focus. Preserve entered inputs after recoverable errors. Design relevant loading, empty, invalid, unavailable, success, and stale-result states. Reduced motion must preserve the interaction and meaning.
- Use [WCAG 2.2 AA](https://www.w3.org/TR/WCAG22/) for changed flows. Check 4.5:1 contrast for normal text, 3:1 for large text, and applicable 3:1 contrast for control boundaries and meaningful graphics. Check reflow at 320 CSS pixels, text at 200% zoom, keyboard access, and applicable 24-by-24 CSS pixel target-size criteria. Provide a clear narrow-screen treatment for data tables or charts that need two-dimensional space.
- Inspect the actual rendered interface at representative phone and desktop widths with realistic long labels, absent data, and dense results. Walk the main flow and relevant error/consent states with keyboard and touch-sized controls. Check that the first decision is easy to find and that every added surface, color, and block of copy has a job. Use automated checks to supplement visual and keyboard review when available.

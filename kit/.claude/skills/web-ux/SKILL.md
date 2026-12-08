---
name: web-ux
description: Practices for web user interfaces in any framework - flows, page states, forms and validation, error messages and wording, destructive actions, and accessibility to WCAG 2.2 AA. Use when building or changing pages, components, forms or user-facing text, or reviewing such changes.
---

<!-- From agentic-defaults. Kit updates replace this file except a "## This project" section at the end, which belongs to the project. Edit nothing else. Rules for all work go in AGENTS.md "This project". -->

# Web interfaces

Follow the project first. Read the UI's `CONTEXT.md`, find the closest existing page, and reuse its components, layout, wording and patterns. If the project has a design system or component library, use it, and don't restyle or rebuild what it provides. The project's conventions win over this list.

## Flows

- Start from the user's task: who does it, and what they need at the end. Use the fewest steps that get there, with one main action per page.
- Ask only for what the task needs, and never for the same information twice in one flow: fill it in, or offer it to pick.
- After every action, show the result: the changed item, a confirmation, or the next step.
- Keep what users come back to or share in the URL (search, filters, tabs, page number), so reload, Back and shared links work.
- Choosing an option never navigates or moves focus by itself; that waits for a button, unless the user was told beforehand.
- When someone can't go on (not eligible, no permission, service down), show a page that says why and what to do next, not a form error.

## States

Every view that shows data handles:

- **Loading**: nothing for under a second; then a spinner or a placeholder in the shape of the content; for over 10 seconds, show how far along it is. Load parts of a page on their own instead of blocking all of it.
- **Empty**: why it's empty, and the action that fills it, for example "No invoices yet" with a "Create invoice" button.
- **Error**: what went wrong and what the user can do (try again, change something, get help), keeping what they entered.
- **Success**, and partial results or no permission when those can happen.

## Forms

- Every field has a visible label above it. Never use placeholder text as the label, hint or example: it disappears while typing. Hints go between the label and the field.
- Mark optional fields with "(optional)" in the label. Don't mark required fields with asterisks.
- Fields about the user (name, email, address, phone) get the matching `autocomplete` value, so browsers can fill them. For whole numbers use `inputmode="numeric"`, not `type="number"`.
- Accept any unambiguous format: ignore spaces, dashes and other stray characters in numbers and codes, and spaces around answers.
- Validate when the user submits, not while they type or when they leave a field. Always validate on the server too.
- After a failed submit, show the form again with everything the user entered, an error summary at the top that links to each field and receives focus, and each message next to its field, worded the same in both places.
- Each error message names the specific problem and how to fix it, in the field's words: "Enter your email address", "Date of birth must be in the past". No "invalid", "an error occurred", "oops", "please", "sorry" or codes.
- Buttons say what they do: "Save changes", "Send invoice", not "OK" or "Submit". Avoid disabled buttons: they have poor contrast and confuse people. Ignore repeated clicks while a form is sending, so nothing is sent twice.

## Wording

- Use the users' words. No database fields, enum values, error codes or stack traces on screen.
- Short, plain and specific, with one word for one thing everywhere.
- Each page has a unique, descriptive `<title>`; headings and labels say what the page or field is for.
- User-facing text goes through the project's translations if it has them. Show dates, numbers and money in the user's format.

## Destructive actions

- Prefer undo, for example by keeping deleted items for a while, over asking first.
- When you must ask, name exactly what will happen ("Delete 3 invoices? You can't undo this."), and label the buttons with the outcomes ("Delete invoices", "Keep invoices"). Never "Are you sure?" with "Yes" and "No".
- Payments, legal commitments and deleting user data need a confirmation, a chance to review and correct, or a way to undo.
- Don't ask about harmless actions: people learn to click through.

## Accessibility (WCAG 2.2 AA)

These always apply.

- Native HTML first: `button` for actions, `a` for navigation, a `label` for every input, headings in order, `main` and `nav` landmarks. Use ARIA only where no native element does the job; wrong ARIA is worse than none. A custom widget, such as a menu, tabs or combobox, follows its pattern in the WAI-ARIA Authoring Practices Guide.
- Keyboard: everything works without a mouse, in a logical order, focus can always move on, and the focus indicator is visible and never hidden behind sticky headers or banners.
- Modal dialogs: focus moves inside when one opens, Tab stays inside, Escape closes it, and focus returns to what opened it. A native `dialog` opened with `showModal()` makes the page behind it inert and closes on Escape.
- Contrast is at least 4.5:1 for text, and 3:1 for large text (24 px, or 18.7 px bold), icons, input borders and focus indicators.
- Never use color as the only signal: errors, status and required fields also say it in text or with an icon.
- Images have `alt` text that says what they convey, or `alt=""` when decorative. Icon-only buttons have an accessible name.
- Messages that appear without a page load (saved, number of results, errors) go in a `role="status"` region, or `role="alert"` for errors, so screen readers announce them without moving focus.
- Click and touch targets are at least 24 by 24 CSS px, or spaced so that 24 px circles centered on them overlap no other target or circle. Anything done by dragging also works with single clicks or taps.
- Pages work at 320 CSS px wide without scrolling sideways, and with text enlarged to 200%.
- Set the page language (`lang` on `html`). Time limits can be turned off or extended. Nothing flashes more than three times a second.
- Sign-in works with pasting and password managers, so no one has to remember or retype a password or code.
- (public) Run an automated checker, such as axe, on the changed pages. It finds only some problems, so also go through the changed flow with the keyboard.

## Tests

- Find elements by role and accessible name, as users and screen readers do (Testing Library's `getByRole`); a missing label then fails the test.
- Test each state a view can show, each validation message, and where focus goes after an error or a dialog.
- Run the project's accessibility checker on changed pages if it has one. (public) Add one to the tests of key pages if it has none.
- Add an end-to-end test for a new critical flow if the project has that setup.

## Stop and report before

- adding a UI, component or styling library, or a pattern the project doesn't use yet,
- changing the design system, global styles, navigation or URL structure,
- removing or hiding something users rely on,
- a flow that needs data or an endpoint that doesn't exist yet.

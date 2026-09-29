# UI components: one of each

There is **one** `Button`, **one** `Input` (plus `Textarea`, `NativeSelect`, `Checkbox`) and **one** `AIMentorPanel`. That wasn't true — there were two
mentor panels, two button families, two input families and ~130 hand-rolled buttons — and every design change was a hunt. `npm run check:components`
(part of CI) now fails the build if a duplicate or a hand-rolled copy comes back.

| Use | For |
|---|---|
| `components/ui/button.tsx` → `Button` | every clickable **action** |
| `components/ui/input.tsx` → `Input`, `textarea.tsx` → `Textarea`, `native-select.tsx` → `NativeSelect`, `checkbox.tsx` → `Checkbox` | every form control |
| `components/ui/select.tsx` (Radix) | *rich, custom* menus only; short lists use `NativeSelect` |
| `components/shared/AIMentorPanel.tsx` | the AI Mentor, in every phase (`gate="idea" \| "plan" \| …`) |

## Button

```tsx
<Button>Save</Button>                                  // primary (brand)
<Button variant="outline">Cancel</Button>
<Button loading={saving}>Save</Button>                 // spinner, disabled, aria-busy
<Button variant="destructive">Delete</Button>
<Button variant="destructiveOutline">Delete…</Button>  // the quiet door to a destructive action
<Button variant="link" size="inline">Try again</Button>
<Button variant="ghost" size="icon-sm" aria-label="Copy"><Copy /></Button>
<Button asChild><Link href="/pricing">Pricing</Link></Button>   // style a link as a button
```

Variants: `default` `dark` `outline` `secondary` `ghost` `ghostDestructive` `link` `destructive` `destructiveOutline`.
Sizes: `default` (40px) `sm` `lg` `icon` `icon-sm` `inline`. **Need a look that isn't there? Add a variant to `button.tsx`** — don't override colours at the call site
(the guard fails on `<Button className="bg-red-600 …">`). Layout classes (`w-full`, margins) are fine; they win over the base via `tailwind-merge`.

## Fields

`Input`, `Textarea` and `NativeSelect` take `label`, `error` and `hint` and wire the accessibility for you (label bound to the control, `aria-invalid`,
error announced via `role="alert"` and `aria-describedby`). With none of those they render the bare control. **`className` goes on the wrapper when there's
a label, on the control when there isn't.** `size="sm"` for dense editors. Text is 16px on small screens on purpose (iOS zooms the page on smaller text).
All four share `ui/field-styles.ts`: restyle every field in the app there.

## What is deliberately still raw

About 75 `<button>` elements stay hand-written, because they are not "buttons" in the design-system sense: **tab pills and filter toggles** (state-dependent
styling), **whole-row expanders** (`w-full flex justify-between`), **overlays** (the password show/hide eye inside an input), and a few bespoke
fields (the code editor, the seamless Lean Canvas cells, the read-only mono repo name, the invisible overlay `<select>` in the owner picker).
`components/workspace/ComponentRenderer.tsx` renders previews of *student-designed* UI and keeps its own styling on purpose. The guard doesn't flag any of these:
only things that re-implement `Button`/`Input` (a solid brand/dark/red button, a `border-slate-300` field, a link-styled button).

## Theme

Colours come from tokens (`bg-primary`, `bg-popover`…) defined in `app/globals.css` and registered in `tailwind.config.ts`. `npm run check:theme` fails if a component uses
a token that isn't defined — which once left every dropdown and dialog with no background.

## Checks

`npm run check:components` (this page's rules and the components' behaviour) · `check:theme` · `check:client` (AI Mentor waiting) · `check:access` (suspension) · `check:legal`.

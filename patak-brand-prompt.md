# Prompt: apply the Patak brand to the Aedex app

Copy everything below the line into a new chat opened in `D:\Tech\AEDEX`.

---

I'm Christian (Member 3, app lead). We picked **Patak** as the Aedex brand. Apply it to the Flutter app in `app/aedex_app`, including the Patak mascot. Follow `CLAUDE.md`: read my task file first, explain each step and **wait for my go before building it**. Write code and teach me, and add a `BUILD-WALKTHROUGH.md` section with 2–4 check questions at the end.

## Branch
The latest app work is committed on `hotspot-map` (commit `f7bb2c4`, not merged yet). Create a new branch `patak-brand` **from `hotspot-map`**, not from main, because this work builds on that branch's liquid glass screens. Never commit to `main`. Commit and push only when I ask.

## Decisions already made (don't re-ask)
1. **Patak colors and fonts, keep the glass.** Keep the frosted-glass panels, the layout and the small-phone sizes. Switch the colors and fonts to Patak.
2. **The red/yellow/green risk colors stay** (`AedexColors.clear/some/high`). They carry meaning, not brand.
3. **Put the mascot everywhere it fits:** loading, empty states, scan-in-progress, scan results, splash, a first-run intro, the app icon and the app name.
4. **The art is SVG files rendered with `flutter_svg`** (one new package).

## Brand spec
**Colors:** add these to `lib/theme.dart`. Replace the green `brand` seed and keep the risk colors.

| Token | Hex | Use |
|---|---|---|
| cobalt | `#1F3FBF` | primary, buttons, headings |
| patakBlue | `#3F7BFF` | mascot body, accents |
| butter | `#FFD84D` | highlight panels, active tab |
| skyWash | `#EAF2FF` | scaffold background / glass tint |
| ink | `#13204A` | text, mascot eyes |
| blush | `#FF8FA3` | mascot cheeks only |

Contrast rule: never put butter text on white or skyWash. On butter, use ink text.

**Fonts:** Lilita One for the logo and headlines (display, headline and title styles). Nunito for everything else. Load both with `google_fonts` and keep the existing per-TextStyle workaround in `buildAedexTheme`.

**Words:**
- Tagline: "Find the water. Stop the bite."
- Campaign line: "Taob · Taktak · Tuyo · Takip" (tip it over, tap it, dry it, cover it).

**Logo lockup:** the mascot followed by the lowercase word `aedex` in Lilita One, cobalt on light backgrounds and butter on ink backgrounds. Build the lockup as a Flutter widget (`SvgPicture` + `Text`), not as SVG text, because `flutter_svg` won't load Google Fonts inside an SVG.

## The mascot art (source of truth)
This is the Patak mascot from the brand board, on a 100×100 grid. Save it as `assets/brand/patak.svg`:

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">
  <path fill="#3F7BFF" stroke="#3F7BFF" stroke-width="6" stroke-linecap="round" d="M74 70l8-9"/>
  <path fill="#3F7BFF" d="M46 6S14 44 14 64a32 32 0 0 0 64 0C78 44 46 6 46 6Z"/>
  <ellipse cx="29" cy="50" rx="4" ry="9" fill="#fff" opacity=".45" transform="rotate(22 29 50)"/>
  <ellipse cx="36" cy="62" rx="7" ry="8" fill="#fff"/><ellipse cx="56" cy="62" rx="7" ry="8" fill="#fff"/>
  <circle cx="38" cy="64" r="4.2" fill="#13204A"/><circle cx="58" cy="64" r="4.2" fill="#13204A"/>
  <circle cx="39.6" cy="62.4" r="1.4" fill="#fff"/><circle cx="59.6" cy="62.4" r="1.4" fill="#fff"/>
  <ellipse cx="26" cy="74" rx="5" ry="3" fill="#FF8FA3" opacity=".85"/><ellipse cx="66" cy="74" rx="5" ry="3" fill="#FF8FA3" opacity=".85"/>
  <path d="M41 76q5 6 10 0" fill="none" stroke="#13204A" stroke-width="3" stroke-linecap="round"/>
  <path d="M82 61l4-7" stroke="#13204A" stroke-width="5" stroke-linecap="round"/>
  <circle cx="89" cy="44" r="9" fill="#FFD84D" fill-opacity=".55" stroke="#13204A" stroke-width="4"/>
</svg>
```

Submark (the simple drop with two eyes, for the app icon and small spots). Save it as `assets/brand/patak-submark.svg`:

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">
  <path fill="#FFD84D" d="M50 6S18 44 18 64a32 32 0 0 0 64 0C82 44 50 6 50 6Z"/>
  <circle cx="40" cy="64" r="5" fill="#1F3FBF"/><circle cx="60" cy="64" r="5" fill="#1F3FBF"/>
</svg>
```

Draw these **poses** with the same body, the same colors and the same construction. Change only the eyes, mouth, arm and props:

| File | Pose | Used for |
|---|---|---|
| `patak.svg` | searching with the magnifier (above) | default, headers, loading |
| `patak-worried.svg` | wide eyes, small "o" mouth, a sweat drop, no magnifier | scan found containers |
| `patak-happy.svg` | closed ^ ^ eyes, big smile, one small sparkle | scan all clear, zone cleaned |
| `patak-sleepy.svg` | closed – – eyes, small "z z" | no scans yet / nothing to show |
| `patak-wave.svg` | one arm raised, waving | first-run intro, splash |

The brand board, for reference (private, my account): https://claude.ai/artifact/1dYWKU1AW414xt58eLUs6h

## Where the mascot goes (find each spot in the code first)
- **Loading:** `app_shell.dart` shows a bare `CircularProgressIndicator` while scans load. Show Patak with a gentle bob instead.
- **Home:** the `_empty()` "No scans yet" panel → sleepy Patak plus a "Scan your first photo" button. Put the logo lockup in the header.
- **Scan:** while the detector runs → searching Patak, with the magnifier moving. Result with 1+ containers → worried Patak and the count. 0 containers → happy Patak, "All clear!".
- **Map:** the empty hint in the summary strip → small sleepy Patak.
- **Hotspots** (dark screen): an empty zone list → sleepy Patak. Use ink/butter so it reads on dark. A fully cleaned zone gets a small happy Patak badge.
- **Filters:** no scans match → sleepy Patak.
- **Splash:** the Android launch screen with the submark on cobalt.
- **First-run intro:** 4 swipeable cards, Taob / Taktak / Tuyo / Takip, each with a Patak pose and one line of explanation. Show it once and remember that with `shared_preferences` (already a dependency). Add a "Skip" button.
- **App icon and name:** submark on cobalt as the launcher icon; change `android:label` from `aedex_app` to `Aedex`.

Put these in one reusable widget, e.g. `lib/widgets/patak.dart` with `Patak(pose: PatakPose.happy, size: 120, animate: true)`. Don't scatter `SvgPicture` calls around the screens.

## Rules
- Animations stay subtle (bob, small wiggle, magnifier sweep) and turn off when `MediaQuery.disableAnimationsOf(context)` is true.
- Every mascot gets a `Semantics` label (e.g. "Patak, looking worried").
- Don't touch detection, the model contract (`docs/model-for-app.md`) or the class order.
- For the launcher icon and splash, propose the approach before adding anything: `flutter_launcher_icons` / `flutter_native_splash` as dev dependencies, or hand-made Android resources. Explain the trade-off and wait for my go. Both need PNG exports of the submark; say how you'll make them.
- Keep the change as small as it can be: restyle through `theme.dart` and the existing glass widgets, not screen by screen.

## Suggested steps (one at a time, wait for my go each time)
1. Theme: colors, fonts, glass tint. Show me a before/after screenshot.
2. Mascot assets (all 5 poses) and the `Patak` widget, with a widget test.
3. Mascot in empty and loading states.
4. Mascot in scan progress and results.
5. First-run intro.
6. Splash, launcher icon and app name.
7. Walkthrough section and check questions.

## Check before claiming
- Run `flutter analyze` and `flutter test`. There are 40 existing tests; update any that look for changed text, and say which ones.
- Check the web build in the browser at 360 × 640 (Home, Map, Hotspots, Filters, intro) and show screenshots.
- Say clearly what you could **not** check: the real scan result screen, the splash and the launcher icon need an Android phone or emulator, and this laptop has neither.

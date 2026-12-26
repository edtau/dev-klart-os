# KLART LUFT – designsystem

Eddies designsystem för KLART OS. Allt nytt gränssnitt ska följa det. Stäms av i CHECKLIST.

```text
KLART OS — DESIGN SYSTEM
KLART LUFT

Create a unified, timeless and minimalist desktop interface
for KLART OS, a lightweight Linux operating system.

The design philosophy combines Scandinavian functionalism,
Japanese minimalism and the atmosphere of Nordic nature.

The interface should feel quiet, spacious, intelligent,
natural and effortless to use.

CORE PRINCIPLES

Less is more.
Every visible element must serve a purpose.
Remove unnecessary visual information.
Prioritize readability, concentration and functionality.
Let empty space create structure.

MATERIALS AND TRANSPARENCY

Use subtle frosted glass surfaces with soft translucency.

Allow the desktop wallpaper's colours and natural light
to gently influence the appearance of windows.

Background details should be softly diffused.
Text and controls from underlying windows must remain
unreadable through the active window.

Use transparency selectively according to the purpose
of each surface.

Maintain fully opaque text, controls and essential content.

Avoid glossy glass, reflections, artificial highlights,
plastic materials and exaggerated glassmorphism.

The result should resemble softly frosted architectural
glass illuminated by natural daylight.

In KLART (palette.GLASS): the window surface is 88 % opaque
in light mode and 86 % in dark mode, reading surfaces 96 %,
buttons and fields 92 %. That keeps WCAG AA (4.5:1 for text,
3:1 for symbols) over a black or a white backdrop. The blur
covers the window's own area only; tests check both.

WINDOW DESIGN

Use clean, lightweight window frames.
Subtle borders and very soft shadows.
Small, restrained corner radii.
Simple monochrome window controls aligned to the right.

No macOS traffic-light buttons.
No macOS folder icons.
No floating dock.
No decorative title bars.
No excessive rounded corners.
No unnecessary toolbars.

TYPOGRAPHY

Use Inter for interface typography.
Use JetBrains Mono for code and terminal content.

Use regular and medium font weights.
Create hierarchy through spacing, size and contrast.

Prefer descriptive text over icons.
Use short, clear Swedish labels.

ICONS

Avoid icons whenever text provides sufficient information.

When icons are necessary, use thin monochrome symbols
that follow the current text colour.

Avoid colourful application icons, oversized symbols,
decorative illustrations and unnecessary badges.

Images are permitted when they represent actual content,
such as photographs, game covers and document previews.

COLOUR PALETTE

Use colours inspired by Nordic landscapes.

Mist white.
Soft stone grey.
Muted blue-grey.
Deep charcoal.
Desaturated pine green.
Cold lake blue.

Use a single restrained accent colour for selections,
keyboard focus and active controls.

Reserve stronger colours for important warnings and errors.

Avoid neon colours, vibrant gradients and excessive
colour differentiation.

LAYOUT

Use consistent alignment and generous spacing.
Create structure through whitespace and subtle separators.

Prefer continuous surfaces, simple lists and typography
over collections of cards and bordered containers.

Avoid nested panels, excessive visual layers,
pill-shaped buttons, dashboard clutter and promotional
banners.

INTERACTION

Interactions must feel immediate and predictable.

Use subtle transitions lasting approximately 100–180 ms.
Avoid bouncing, zooming and decorative animations.

Support complete keyboard navigation.
Keep frequently used actions easily accessible.

APPLICATION CONSISTENCY

Apply the same visual language throughout:

Desktop
File Explorer
Settings
Search
Application Store
Code Editor
Terminal
Notes
AI Assistant
Office applications
Media applications
Game library
System dialogs

Each application should feel like a natural extension
of the operating system.

CONTENT AND READABILITY

Use more opaque surfaces for reading, writing,
programming and detailed work.

Keep photographs, video, documents and creative content
colour accurate and unaffected by transparency.

Never sacrifice readability for visual effects.

PERFORMANCE

The interface must remain lightweight and responsive
on older computers and integrated graphics.

Provide an efficient alternative when real-time
background blur is unavailable or expensive.

Support reduced transparency, reduced motion and
fully opaque accessibility modes.

LIGHT AND DARK MODES

Light mode should resemble a misty Nordic morning.

Dark mode should resemble a quiet Scandinavian evening
with deep blue-grey surfaces and comfortable contrast.

Both modes must share the same structure, proportions
and visual identity.

FINAL DESIGN RULE

Before adding any visual element, ask whether the
interface would remain understandable without it.

If the answer is yes, remove it.

The operating system should gradually disappear
from the user's attention, allowing the content
and the task to become the focus.
```

## KLART LUGNT – färre linjer och knappar

Eddies regel från december 2026: så få knappar som möjligt, och så få linjer som möjligt, eftersom
många linjer stör ögonen. Det gäller allt nytt gränssnitt.

**Linjer**

- Delar skiljs åt med luft och yta, inte med linjer: sidopanelen är `@panel` mot innehållets
  `@paper`, verktygsraden och flikraden likaså. Inga linjer under verktygsrader, mellan rader i
  listor och inställningar, runt sidopanelen, runt kort eller runt bilder.
- Knappar och fält har ingen ram. En knapp är en svag ton (`alpha(@ink, 0.06)`), ett fält en ännu
  svagare. Fältet som används får en linje under sig i accentfärgen.
- Tangentbordets plats visas med en kontur som GTK bara ritar när tangentbordet används.
- Det valda (en bild, ett tema, en rad, en flik) är fyllt med `@sel`, utan ram eller kantmarkering.
- Kvar får bara linjer som bär något: fönstrets kant mot skrivbordet (mjuk, `daylight.labwc_theme`),
  menyer och popup-fönster som ligger över annat, och indragslinjer i kod.

**Knappar**

- En rad som öppnar något är själv knappen, med ett stilla › i slutet (`Settings.link_row`), inte
  en rad med en Öppna-knapp.
- Det som kan läsas direkt visas direkt (Skrivbordets minne), och det som sköter sig självt får
  ingen knapp (filindexet).
- En knapp som inte kan användas just nu visas inte (`.bar button:disabled`): Bakåt på första
  mappen, Återställ i papperskorgen utan markering. Den behåller sin plats så att inget flyttar sig.
- Det som bara behövs ibland syns först under pekaren eller tangentbordet: flikens ×, Återställ
  bredvid en ändrad inställning, stjärna och spela i spelbiblioteket.
- Hellre ett ord i accentfärgen än en låda (Installera, Bifoga, svarets åtgärder, hälsans förslag).
- Fönster har en knapp, Stäng. Dubbelklicka på namnlisten för att fylla skärmen, högerklicka för
  fönstermenyn med Minimera; Super + ↑ och Super + M gör samma sak från tangentbordet.
